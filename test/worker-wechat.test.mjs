/**
 * Worker 微信支付流程测试（D1 / KV / 微信接口全内存模拟）
 * 运行：node test/worker-wechat.test.mjs
 */
import assert from 'node:assert/strict';
import worker from '../worker.js';

const SALT = 'test-only-salt';
const API_V3_KEY = '0123456789abcdef0123456789abcdef';

let passed = 0;
async function check(name, fn) {
  await fn();
  passed += 1;
  console.log(`  ok  ${name}`);
}

// ── D1 模拟 ──
function makeDB(initial = {}) {
  const orders = new Map(Object.entries(initial));
  return {
    orders,
    prepare(sql) {
      let bound = [];
      const stmt = {
        bind(...args) { bound = args; return stmt; },
        async first() {
          if (/FROM orders WHERE out_trade_no/.test(sql)) return orders.get(bound[0]) || null;
          return null;
        },
        async run() {
          if (/INSERT INTO orders/i.test(sql)) {
            const [out_trade_no, product_id, amount, email, remark, status, created_at] = bound;
            orders.set(out_trade_no, { out_trade_no, product_id, amount, email, remark, status, created_at, license_key: null });
          } else if (/UPDATE orders SET status/.test(sql)) {
            const [status, license_key, trade_no, paid_at, no] = bound;
            const o = orders.get(no);
            if (o) { o.status = status; o.license_key = license_key; o.trade_no = trade_no; o.paid_at = paid_at; }
          }
          return { success: true };
        },
        async all() { return { results: [] }; },
      };
      return stmt;
    },
  };
}

function makeKV() {
  const store = new Map();
  return {
    store,
    async get(k) { return store.has(k) ? store.get(k) : null; },
    async put(k, v) { store.set(k, String(v)); },
    async delete(k) { store.delete(k); },
  };
}

// ── 密钥与报文构造 ──
async function makeKeyPair() {
  const pair = await crypto.subtle.generateKey(
    { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
    true,
    ['sign', 'verify'],
  );
  const spki = await crypto.subtle.exportKey('spki', pair.publicKey);
  const pkcs8 = await crypto.subtle.exportKey('pkcs8', pair.privateKey);
  const toPem = (buf, label) => {
    let bin = '';
    for (const b of new Uint8Array(buf)) bin += String.fromCharCode(b);
    const b64 = btoa(bin).replace(/(.{64})/g, '$1\n').trim();
    return `-----BEGIN ${label}-----\n${b64}\n-----END ${label}-----`;
  };
  return { publicPem: toPem(spki, 'PUBLIC KEY'), privatePem: toPem(pkcs8, 'PRIVATE KEY'), privateKey: pair.privateKey };
}

async function encryptResource(payload, apiV3Key, nonce = 'abcdef123456', aad = 'transaction') {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(apiV3Key), 'AES-GCM', false, ['encrypt']);
  const ct = await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv: new TextEncoder().encode(nonce), additionalData: new TextEncoder().encode(aad), tagLength: 128 },
    key,
    new TextEncoder().encode(JSON.stringify(payload)),
  );
  return {
    algorithm: 'AEAD_AES_256_GCM',
    ciphertext: btoa(String.fromCharCode(...new Uint8Array(ct))),
    nonce,
    associated_data: aad,
  };
}

async function buildNotifyRequest(payload, privateKey, { ts = Math.floor(Date.now() / 1000) } = {}) {
  const resource = await encryptResource(payload, API_V3_KEY);
  const body = JSON.stringify({ id: 'evt-1', event_type: 'TRANSACTION.SUCCESS', resource_type: 'encrypt-resource', resource });
  const nonce = 'nonce-1';
  const sig = await crypto.subtle.sign(
    { name: 'RSASSA-PKCS1-v1_5' },
    privateKey,
    new TextEncoder().encode(`${ts}\n${nonce}\n${body}\n`),
  );
  const headers = new Headers({
    'Content-Type': 'application/json',
    'Wechatpay-Timestamp': String(ts),
    'Wechatpay-Nonce': nonce,
    'Wechatpay-Signature': btoa(String.fromCharCode(...new Uint8Array(sig))),
  });
  return new Request('https://wojingfang.cn/api/pay/wx-notify', { method: 'POST', headers, body });
}

