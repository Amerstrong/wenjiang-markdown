/**
 * 微信支付 APIv3 模块测试（全离线，用临时生成的 RSA 密钥对与 AES-GCM 往返验证）
 * 运行：node test/wechatpay.test.mjs
 */
import assert from 'node:assert/strict';
import {
  pemToDer,
  buildAuthorizationHeader,
  createWechatNativeOrder,
  verifyNotificationSignature,
  decryptNotificationResource,
  parseWechatNotification,
} from '../lib/wechatpay.mjs';

let passed = 0;
async function check(name, fn) {
  await fn();
  passed += 1;
  console.log(`  ok  ${name}`);
}

function toPem(buffer, label) {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (const b of bytes) binary += String.fromCharCode(b);
  const b64 = btoa(binary).replace(/(.{64})/g, '$1\n').trim();
  return `-----BEGIN ${label}-----\n${b64}\n-----END ${label}-----`;
}

// 生成一对临时 RSA 密钥（商户侧），用于签名
const merchantPair = await crypto.subtle.generateKey(
  { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
  true,
  ['sign', 'verify'],
);
const merchantPrivatePem = toPem(await crypto.subtle.exportKey('pkcs8', merchantPair.privateKey), 'PRIVATE KEY');
const merchantPublicPem = toPem(await crypto.subtle.exportKey('spki', merchantPair.publicKey), 'PUBLIC KEY');

// 再生成一对，模拟微信平台密钥
const platformPair = await crypto.subtle.generateKey(
  { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
  true,
  ['sign', 'verify'],
);
const platformPrivateKey = platformPair.privateKey;
const platformPublicPem = toPem(await crypto.subtle.exportKey('spki', platformPair.publicKey), 'PUBLIC KEY');

const API_V3_KEY = '0123456789abcdef0123456789abcdef'; // 32 字节
const MCH = { mchId: '1900000001', serialNo: 'TESTSERIAL0001', privateKeyPem: merchantPrivatePem };

async function signMessage(privateKey, message) {
  const sig = await crypto.subtle.sign({ name: 'RSASSA-PKCS1-v1_5' }, privateKey, new TextEncoder().encode(message));
  return btoa(String.fromCharCode(...new Uint8Array(sig)));
}

async function encryptResource(payload, apiV3Key, nonce, associatedData) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(apiV3Key), 'AES-GCM', false, ['encrypt']);
  const ct = await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv: new TextEncoder().encode(nonce), additionalData: new TextEncoder().encode(associatedData), tagLength: 128 },
    key,
    new TextEncoder().encode(JSON.stringify(payload)),
  );
  return { algorithm: 'AEAD_AES_256_GCM', ciphertext: btoa(String.fromCharCode(...new Uint8Array(ct))), nonce, associated_data: associatedData };
}

console.log('PEM 解析');
await check('PKCS8 私钥可解析出 DER', () => {
  const der = pemToDer(merchantPrivatePem);
  assert.ok(der.byteLength > 100);
});
await check('字面量 \\n 的转义 PEM 同样可解析', () => {
  const escaped = merchantPrivatePem.replace(/\n/g, '\\n');
  assert.ok(pemToDer(escaped).byteLength > 100);
});
await check('空 PEM 抛错', () => {
  assert.throws(() => pemToDer(''), /PEM/);
});

