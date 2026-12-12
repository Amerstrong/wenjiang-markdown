/**
 * Worker 自助激活接口测试（D1 / KV 全内存模拟，不联网）
 * 运行：node test/worker.test.mjs
 *
 * 覆盖第 4 步要求的 4 个场景：
 *   A 有效订单 + 第 1 台机器码 → 成功算号
 *   B 同订单 + 相同机器码 → 幂等返回原码，绑定数仍为 1
 *   C 同订单 + 第 2、3 台 → 成功
 *   D 同订单 + 第 4 台 → 拦截
 * 外加：未支付、订单不存在、产品不匹配、机器码非法、缺少盐值
 */
import assert from 'node:assert/strict';
import worker from '../worker.js';
import { wenjiangKeygen } from '../lib/wenjiang.mjs';

// 测试专用盐值：仅用于验证接口逻辑，与生产盐值无关
const SALT = 'test-only-salt';

let passed = 0;
async function check(name, fn) {
  await fn();
  passed += 1;
  console.log(`  ok  ${name}`);
}

function makeDB(orders) {
  return {
    prepare(sql) {
      let bound = [];
      const stmt = {
        bind(...args) { bound = args; return stmt; },
        async first() {
          if (/FROM orders WHERE out_trade_no/.test(sql)) {
            return orders[bound[0]] || null;
          }
          return null;
        },
        async run() { return { success: true, meta: {} }; },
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
    async get(key) { return store.has(key) ? store.get(key) : null; },
    async put(key, value) { store.set(key, String(value)); },
    async delete(key) { store.delete(key); },
  };
}

function newEnv(orders) {
  return {
    DB: makeDB(orders),
    ACTIVATION_KV: makeKV(),
    WENJIANG_SALT: SALT,
  };
}

async function activate(env, body) {
  const res = await worker.fetch(
    new Request('https://wojingfang.cn/api/activate/wenjiang', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
    env,
  );
  return { status: res.status, data: await res.json() };
}

const ORDER = '20261212000001';
const orders = {
  [ORDER]: { out_trade_no: ORDER, product_id: 'wenjiang', status: 'PAID' },
};

console.log('场景 A：有效订单 + 第 1 台机器码');
const env = newEnv(orders);
await check('第 1 台成功且与 Python 参考值逐字符一致', async () => {
  const { status, data } = await activate(env, { order_no: ORDER, machine_code: '8BDAFEFD90AB' });
  assert.equal(status, 200);
  assert.equal(data.ok, true);
  assert.equal(data.activation_code, '67B855A2C06C1328');
  assert.equal(data.activation_code, wenjiangKeygen('8BDAFEFD90AB', SALT));
  assert.equal(data.bound, 1);
  assert.equal(data.max, 3);
  assert.equal(data.idempotent, undefined);
});

console.log('\n场景 B：同订单 + 相同机器码重复请求');
await check('幂等返回原码，绑定数仍为 1', async () => {
  const { status, data } = await activate(env, { order_no: ORDER, machine_code: '8bd-afef-d90a-b' });
  assert.equal(status, 200);
  assert.equal(data.ok, true);
  assert.equal(data.idempotent, true);
  assert.equal(data.activation_code, '67B855A2C06C1328');
  assert.equal(data.bound, 1);
});

console.log('\n场景 C：同订单 + 第 2、3 台新机器码');
await check('第 2 台成功', async () => {
  const { status, data } = await activate(env, { order_no: ORDER, machine_code: '9C1F2A3B4C5D' });
  assert.equal(status, 200);
  assert.equal(data.ok, true);
  assert.equal(data.activation_code, '0479D861B57EF36C');
  assert.equal(data.bound, 2);
});
await check('第 3 台成功', async () => {
  const { status, data } = await activate(env, { order_no: ORDER, machine_code: '000000000000' });
  assert.equal(status, 200);
  assert.equal(data.ok, true);
  assert.equal(data.activation_code, '4B769F9F9B52CB5D');
  assert.equal(data.bound, 3);
});

console.log('\n场景 D：同订单 + 第 4 台新机器码');
await check('拦截并提示已达 3 台上限', async () => {
  const { status, data } = await activate(env, { order_no: ORDER, machine_code: 'FFFFFFFFFFFF' });
  assert.equal(status, 409);
  assert.equal(data.ok, false);
  assert.equal(data.code, 'DEVICE_LIMIT_REACHED');
  assert.equal(data.bound, 3);
  assert.match(data.message, /3/);
});
await check('超限后已绑定的机器码仍可幂等取回', async () => {
  const { status, data } = await activate(env, { order_no: ORDER, machine_code: '9C1F2A3B4C5D' });
  assert.equal(status, 200);
  assert.equal(data.idempotent, true);
  assert.equal(data.activation_code, '0479D861B57EF36C');
});

console.log('\n边界与错误');
await check('缺订单号 → 400', async () => {
  const e = newEnv(orders);
  const { status } = await activate(e, { order_no: '', machine_code: '8BDAFEFD90AB' });
  assert.equal(status, 400);
});
await check('缺机器码 → 400', async () => {
  const e = newEnv(orders);
  const { status } = await activate(e, { order_no: ORDER, machine_code: '' });
  assert.equal(status, 400);
});
await check('机器码格式错误 → 400', async () => {
  const e = newEnv(orders);
  const { status, data } = await activate(e, { order_no: ORDER, machine_code: 'XYZ' });
  assert.equal(status, 400);
  assert.match(data.message, /机器码格式/);
});
await check('订单不存在 → 404', async () => {
  const e = newEnv(orders);
  const { status, data } = await activate(e, { order_no: 'NOPE', machine_code: '8BDAFEFD90AB' });
  assert.equal(status, 404);
  assert.equal(data.code, 'ORDER_NOT_FOUND');
});
await check('订单未支付 → 403', async () => {
  const e = newEnv({ X: { out_trade_no: 'X', product_id: 'wenjiang', status: 'PENDING' } });
  const { status, data } = await activate(e, { order_no: 'X', machine_code: '8BDAFEFD90AB' });
  assert.equal(status, 403);
  assert.equal(data.code, 'ORDER_NOT_PAID');
});
await check('非文匠订单 → 403', async () => {
  const e = newEnv({ Y: { out_trade_no: 'Y', product_id: 'filebeam_pro', status: 'PAID' } });
  const { status, data } = await activate(e, { order_no: 'Y', machine_code: '8BDAFEFD90AB' });
  assert.equal(status, 403);
  assert.equal(data.code, 'PRODUCT_MISMATCH');
});
await check('历史组合包订单可直接自助激活', async () => {
  const e = newEnv({ Z: { out_trade_no: 'Z', product_id: 'bundle_pack', status: 'PAID' } });
  const { status, data } = await activate(e, { order_no: 'Z', machine_code: 'ABCDEFABCDEF' });
  assert.equal(status, 200);
  assert.equal(data.ok, true);
  assert.equal(data.activation_code, '4E8DCA7C0F65ECFF');
});
await check('缺少 WENJIANG_SALT → 500', async () => {
  const e = newEnv(orders);
  delete e.WENJIANG_SALT;
  const { status, data } = await activate(e, { order_no: ORDER, machine_code: '8BDAFEFD90AB' });
  assert.equal(status, 500);
  assert.match(data.message, /WENJIANG_SALT/);
});
await check('KV 建立了订单槽位与机器码索引', async () => {
  const e = newEnv(orders);
  await activate(e, { order_no: ORDER, machine_code: '8BDAFEFD90AB' });
  const slot = JSON.parse(await e.ACTIVATION_KV.get(`wj:order:${ORDER}`));
  assert.equal(slot.max, 3);
  assert.equal(slot.machines.length, 1);
  assert.equal(slot.machines[0].machine_code, '8BDAFEFD90AB');
  const idx = JSON.parse(await e.ACTIVATION_KV.get('wj:mc:8BDAFEFD90AB'));
  assert.equal(idx.order_no, ORDER);
  assert.equal(idx.activation_code, '67B855A2C06C1328');
});

console.log('\n支付宝配置读取与兼容命名');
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

await check('缺少支付宝配置时报出具体缺失项', async () => {
  const e = newEnv(orders);
  const { status, data } = await payCreate(e, { product_id: 'wenjiang', pay_method: 'alipay' });
  assert.equal(status, 500);
  assert.deepEqual(data.missing, ['ALI_APP_ID', 'ALI_PRIVATE_KEY', 'ALI_PUBLIC_KEY']);
  assert.match(data.message, /ALI_APP_ID/);
});

await check('ALI_* 命名可被识别（通过配置检查，止步于签名）', async () => {
  const e = newEnv(orders);
  e.ALI_APP_ID = 'app-id-placeholder';
  e.ALI_PRIVATE_KEY = 'not-a-real-pem';
  e.ALI_PUBLIC_KEY = 'public-key-placeholder';
  const { status, data } = await payCreate(e, { product_id: 'wenjiang', pay_method: 'alipay' });
  assert.equal(status, 500);
  assert.doesNotMatch(data.message, /配置缺失/);
  assert.match(data.message, /创建订单失败/);
});

await check('ALIPAY_* 旧命名同样被识别', async () => {
  const e = newEnv(orders);
  e.ALIPAY_APP_ID = 'app-id-placeholder';
  e.ALIPAY_PRIVATE_KEY = 'not-a-real-pem';
  e.ALIPAY_PUBLIC_KEY = 'public-key-placeholder';
  const { status, data } = await payCreate(e, { product_id: 'wenjiang', pay_method: 'alipay' });
  assert.equal(status, 500);
  assert.doesNotMatch(data.message, /配置缺失/);
  assert.match(data.message, /创建订单失败/);
});

await check('微信分支不依赖支付宝配置', async () => {
  const e = newEnv(orders);
  const { status, data } = await payCreate(e, { product_id: 'wenjiang', pay_method: 'wechat' });
  assert.equal(status, 500);
  assert.match(data.message, /微信支付配置缺失/);
  assert.deepEqual(data.missing, ['WECHAT_APP_ID', 'WECHAT_MCH_ID', 'WECHAT_MCH_SERIAL_NO', 'WECHAT_PRIVATE_KEY']);
});

await check('配置自检接口只返回布尔值', async () => {
  const e = newEnv(orders);
  e.ALI_APP_ID = 'app-id-placeholder';
  const res = await worker.fetch(new Request('https://wojingfang.cn/api/pay/config-check'), e);
  const data = await res.json();
  assert.equal(data.alipay.app_id, true);
  assert.equal(data.alipay.private_key, false);
  assert.deepEqual(data.alipay.missing.includes('ALI_PRIVATE_KEY'), true);
  assert.equal(data.wenjiang_salt, true);
  assert.equal(JSON.stringify(data).includes('placeholder'), false);
});

console.log(`\n全部通过：${passed} 项`);
