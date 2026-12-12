/**
 * 微信支付 APIv3 工具模块（Cloudflare Workers 运行时可用）
 *
 * 仅依赖 Web Crypto（crypto.subtle）与 fetch，不引入任何 Node.js 专属依赖。
 * 所有商户凭证一律由调用方从 env 传入，本文件不保存、不硬编码任何密钥。
 *
 * 覆盖能力：
 *   - WECHATPAY2-SHA256-RSA2048 请求签名（Authorization 头）
 *   - Native 扫码下单，返回 code_url
 *   - 回调报文验签（Wechatpay-Signature / Timestamp / Nonce）
 *   - 回调 resource 密文 AEAD_AES_256_GCM 解密
 */

const encoder = new TextEncoder();

/** 把 PEM 文本转成 DER ArrayBuffer（支持 PKCS8 私钥与 SPKI 公钥） */
export function pemToDer(pem) {
  const text = String(pem || '')
    .replace(/\\n/g, '\n')
    .replace(/\r/g, '');
  const match = text.match(/-----BEGIN ([A-Z ]+)-----([\s\S]*?)-----END \1-----/);
  const body = match ? match[2] : text;
  const base64 = body.replace(/\s+/g, '');
  if (!base64) {
    throw new Error('PEM 内容为空');
  }
  const binary = atob(base64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

/** 导入商户私钥（PKCS8 / RSA-SHA256 签名用） */
export async function importMerchantPrivateKey(privateKeyPem) {
  const der = pemToDer(privateKeyPem);
  return crypto.subtle.importKey(
    'pkcs8',
    der,
    { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' },
    false,
    ['sign'],
  );
}

/** 导入微信平台公钥（SPKI / 验签用） */
export async function importPlatformPublicKey(publicKeyPem) {
  const der = pemToDer(publicKeyPem);
  return crypto.subtle.importKey(
    'spki',
    der,
    { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' },
    false,
    ['verify'],
  );
}

function toBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

/** 生成 32 位随机串，用于请求 nonce_str */
export function generateNonce() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes).map((b) => b.toString(16).padStart(2, '0')).join('');
}

/**
 * 构造 WECHATPAY2-SHA256-RSA2048 授权头。
 * 签名串规范：method\nurlPath\ntimestamp\nnonce\nbody\n
 */
export async function buildAuthorizationHeader({
  mchId,
  serialNo,
  privateKeyPem,
  method,
  urlPath,
  body = '',
  timestamp = Math.floor(Date.now() / 1000),
  nonce = generateNonce(),
}) {
  if (!mchId || !serialNo || !privateKeyPem) {
    throw new Error('微信商户配置不完整');
  }
  const message = `${method}\n${urlPath}\n${timestamp}\n${nonce}\n${body}\n`;
  const key = await importMerchantPrivateKey(privateKeyPem);
  const signature = await crypto.subtle.sign(
    { name: 'RSASSA-PKCS1-v1_5' },
    key,
    encoder.encode(message),
  );
  const signatureBase64 = toBase64(signature);

  return {
    header: `WECHATPAY2-SHA256-RSA2048 mchid="${mchId}",nonce_str="${nonce}",signature="${signatureBase64}",timestamp="${timestamp}",serial_no="${serialNo}"`,
    timestamp,
    nonce,
    signature: signatureBase64,
    message,
  };
}

const NATIVE_ORDER_PATH = '/v3/pay/transactions/native';
const DEFAULT_API_BASE = 'https://api.mch.weixin.qq.com';

/**
 * Native 扫码下单，返回 code_url。
 * amountYuan 为元，内部转换为分（整数）。
 */
export async function createWechatNativeOrder({
  appId,
  mchId,
  serialNo,
  privateKeyPem,
  outTradeNo,
  description,
  amountYuan,
  notifyUrl,
  apiBase = DEFAULT_API_BASE,
  fetchImpl = fetch,
}) {
  if (!appId || !mchId || !serialNo || !privateKeyPem) {
    throw new Error('微信商户配置不完整');
  }
  const totalFen = Math.round(Number(amountYuan) * 100);
  if (!Number.isFinite(totalFen) || totalFen <= 0) {
    throw new Error('订单金额不合法');
  }

  const payload = {
    appid: appId,
    mchid: mchId,
    description: String(description || '商品订单').slice(0, 127),
    out_trade_no: outTradeNo,
    notify_url: notifyUrl,
    amount: { total: totalFen, currency: 'CNY' },
  };
  const body = JSON.stringify(payload);

  const auth = await buildAuthorizationHeader({
    mchId,
    serialNo,
    privateKeyPem,
    method: 'POST',
    urlPath: NATIVE_ORDER_PATH,
    body,
  });

  const res = await fetchImpl(`${apiBase}${NATIVE_ORDER_PATH}`, {
    method: 'POST',
    headers: {
      Authorization: auth.header,
      Accept: 'application/json',
      'Content-Type': 'application/json',
      'User-Agent': 'wojingfang-worker/1.0',
    },
    body,
  });

  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }

  if (!res.ok || !data || !data.code_url) {
    const reason = (data && (data.message || data.code)) || `HTTP ${res.status}`;
    throw new Error(`微信下单失败：${reason}`);
  }

  return {
    code_url: data.code_url,
    out_trade_no: outTradeNo,
    amount: (totalFen / 100).toFixed(2),
    raw: data,
  };
}

/**
 * 校验回调签名。
 * 签名串规范：timestamp\nnonce\nbody\n
 * 使用微信支付平台公钥验签。
 */
export async function verifyNotificationSignature({
  headers,
  rawBody,
  platformPublicKeyPem,
  maxSkewSeconds = 300,
  nowSeconds = Math.floor(Date.now() / 1000),
}) {
  if (!platformPublicKeyPem) {
    // 未配置平台公钥时无法验签：安全起见一律拒绝
    return { ok: false, reason: '未配置 WECHAT_PLATFORM_PUBLIC_KEY' };
  }
  const get = (name) => {
    if (headers && typeof headers.get === 'function') return headers.get(name);
    return headers ? headers[name] || headers[name.toLowerCase()] : null;
  };

  const timestamp = get('Wechatpay-Timestamp');
  const nonce = get('Wechatpay-Nonce');
  const signature = get('Wechatpay-Signature');

  if (!timestamp || !nonce || !signature) {
    return { ok: false, reason: '缺少签名头' };
  }
  const ts = Number(timestamp);
  if (!Number.isFinite(ts) || Math.abs(nowSeconds - ts) > maxSkewSeconds) {
    return { ok: false, reason: '时间戳超出允许范围' };
  }

  const message = `${timestamp}\n${nonce}\n${rawBody}\n`;
  const key = await importPlatformPublicKey(platformPublicKeyPem);
  const signatureBytes = Uint8Array.from(atob(signature), (c) => c.charCodeAt(0));

  const valid = await crypto.subtle.verify(
    { name: 'RSASSA-PKCS1-v1_5' },
    key,
    signatureBytes,
    encoder.encode(message),
  );

  return valid ? { ok: true } : { ok: false, reason: '签名校验失败' };
}

/**
 * 解密回调 resource（AEAD_AES_256_GCM）。
 * APIv3 密钥必须为 32 字节；ciphertext 的末 16 字节为 GCM tag。
 */
export async function decryptNotificationResource(resource, apiV3Key) {
  if (!resource || resource.algorithm !== 'AEAD_AES_256_GCM') {
    throw new Error('不支持的回调加密算法');
  }
  if (!apiV3Key || String(apiV3Key).length !== 32) {
    throw new Error('WECHAT_API_V3_KEY 必须为 32 位');
  }

  const ciphertext = Uint8Array.from(atob(resource.ciphertext), (c) => c.charCodeAt(0));
  const nonce = encoder.encode(resource.nonce);
  const keyBytes = encoder.encode(apiV3Key);
  const associatedData = encoder.encode(resource.associated_data || '');

  const key = await crypto.subtle.importKey('raw', keyBytes, 'AES-GCM', false, ['decrypt']);
  const plaintext = await crypto.subtle.decrypt(
    { name: 'AES-GCM', iv: nonce, additionalData: associatedData, tagLength: 128 },
    key,
    ciphertext,
  );

  return JSON.parse(new TextDecoder().decode(plaintext));
}

/**
 * 完整的回调处理：验签 + 解密。
 * 返回 { ok, reason?, data? }
 */
export async function parseWechatNotification({
  headers,
  rawBody,
  platformPublicKeyPem,
  apiV3Key,
  nowSeconds,
}) {
  const verified = await verifyNotificationSignature({
    headers,
    rawBody,
    platformPublicKeyPem,
    nowSeconds,
  });
  if (!verified.ok) return verified;

  let payload;
  try {
    payload = JSON.parse(rawBody);
  } catch {
    return { ok: false, reason: '回调报文不是合法 JSON' };
  }

  if (!payload || !payload.resource) {
    return { ok: false, reason: '回调报文缺少 resource' };
  }

  try {
    const data = await decryptNotificationResource(payload.resource, apiV3Key);
    return { ok: true, data };
  } catch (e) {
    return { ok: false, reason: '解密失败: ' + e.message };
  }
}

/** 微信要求的成功应答体 */
export const WECHAT_NOTIFY_OK = { code: 'SUCCESS', message: '成功' };