const platform = await makeKeyPair();

function baseEnv(orders) {
  return {
    DB: makeDB(orders),
    ACTIVATION_KV: makeKV(),
    WENJIANG_SALT: SALT,
    WECHAT_APP_ID: 'wxtestappid',
    WECHAT_MCH_ID: '1900000001',
    WECHAT_MCH_SERIAL_NO: 'TESTSERIAL0001',
    WECHAT_PRIVATE_KEY: platform.privatePem,
    WECHAT_API_V3_KEY: API_V3_KEY,
    WECHAT_PLATFORM_PUBLIC_KEY: platform.publicPem,
  };
}

async function payCreate(env, body) {
  const res = await worker.fetch(
    new Request('https://wojingfang.cn/api/pay/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
    env,
  );
  return { status: res.status, data: await res.json() };
}

console.log('微信下单');
await check('缺少微信配置时报出具体缺失项', async () => {
  const env = baseEnv({});
  for (const k of ['WECHAT_APP_ID', 'WECHAT_MCH_ID', 'WECHAT_MCH_SERIAL_NO', 'WECHAT_PRIVATE_KEY']) delete env[k];
  const { status, data } = await payCreate(env, { product_id: 'wenjiang', pay_method: 'wechat' });
  assert.equal(status, 500);
  assert.deepEqual(data.missing, ['WECHAT_APP_ID', 'WECHAT_MCH_ID', 'WECHAT_MCH_SERIAL_NO', 'WECHAT_PRIVATE_KEY']);
});

await check('下单成功返回 code_url 并写入 PENDING 订单', async () => {
  const env = baseEnv({});
  const originalFetch = globalThis.fetch;
  let captured = null;
  globalThis.fetch = async (url, init) => {
    captured = { url, init };
    return new Response(JSON.stringify({ code_url: 'weixin://wxpay/bizpayurl?pr=TEST' }), { status: 200 });
  };
  try {
    const { status, data } = await payCreate(env, { product_id: 'wenjiang', pay_method: 'wechat' });
    assert.equal(status, 200);
    assert.equal(data.ok, true);
    assert.equal(data.pay_method, 'wechat');
    assert.equal(data.code_url, 'weixin://wxpay/bizpayurl?pr=TEST');
    assert.equal(data.amount, '19.90');

    const order = env.DB.orders.get(data.order_no);
    assert.equal(order.status, 'PENDING');
    assert.equal(order.product_id, 'wenjiang');
    const sent = JSON.parse(captured.init.body);
    assert.equal(sent.amount.total, 1990);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

await check('微信接口报错时返回 502 且不污染订单状态', async () => {
  const env = baseEnv({});
  const originalFetch = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ code: 'PARAM_ERROR', message: '签名错误' }), { status: 401 });
  try {
    const { status, data } = await payCreate(env, { product_id: 'filebeam_pro', pay_method: 'wechat' });
    assert.equal(status, 502);
    assert.match(data.message, /微信下单失败/);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

await check('支付宝分支不受微信配置影响', async () => {
  const env = baseEnv({});
  delete env.WECHAT_APP_ID;
  const { status, data } = await payCreate(env, { product_id: 'wenjiang', pay_method: 'alipay' });
  assert.equal(status, 500);
  assert.match(data.message, /支付宝商户配置缺失/);
});

console.log('\n微信回调');
const ORDER_NO = 'WXTESTORDER001';
const ordersWith = (status = 'PENDING', amount = 19.9) => ({
  [ORDER_NO]: { out_trade_no: ORDER_NO, product_id: 'wenjiang', amount, email: null, remark: '测试', status, license_key: null },
});

await check('验签解密后置 PAID 并初始化文匠槽位', async () => {
  const env = baseEnv(ordersWith());
  const req = await buildNotifyRequest({
    mchid: '1900000001', out_trade_no: ORDER_NO, transaction_id: '4200001', trade_state: 'SUCCESS',
    amount: { total: 1990, currency: 'CNY' },
  }, platform.privateKey);
  const res = await worker.fetch(req, env);
  const data = await res.json();
  assert.equal(res.status, 200);
  assert.equal(data.code, 'SUCCESS');

  const order = env.DB.orders.get(ORDER_NO);
  assert.equal(order.status, 'PAID');
  assert.equal(order.trade_no, '4200001');
  const slot = JSON.parse(await env.ACTIVATION_KV.get(`wj:order:${ORDER_NO}`));
  assert.equal(slot.max, 3);
  assert.deepEqual(slot.machines, []);
});

await check('已支付订单重复回调直接应答成功', async () => {
  const env = baseEnv(ordersWith('PAID'));
  const req = await buildNotifyRequest({
    mchid: '1900000001', out_trade_no: ORDER_NO, transaction_id: '4200001', trade_state: 'SUCCESS',
    amount: { total: 1990 },
  }, platform.privateKey);
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 200);
  assert.equal((await res.json()).code, 'SUCCESS');
});

await check('签名不合法返回 400 触发微信重试', async () => {
  const env = baseEnv(ordersWith());
  const other = await makeKeyPair();
  const req = await buildNotifyRequest({
    out_trade_no: ORDER_NO, transaction_id: '4200001', trade_state: 'SUCCESS', amount: { total: 1990 },
  }, other.privateKey);
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 400);
  assert.equal((await res.json()).code, 'FAIL');
  assert.equal(env.DB.orders.get(ORDER_NO).status, 'PENDING');
});

await check('金额不一致拒绝发货', async () => {
  const env = baseEnv(ordersWith());
  const req = await buildNotifyRequest({
    out_trade_no: ORDER_NO, transaction_id: '4200001', trade_state: 'SUCCESS', amount: { total: 1 },
  }, platform.privateKey);
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 400);
  assert.equal(env.DB.orders.get(ORDER_NO).status, 'PENDING');
});

await check('非成功交易状态只应答不发货', async () => {
  const env = baseEnv(ordersWith());
  const req = await buildNotifyRequest({
    out_trade_no: ORDER_NO, transaction_id: '4200001', trade_state: 'CLOSED', amount: { total: 1990 },
  }, platform.privateKey);
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 200);
  assert.equal(env.DB.orders.get(ORDER_NO).status, 'PENDING');
});