console.log('\n请求签名');
await check('Authorization 头格式正确且可被公钥验证', async () => {
  const body = JSON.stringify({ a: 1 });
  const auth = await buildAuthorizationHeader({
    ...MCH,
    method: 'POST',
    urlPath: '/v3/pay/transactions/native',
    body,
    timestamp: 1700000000,
    nonce: 'abc123',
  });
  assert.match(auth.header, /^WECHATPAY2-SHA256-RSA2048 /);
  assert.match(auth.header, /mchid="1900000001"/);
  assert.match(auth.header, /serial_no="TESTSERIAL0001"/);
  assert.match(auth.header, /timestamp="1700000000"/);
  assert.match(auth.header, /nonce_str="abc123"/);

  // 用商户公钥验证签名串
  const pub = await crypto.subtle.importKey('spki', pemToDer(merchantPublicPem), { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
  const ok = await crypto.subtle.verify(
    { name: 'RSASSA-PKCS1-v1_5' },
    pub,
    Uint8Array.from(atob(auth.signature), (c) => c.charCodeAt(0)),
    new TextEncoder().encode(auth.message),
  );
  assert.equal(ok, true);
  assert.equal(auth.message, `POST\n/v3/pay/transactions/native\n1700000000\nabc123\n${body}\n`);
});
await check('缺少商户号抛错', async () => {
  await assert.rejects(() => buildAuthorizationHeader({ ...MCH, mchId: '', method: 'POST', urlPath: '/x' }), /微信商户配置不完整/);
});

console.log('\nNative 下单');
await check('金额按分传递并返回 code_url', async () => {
  let captured = null;
  const fakeFetch = async (url, init) => {
    captured = { url, init };
    return new Response(JSON.stringify({ code_url: 'weixin://wxpay/bizpayurl?pr=TEST' }), { status: 200 });
  };
  const result = await createWechatNativeOrder({
    appId: 'wxtestappid',
    mchId: MCH.mchId,
    serialNo: MCH.serialNo,
    privateKeyPem: merchantPrivatePem,
    outTradeNo: 'T20261212001',
    description: '文匠 Markdown_Office 终身版',
    amountYuan: '19.90',
    notifyUrl: 'https://wojingfang.cn/api/pay/wx-notify',
    fetchImpl: fakeFetch,
  });
  assert.equal(result.code_url, 'weixin://wxpay/bizpayurl?pr=TEST');
  assert.equal(result.amount, '19.90');

  const sent = JSON.parse(captured.init.body);
  assert.equal(sent.amount.total, 1990);
  assert.equal(sent.amount.currency, 'CNY');
  assert.equal(sent.out_trade_no, 'T20261212001');
  assert.equal(sent.notify_url, 'https://wojingfang.cn/api/pay/wx-notify');
  assert.equal(sent.appid, 'wxtestappid');
  assert.ok(captured.init.headers.Authorization.startsWith('WECHATPAY2-SHA256-RSA2048 '));
  assert.match(captured.url, /\/v3\/pay\/transactions\/native$/);
});
await check('微信返回错误时抛出可读信息', async () => {
  const fakeFetch = async () => new Response(JSON.stringify({ code: 'PARAM_ERROR', message: '签名错误' }), { status: 401 });
  await assert.rejects(
    () => createWechatNativeOrder({
      appId: 'wxtestappid', mchId: MCH.mchId, serialNo: MCH.serialNo, privateKeyPem: merchantPrivatePem,
      outTradeNo: 'T1', description: 'x', amountYuan: 1, notifyUrl: 'https://e.cn/n', fetchImpl: fakeFetch,
    }),
    /微信下单失败/,
  );
});
await check('非法金额被拦截', async () => {
  await assert.rejects(
    () => createWechatNativeOrder({
      appId: 'a', mchId: MCH.mchId, serialNo: MCH.serialNo, privateKeyPem: merchantPrivatePem,
      outTradeNo: 'T1', description: 'x', amountYuan: 0, notifyUrl: 'https://e.cn/n',
    }),
    /金额不合法/,
  );
});

console.log('\n回调验签与解密');
const notifyBody = JSON.stringify({ id: 'evt-1', event_type: 'TRANSACTION.SUCCESS', resource_type: 'encrypt-resource' });

function makeHeaders(timestamp, nonce, signature) {
  return new Headers({
    'Wechatpay-Timestamp': String(timestamp),
    'Wechatpay-Nonce': nonce,
    'Wechatpay-Signature': signature,
    'Wechatpay-Serial': 'PLATFORM-SERIAL',
  });
}

await check('合法签名通过校验', async () => {
  const ts = 1700000000;
  const nonce = 'nonce123';
  const sig = await signMessage(platformPrivateKey, `${ts}\n${nonce}\n${notifyBody}\n`);
  const r = await verifyNotificationSignature({
    headers: makeHeaders(ts, nonce, sig), rawBody: notifyBody,
    platformPublicKeyPem: platformPublicPem, nowSeconds: ts,
  });
  assert.equal(r.ok, true);
});
await check('报文被篡改则验签失败', async () => {
  const ts = 1700000000;
  const nonce = 'nonce123';
  const sig = await signMessage(platformPrivateKey, `${ts}\n${nonce}\n${notifyBody}\n`);
  const r = await verifyNotificationSignature({
    headers: makeHeaders(ts, nonce, sig), rawBody: notifyBody + ' ',
    platformPublicKeyPem: platformPublicPem, nowSeconds: ts,
  });
  assert.equal(r.ok, false);
});
await check('时间戳过期被拒绝', async () => {
  const ts = 1700000000;
  const nonce = 'n';
  const sig = await signMessage(platformPrivateKey, `${ts}\n${nonce}\n${notifyBody}\n`);
  const r = await verifyNotificationSignature({
    headers: makeHeaders(ts, nonce, sig), rawBody: notifyBody,
    platformPublicKeyPem: platformPublicPem, nowSeconds: ts + 3600,
  });
  assert.equal(r.ok, false);
  assert.match(r.reason, /时间戳/);
});
await check('未配置平台公钥一律拒绝', async () => {
  const r = await verifyNotificationSignature({ headers: makeHeaders(1700000000, 'n', 'x'), rawBody: notifyBody, platformPublicKeyPem: '' });
  assert.equal(r.ok, false);
});
await check('AES-GCM 解密还原出交易字段', async () => {
  const payload = {
    mchid: MCH.mchId, appid: 'wxtestappid', out_trade_no: 'T20261212001',
    transaction_id: '4200001234202612120000000001', trade_state: 'SUCCESS',
    amount: { total: 1990, payer_total: 1990, currency: 'CNY' },
  };
  const resource = await encryptResource(payload, API_V3_KEY, 'abcdef123456', 'transaction');
  const data = await decryptNotificationResource(resource, API_V3_KEY);
  assert.equal(data.out_trade_no, 'T20261212001');
  assert.equal(data.trade_state, 'SUCCESS');
  assert.equal(data.amount.total, 1990);
});
await check('错误密钥解密失败', async () => {
  const resource = await encryptResource({ a: 1 }, API_V3_KEY, 'abcdef123456', 'transaction');
  await assert.rejects(() => decryptNotificationResource(resource, 'ffffffffffffffffffffffffffffffff'));
});
await check('APIv3 密钥长度不足抛错', async () => {
  await assert.rejects(() => decryptNotificationResource({ algorithm: 'AEAD_AES_256_GCM', ciphertext: 'x', nonce: 'n' }, 'short'), /32 位/);
});

console.log('\n回调整体处理');
await check('验签 + 解密串联成功', async () => {
  const payload = { out_trade_no: 'T20261212001', transaction_id: '4200001', trade_state: 'SUCCESS' };
  const resource = await encryptResource(payload, API_V3_KEY, 'nonce-xxxxxx', 'transaction');
  const body = JSON.stringify({ id: 'e1', event_type: 'TRANSACTION.SUCCESS', resource });
  const ts = 1700000000;
  const nonce = 'nn';
  const sig = await signMessage(platformPrivateKey, `${ts}\n${nonce}\n${body}\n`);
  const r = await parseWechatNotification({
    headers: makeHeaders(ts, nonce, sig), rawBody: body,
    platformPublicKeyPem: platformPublicPem, apiV3Key: API_V3_KEY, nowSeconds: ts,
  });
  assert.equal(r.ok, true);
  assert.equal(r.data.trade_state, 'SUCCESS');
});
await check('签名不合法时不再解密', async () => {
  const body = JSON.stringify({ id: 'e1', resource: {} });
  const r = await parseWechatNotification({
    headers: makeHeaders(1700000000, 'n', 'bad'), rawBody: body,
    platformPublicKeyPem: platformPublicPem, apiV3Key: API_V3_KEY, nowSeconds: 1700000000,
  });
  assert.equal(r.ok, false);
});

console.log(`\n全部通过：${passed} 项`);
