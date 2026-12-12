/**
 * 二维码生成器正确性测试
 * 与 Python `qrcode` 库生成的矩阵逐模块比对（8 种掩码全覆盖）。
 * 运行：node test/qrcode.test.mjs
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createQrMatrix, matrixToString, renderQrSvg } from '../lib/qrcode.mjs';

const fixture = JSON.parse(readFileSync(new URL('./fixtures/qrcode-reference.json', import.meta.url), 'utf8'));

let passed = 0;
function check(name, fn) {
  fn();
  passed += 1;
  console.log(`  ok  ${name}`);
}

console.log('与 Python qrcode 逐模块比对（纠错等级 M）');
for (const item of fixture) {
  const label = item.text.length > 28 ? `${item.text.slice(0, 28)}…` : item.text;
  check(`v${item.version} / ${item.bytes}B / ${JSON.stringify(label)}`, () => {
    for (let mask = 0; mask < 8; mask += 1) {
      const qr = createQrMatrix(item.text, { version: item.version, mask });
      const actual = matrixToString(qr.modules).split('\n');
      const expected = item.masks[String(mask)];
      assert.deepEqual(actual, expected, `掩码 ${mask} 不一致`);
    }
  });
}

console.log('\n版本与掩码选择');
check('自动选出与参考一致的版本', () => {
  assert.equal(createQrMatrix('weixin://wxpay/bizpayurl?pr=TEST1234').version, 3);
});
check('自动选出的掩码在 0–7 范围内', () => {
  const qr = createQrMatrix('https://wojingfang.cn/api/pay/status?order_no=202612121234567890&from=wx');
  assert.ok(qr.mask >= 0 && qr.mask <= 7);
});
check('版本随内容长度递增', () => {
  const small = createQrMatrix('a'.repeat(10));
  const large = createQrMatrix('a'.repeat(150));
  assert.ok(large.version > small.version);
});
check('空字符串也能生成', () => {
  const qr = createQrMatrix('');
  assert.equal(qr.version, 1);
  assert.equal(qr.size, 21);
});
check('超长内容抛错', () => {
  assert.throws(() => createQrMatrix('a'.repeat(300)), /内容过长/);
});

console.log('\nSVG 输出');
check('返回合法 SVG 且包含坐标路径', () => {
  const svg = renderQrSvg('weixin://wxpay/bizpayurl?pr=TEST1234');
  assert.match(svg, /^<svg xmlns="http:\/\/www\.w3\.org\/2000\/svg"/);
  assert.match(svg, /<path d="M/);
  assert.match(svg, /data-qr-version="3"/);
});
check('自定义尺寸写入 width/height', () => {
  const svg = renderQrSvg('x', { size: 180 });
  assert.match(svg, /width="180"/);
  assert.match(svg, /height="180"/);
});

console.log(`\n全部通过：${passed} 项`);
