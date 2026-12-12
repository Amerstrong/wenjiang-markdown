/**
 * 文匠 Markdown_Office 激活码算法（Cloudflare Worker 版）
 *
 * 与 Windows 客户端 src/auth.py 的 v2 算法逐字符一致：
 *   机器码 = MD5(MachineGuid)[:12].upper()          （客户端生成后展示给用户）
 *   激活码 = MD5(机器码UPPER + SALT)[:16].upper()
 *
 * 注意：SALT 不得硬编码，调用方必须传入 env.WENJIANG_SALT。
 * 历史盐值中的 "mexret" 是原始笔误写法，必须原样保留才能与老码通用。
 *
 * Workers 运行时的 WebCrypto 不提供 MD5，这里自带一份纯 JS 实现，
 * 不依赖 Node/第三方库，且可通过 test/wenjiang.test.mjs 与 Python 参考实现比对。
 */

const MD5_SHIFT = [
  7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
  5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
  4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
  6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
];

// K[i] = floor(abs(sin(i + 1)) * 2^32)，MD5 规范定义的常量表
const MD5_K = (() => {
  const table = new Uint32Array(64);
  for (let i = 0; i < 64; i += 1) {
    table[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 0x100000000) >>> 0;
  }
  return table;
})();

function rotl32(value, bits) {
  return ((value << bits) | (value >>> (32 - bits))) >>> 0;
}

const encoder = new TextEncoder();

/** 计算字节数组的 MD5，返回 16 字节摘要 */
export function md5Bytes(bytes) {
  const len = bytes.length;
  const bitLen = len * 8;
  const total = Math.ceil((len + 9) / 64) * 64;

  const buffer = new Uint8Array(total);
  buffer.set(bytes);
  buffer[len] = 0x80;

  const view = new DataView(buffer.buffer);
  view.setUint32(total - 8, bitLen >>> 0, true);
  view.setUint32(total - 4, Math.floor(bitLen / 0x100000000) >>> 0, true);

  let a0 = 0x67452301;
  let b0 = 0xefcdab89;
  let c0 = 0x98badcfe;
  let d0 = 0x10325476;

  const words = new Uint32Array(16);

  for (let offset = 0; offset < total; offset += 64) {
    for (let i = 0; i < 16; i += 1) {
      words[i] = view.getUint32(offset + i * 4, true);
    }

    let a = a0;
    let b = b0;
    let c = c0;
    let d = d0;

    for (let i = 0; i < 64; i += 1) {
      let f;
      let g;
      if (i < 16) {
        f = (b & c) | (~b & d);
        g = i;
      } else if (i < 32) {
        f = (d & b) | (~d & c);
        g = (5 * i + 1) & 15;
      } else if (i < 48) {
        f = b ^ c ^ d;
        g = (3 * i + 5) & 15;
      } else {
        f = c ^ (b | ~d);
        g = (7 * i) & 15;
      }

      const next = d;
      d = c;
      c = b;
      const sum = (a + f + MD5_K[i] + words[g]) >>> 0;
      b = (b + rotl32(sum, MD5_SHIFT[i])) >>> 0;
      a = next;
    }

    a0 = (a0 + a) >>> 0;
    b0 = (b0 + b) >>> 0;
    c0 = (c0 + c) >>> 0;
    d0 = (d0 + d) >>> 0;
  }

  const digest = new Uint8Array(16);
  const out = new DataView(digest.buffer);
  out.setUint32(0, a0, true);
  out.setUint32(4, b0, true);
  out.setUint32(8, c0, true);
  out.setUint32(12, d0, true);
  return digest;
}

/** 计算字符串（UTF-8）的 MD5，返回小写十六进制 */
export function md5Hex(text) {
  const digest = md5Bytes(encoder.encode(String(text)));
  let hex = '';
  for (let i = 0; i < digest.length; i += 1) {
    hex += digest[i].toString(16).padStart(2, '0');
  }
  return hex;
}

/**
 * 归一化用户输入的机器码：去横杠、去空白、转大写。
 * 客户端展示格式为 8BD-AFEF-D90A-B，用户可能带横杠粘贴。
 */
export function normalizeMachineCode(input) {
  return String(input == null ? '' : input)
    .replace(/[-\s]/g, '')
    .toUpperCase();
}

/** 机器码格式校验：12 位大写十六进制 */
export function isValidMachineCode(machineCode) {
  return /^[0-9A-F]{12}$/.test(machineCode);
}

/**
 * 生成 16 位文匠激活码。
 * @param {string} machineCode 原始或带横杠的机器码
 * @param {string} salt env.WENJIANG_SALT
 */
export function wenjiangKeygen(machineCode, salt) {
  if (!salt) {
    throw new Error('WENJIANG_SALT 未配置');
  }
  const normalized = normalizeMachineCode(machineCode);
  return md5Hex(normalized + salt).slice(0, 16).toUpperCase();
}