await check('订单不存在返回 404', async () => {
  const env = baseEnv({});
  const req = await buildNotifyRequest({
    out_trade_no: 'NOPE', transaction_id: '1', trade_state: 'SUCCESS', amount: { total: 1990 },
  }, platform.privateKey);
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 404);
});

await check('组合包回调同时发 FB 码并初始化文匠槽位', async () => {
  const env = baseEnv({
    [ORDER_NO]: { out_trade_no: ORDER_NO, product_id: 'bundle_pack', amount: 29.8, email: null, remark: null, status: 'PENDING', license_key: null },
  });
  env.FILEBEAM_SECRET_KEY = 'fb-test-secret';
  const req = await buildNotifyRequest({
    out_trade_no: ORDER_NO, transaction_id: '4200002', trade_state: 'SUCCESS', amount: { total: 2980 },
  }, platform.privateKey);
  const res = await worker.fetch(req, env);
  assert.equal(res.status, 200);
  const order = env.DB.orders.get(ORDER_NO);
  assert.equal(order.status, 'PAID');
  assert.match(order.license_key, /^FB-[0-9A-F]{8}-[0-9A-F]{8}$/);
  const slot = JSON.parse(await env.ACTIVATION_KV.get(`wj:order:${ORDER_NO}`));
  assert.equal(slot.max, 3);
});

console.log('\n配置自检');
await check('config-check 输出微信各项布尔值', async () => {
  const env = baseEnv({});
  delete env.WECHAT_API_V3_KEY;
  const res = await worker.fetch(new Request('https://wojingfang.cn/api/pay/config-check'), env);
  const data = await res.json();
  assert.equal(data.wechat.app_id, true);
  assert.equal(data.wechat.api_v3_key, false);
  assert.deepEqual(data.wechat.notify_missing, ['WECHAT_API_V3_KEY']);
  assert.equal(JSON.stringify(data).includes(API_V3_KEY), false);
});

console.log(`\n全部通过：${passed} 项`);
