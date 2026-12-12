/**
 * 文匠算号算法一致性测试
 * 运行：node test/wenjiang.test.mjs
 *
 * 参考值由 md2word-pro/src/auth.py 的 v2 算法（Python hashlib）生成，
 * 逐字符比对，确保 Cloudflare Worker 端生成的激活码与历史客户端 100% 通用。
 */
import assert from 'node:assert/strict';
import {
  md5Hex,
  normalizeMachineCode,
  isValidMachineCode,
  wenjiangKeygen,
} from '../lib/wenjiang.mjs';

let passed = 0;
function check(name, fn) {
  fn();
  passed += 1;
  console.log(`  ok  ${name}`);
}

// 测试专用盐值：仅用于验证算法实现，与生产盐值无关。
// 生产盐值通过 Cloudflare Secret（WENJIANG_SALT）注入，不得写入仓库。
const SALT = 'test-only-salt';

// ── 1. MD5 规范测试向量 ──
const MD5_VECTORS = [
  ['', 'd41d8cd98f00b204e9800998ecf8427e'],
  ['a', '0cc175b9c0f1b6a831c399e269772661'],
  ['abc', '900150983cd24fb0d6963f7d28e17f72'],
  ['message digest', 'f96b697d7cb7938d525a2f31aaf161d0'],
  ['abcdefghijklmnopqrstuvwxyz', 'c3fcd3d76192e4007dfb496cca67e13b'],
  ['The quick brown fox jumps over the lazy dog', '9e107d9d372bb6826bd81d3542a419d6'],
  // 跨 64 字节分组边界
  ['a'.repeat(55), 'ef1772b6dff9a122358552954ad0df65'],
  ['a'.repeat(56), '3b0c8ac703f828b04c6c197006d17218'],
  ['a'.repeat(64), '014842d480b571495a4a0363793f7367'],
  ['a'.repeat(80), 'b15af9cdabbaea0516866a33d8fd0f98'],
  ['a'.repeat(119), '8a7bd0732ed6a28ce75f6dabc90e1613'],
  ['a'.repeat(120), '5f61c0ccad4cac44c75ff505e1f1e537'],
  ['a'.repeat(128), 'e510683b3f5ffe4093d021808bc6ff70'],
];

console.log('MD5 规范向量');
for (const [input, expected] of MD5_VECTORS) {
  check(`md5(${JSON.stringify(input.slice(0, 20))}${input.length > 20 ? '…' : ''})`, () => {
    assert.equal(md5Hex(input), expected);
  });
}

// ── 2. 机器码归一化 ──
console.log('\n机器码归一化');
check('去横杠并转大写', () => {
  assert.equal(normalizeMachineCode('8bd-afef-d90a-b'), '8BDAFEFD90AB');
});
check('去空白', () => {
  assert.equal(normalizeMachineCode(' 8BDAFEFD90AB '), '8BDAFEFD90AB');
});
check('空值安全', () => {
  assert.equal(normalizeMachineCode(null), '');
  assert.equal(normalizeMachineCode(undefined), '');
});
check('12 位十六进制校验通过', () => {
  assert.equal(isValidMachineCode('8BDAFEFD90AB'), true);
});
check('非 16 进制字符被拒', () => {
  assert.equal(isValidMachineCode('GGGGGGGGGGGG'), false);
});
check('长度不足被拒', () => {
  assert.equal(isValidMachineCode('8BDAFEFD90A'), false);
});
check('长度超限被拒', () => {
  assert.equal(isValidMachineCode('8BDAFEFD90AB1'), false);
});
check('小写被拒（应先归一化）', () => {
  assert.equal(isValidMachineCode('8bdafefd90ab'), false);
});

// ── 3. 与 Python 参考实现逐字符比对 ──
// 参考值来源：python -c "hashlib.md5((mc+SALT).encode()).hexdigest()[:16].upper()"
console.log('\n算号结果与 Python 参考实现一致');
const KEYGEN_VECTORS = [
  ['8BDAFEFD90AB', '67B855A2C06C1328'],
  ['9C1F2A3B4C5D', '0479D861B57EF36C'],
  ['000000000000', '4B769F9F9B52CB5D'],
  ['ABCDEFABCDEF', '4E8DCA7C0F65ECFF'],
  ['FFFFFFFFFFFF', '2AE6659E42C3BA29'],
];
for (const [mc, expected] of KEYGEN_VECTORS) {
  check(`wenjiangKeygen(${mc})`, () => {
    assert.equal(wenjiangKeygen(mc, SALT), expected);
  });
}

console.log('\n带横杠输入与小写输入等价');
check('8bd-afef-d90a-b → 同码', () => {
  assert.equal(wenjiangKeygen('8bd-afef-d90a-b', SALT), '67B855A2C06C1328');
});

check('缺少 SALT 抛错', () => {
  assert.throws(() => wenjiangKeygen('8BDAFEFD90AB', ''), /WENJIANG_SALT/);
});

console.log(`\n全部通过：${passed} 项`);
