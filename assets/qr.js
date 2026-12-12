/* 由 build.py 自动生成，请勿直接修改；源码见 lib/qrcode.mjs */
(function(){
/**
 * 轻量二维码生成器（纯 JS，无外部依赖，可在浏览器直接运行）
 *
 * 用途：把微信 Native 下单返回的 code_url 渲染成扫码图。
 * 支持范围：字节模式、纠错等级 M、版本 1–10（最多约 213 字节，足够容纳 code_url）。
 *
 * 正确性由 test/qrcode.test.mjs 与 Python `qrcode` 库逐模块比对保证。
 */

// 纠错等级 M 的分块参数： [每块纠错码字数, 组1块数, 组1数据码字数, 组2块数, 组2数据码字数]
const RS_BLOCKS_M = {
  1: [10, 1, 16, 0, 0],
  2: [16, 1, 28, 0, 0],
  3: [26, 1, 44, 0, 0],
  4: [18, 2, 32, 0, 0],
  5: [24, 2, 43, 0, 0],
  6: [16, 4, 27, 0, 0],
  7: [18, 4, 31, 0, 0],
  8: [22, 2, 38, 2, 39],
  9: [22, 3, 36, 2, 37],
  10: [26, 4, 43, 1, 44],
};

const ALIGNMENT_POSITIONS = {
  1: [],
  2: [6, 18],
  3: [6, 22],
  4: [6, 26],
  5: [6, 30],
  6: [6, 34],
  7: [6, 22, 38],
  8: [6, 24, 42],
  9: [6, 26, 46],
  10: [6, 28, 50],
};

const REMAINDER_BITS = { 1: 0, 2: 7, 3: 7, 4: 7, 5: 7, 6: 7, 7: 0, 8: 0, 9: 0, 10: 0 };

const MAX_VERSION = 10;
const MIN_VERSION = 1;

// ── GF(256) 与 Reed-Solomon ─────────────────────────────
const GF_EXP = new Uint8Array(512);
const GF_LOG = new Uint8Array(256);
(function buildGaloisField() {
  let x = 1;
  for (let i = 0; i < 255; i += 1) {
    GF_EXP[i] = x;
    GF_LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i += 1) GF_EXP[i] = GF_EXP[i - 255];
})();

function gfMul(a, b) {
  if (a === 0 || b === 0) return 0;
  return GF_EXP[GF_LOG[a] + GF_LOG[b]];
}

function rsGeneratorPoly(degree) {
  let poly = [1];
  for (let i = 0; i < degree; i += 1) {
    const next = new Array(poly.length + 1).fill(0);
    for (let j = 0; j < poly.length; j += 1) {
      next[j] ^= poly[j];
      next[j + 1] ^= gfMul(poly[j], GF_EXP[i]);
    }
    poly = next;
  }
  return poly;
}

function rsEncode(data, eccLen) {
  const gen = rsGeneratorPoly(eccLen);
  const result = new Array(eccLen).fill(0);
  for (const byte of data) {
    const factor = byte ^ result[0];
    result.shift();
    result.push(0);
    for (let i = 0; i < eccLen; i += 1) {
      result[i] ^= gfMul(gen[i + 1], factor);
    }
  }
  return result;
}

// ── 码流构造 ───────────────────────────────────────────
function charCountBits(version) {
  return version <= 9 ? 8 : 16;
}

function dataCapacityBits(version) {
  const [, b1, d1, b2, d2] = RS_BLOCKS_M[version];
  return (b1 * d1 + b2 * d2) * 8;
}

function pickVersion(byteLength) {
  for (let v = MIN_VERSION; v <= MAX_VERSION; v += 1) {
    const needed = 4 + charCountBits(v) + byteLength * 8;
    if (needed <= dataCapacityBits(v)) return v;
  }
  throw new Error(`内容过长（${byteLength} 字节），超出二维码容量上限`);
}

class BitBuffer {
  constructor() {
    this.bits = [];
  }
  put(value, length) {
    for (let i = length - 1; i >= 0; i -= 1) {
      this.bits.push((value >>> i) & 1);
    }
  }
  get length() {
    return this.bits.length;
  }
}

function buildCodewords(bytes, version) {
  const capacity = dataCapacityBits(version);
  const buffer = new BitBuffer();
  buffer.put(0b0100, 4); // 字节模式
  buffer.put(bytes.length, charCountBits(version));
  for (const b of bytes) buffer.put(b, 8);

  // 终止符与字节对齐
  const terminator = Math.min(4, capacity - buffer.length);
  buffer.put(0, terminator);
  while (buffer.length % 8 !== 0) buffer.bits.push(0);

  const dataCodewords = [];
  for (let i = 0; i < buffer.length; i += 8) {
    let byte = 0;
    for (let j = 0; j < 8; j += 1) byte = (byte << 1) | buffer.bits[i + j];
    dataCodewords.push(byte);
  }
  // 填充字节
  const padBytes = [0xec, 0x11];
  let padIndex = 0;
  const totalData = capacity / 8;
  while (dataCodewords.length < totalData) {
    dataCodewords.push(padBytes[padIndex % 2]);
    padIndex += 1;
  }
  return dataCodewords;
}

function interleave(dataCodewords, version) {
  const [eccLen, b1, d1, b2, d2] = RS_BLOCKS_M[version];
  const blocks = [];
  let offset = 0;
  for (let i = 0; i < b1; i += 1) {
    blocks.push(dataCodewords.slice(offset, offset + d1));
    offset += d1;
  }
  for (let i = 0; i < b2; i += 1) {
    blocks.push(dataCodewords.slice(offset, offset + d2));
    offset += d2;
  }

  const eccBlocks = blocks.map((block) => rsEncode(block, eccLen));
  const result = [];
  const maxData = Math.max(...blocks.map((b) => b.length));
  for (let i = 0; i < maxData; i += 1) {
    for (const block of blocks) {
      if (i < block.length) result.push(block[i]);
    }
  }
  for (let i = 0; i < eccLen; i += 1) {
    for (const block of eccBlocks) result.push(block[i]);
  }
  result.push(...new Array(REMAINDER_BITS[version] || 0).fill(0));
  return result;
}

// ── 矩阵构造 ───────────────────────────────────────────
function createMatrix(version) {
  const size = version * 4 + 17;
  const modules = Array.from({ length: size }, () => new Array(size).fill(false));
  const reserved = Array.from({ length: size }, () => new Array(size).fill(false));

  const setModule = (r, c, dark) => {
    modules[r][c] = dark;
    reserved[r][c] = true;
  };

  // 定位图形 + 分隔符
  const placeFinder = (row, col) => {
    for (let r = -1; r <= 7; r += 1) {
      for (let c = -1; c <= 7; c += 1) {
        const rr = row + r;
        const cc = col + c;
        if (rr < 0 || rr >= size || cc < 0 || cc >= size) continue;
        const inside = r >= 0 && r <= 6 && c >= 0 && c <= 6;
        const dark = inside && (r === 0 || r === 6 || c === 0 || c === 6 || (r >= 2 && r <= 4 && c >= 2 && c <= 4));
        setModule(rr, cc, dark);
      }
    }
  };
  placeFinder(0, 0);
  placeFinder(0, size - 7);
  placeFinder(size - 7, 0);

  // 定时图形
  for (let i = 8; i < size - 8; i += 1) {
    const dark = i % 2 === 0;
    setModule(6, i, dark);
    setModule(i, 6, dark);
  }

  // 校正图形
  const positions = ALIGNMENT_POSITIONS[version];
  for (const r of positions) {
    for (const c of positions) {
      if ((r === 6 && c === 6) || (r === 6 && c === size - 7) || (r === size - 7 && c === 6)) continue;
      for (let dr = -2; dr <= 2; dr += 1) {
        for (let dc = -2; dc <= 2; dc += 1) {
          const dark = Math.max(Math.abs(dr), Math.abs(dc)) !== 1;
          setModule(r + dr, c + dc, dark);
        }
      }
    }
  }

  // 预留格式信息区
  for (let i = 0; i < 9; i += 1) {
    if (!reserved[8][i]) { modules[8][i] = false; reserved[8][i] = true; }
    if (!reserved[i][8]) { modules[i][8] = false; reserved[i][8] = true; }
  }
  for (let i = 0; i < 8; i += 1) {
    if (!reserved[8][size - 1 - i]) { modules[8][size - 1 - i] = false; reserved[8][size - 1 - i] = true; }
    if (!reserved[size - 1 - i][8]) { modules[size - 1 - i][8] = false; reserved[size - 1 - i][8] = true; }
  }

  // 固定暗模块
  setModule(size - 8, 8, true);

  // 预留版本信息区（v7+）
  if (version >= 7) {
    for (let i = 0; i < 6; i += 1) {
      for (let j = 0; j < 3; j += 1) {
        setModule(i, size - 11 + j, false);
        setModule(size - 11 + j, i, false);
      }
    }
  }

  return { size, modules, reserved, setModule };
}

function placeData(matrix, codewords) {
  const { size, modules, reserved } = matrix;
  const bits = [];
  for (const byte of codewords) {
    for (let i = 7; i >= 0; i -= 1) bits.push((byte >>> i) & 1);
  }

  let bitIndex = 0;
  let upward = true;
  for (let col = size - 1; col > 0; col -= 2) {
    if (col === 6) col -= 1;
    for (let step = 0; step < size; step += 1) {
      const row = upward ? size - 1 - step : step;
      for (let c = 0; c < 2; c += 1) {
        const cc = col - c;
        if (reserved[row][cc]) continue;
        modules[row][cc] = bitIndex < bits.length ? bits[bitIndex] === 1 : false;
        bitIndex += 1;
      }
    }
    upward = !upward;
  }
}

const MASKS = [
  (r, c) => (r + c) % 2 === 0,
  (r) => r % 2 === 0,
  (r, c) => c % 3 === 0,
  (r, c) => (r + c) % 3 === 0,
  (r, c) => (Math.floor(r / 2) + Math.floor(c / 3)) % 2 === 0,
  (r, c) => ((r * c) % 2) + ((r * c) % 3) === 0,
  (r, c) => (((r * c) % 2) + ((r * c) % 3)) % 2 === 0,
  (r, c) => (((r + c) % 2) + ((r * c) % 3)) % 2 === 0,
];

function applyMask(matrix, maskIndex) {
  const { size, modules, reserved } = matrix;
  const fn = MASKS[maskIndex];
  for (let r = 0; r < size; r += 1) {
    for (let c = 0; c < size; c += 1) {
      if (!reserved[r][c] && fn(r, c)) modules[r][c] = !modules[r][c];
    }
  }
}

function bchDigit(value) {
  let digit = 0;
  let v = value;
  while (v !== 0) {
    digit += 1;
    v >>>= 1;
  }
  return digit;
}

function formatBits(maskIndex) {
  const ecLevelM = 0b00;
  const data = (ecLevelM << 3) | maskIndex;
  let d = data << 10;
  const g15 = 0b10100110111;
  while (bchDigit(d) - bchDigit(g15) >= 0) {
    d ^= g15 << (bchDigit(d) - bchDigit(g15));
  }
  return ((data << 10) | d) ^ 0b101010000010010;
}

function versionBits(version) {
  let d = version << 12;
  const g18 = 0b1111100100101;
  while (bchDigit(d) - bchDigit(g18) >= 0) {
    d ^= g18 << (bchDigit(d) - bchDigit(g18));
  }
  return (version << 12) | d;
}

function writeFormatInfo(matrix, maskIndex) {
  const { size, modules, setModule } = matrix;
  const bits = formatBits(maskIndex);

  for (let i = 0; i < 15; i += 1) {
    // 标准规定：位置 0 存放最高位（bit14），依次向低位
    const dark = ((bits >>> (14 - i)) & 1) === 1;
    // 左上角
    if (i < 6) setModule(8, i, dark);
    else if (i === 6) setModule(8, 7, dark);
    else if (i === 7) setModule(8, 8, dark);
    else if (i === 8) setModule(7, 8, dark);
    else setModule(14 - i, 8, dark);

    // 第二份格式信息：低位段在左下竖排，高位段在右上横排
    if (i < 7) setModule(size - 1 - i, 8, dark);
    else setModule(8, size - 15 + i, dark);
  }
  setModule(size - 8, 8, true);
}

function writeVersionInfo(matrix, version) {
  if (version < 7) return;
  const { size, setModule } = matrix;
  const bits = versionBits(version);
  for (let i = 0; i < 18; i += 1) {
    const dark = ((bits >>> i) & 1) === 1;
    const row = Math.floor(i / 3);
    const col = i % 3;
    setModule(row, size - 11 + col, dark);
    setModule(size - 11 + col, row, dark);
  }
}

function penalty(matrix) {
  const { size, modules } = matrix;
  let score = 0;

  // 规则 1：连续同色 ≥5
  for (let r = 0; r < size; r += 1) {
    let run = 1;
    for (let c = 1; c < size; c += 1) {
      if (modules[r][c] === modules[r][c - 1]) run += 1;
      else { if (run >= 5) score += 3 + (run - 5); run = 1; }
    }
    if (run >= 5) score += 3 + (run - 5);
  }
  for (let c = 0; c < size; c += 1) {
    let run = 1;
    for (let r = 1; r < size; r += 1) {
      if (modules[r][c] === modules[r - 1][c]) run += 1;
      else { if (run >= 5) score += 3 + (run - 5); run = 1; }
    }
    if (run >= 5) score += 3 + (run - 5);
  }

  // 规则 2：2x2 同色块
  for (let r = 0; r < size - 1; r += 1) {
    for (let c = 0; c < size - 1; c += 1) {
      const v = modules[r][c];
      if (v === modules[r][c + 1] && v === modules[r + 1][c] && v === modules[r + 1][c + 1]) score += 3;
    }
  }

  // 规则 3：类定位图形
  const pattern = [true, false, true, true, true, false, true];
  const checkLine = (line) => {
    for (let i = 0; i + 6 < line.length; i += 1) {
      let match = true;
      for (let k = 0; k < 7; k += 1) {
        if (line[i + k] !== pattern[k]) { match = false; break; }
      }
      if (!match) continue;
      const before = line.slice(Math.max(0, i - 4), i);
      const after = line.slice(i + 7, i + 11);
      const beforeLight = before.length === 4 && before.every((v) => !v);
      const afterLight = after.length === 4 && after.every((v) => !v);
      if (beforeLight || afterLight) score += 40;
    }
  };
  for (let r = 0; r < size; r += 1) checkLine(modules[r]);
  for (let c = 0; c < size; c += 1) checkLine(modules.map((row) => row[c]));

  // 规则 4：黑白比例
  let dark = 0;
  for (const row of modules) for (const v of row) if (v) dark += 1;
  const percent = (dark * 100) / (size * size);
  score += Math.floor(Math.abs(percent - 50) / 5) * 10;

  return score;
}

/**
 * 生成二维码矩阵。
 * @param {string} text 待编码内容
 * @param {object} [options]
 * @param {number} [options.version] 强制版本（测试用）
 * @param {number} [options.mask] 强制掩码（测试用）
 * @returns {{version:number, size:number, modules:boolean[][], mask:number}}
 */
function createQrMatrix(text, options = {}) {
  const bytes = new TextEncoder().encode(String(text));
  const version = options.version || pickVersion(bytes.length);
  if (!RS_BLOCKS_M[version]) {
    throw new Error(`不支持的二维码版本：${version}`);
  }
  if (bytes.length > dataCapacityBits(version) / 8) {
    throw new Error('内容过长，无法装入指定版本');
  }

  const matrix = createMatrix(version);
  const codewords = interleave(buildCodewords(bytes, version), version);
  placeData(matrix, codewords);

  let bestMask = options.mask;
  if (bestMask === undefined) {
    let bestScore = Infinity;
    for (let m = 0; m < 8; m += 1) {
      const clone = {
        size: matrix.size,
        modules: matrix.modules.map((row) => row.slice()),
        reserved: matrix.reserved,
        setModule: matrix.setModule,
      };
      applyMask(clone, m);
      writeFormatInfo(clone, m);
      writeVersionInfo(clone, version);
      const score = penalty(clone);
      if (score < bestScore) { bestScore = score; bestMask = m; }
    }
  }

  applyMask(matrix, bestMask);
  writeFormatInfo(matrix, bestMask);
  writeVersionInfo(matrix, version);

  return { version, size: matrix.size, modules: matrix.modules, mask: bestMask };
}

/**
 * 渲染为 SVG 字符串，可直接插入 DOM。
 */
function renderQrSvg(text, { size = 220, margin = 2, dark = '#111', light = '#fff' } = {}) {
  const { modules, version } = createQrMatrix(text);
  const count = modules.length;
  const total = count + margin * 2;

  let path = '';
  for (let r = 0; r < count; r += 1) {
    for (let c = 0; c < count; c += 1) {
      if (modules[r][c]) path += `M${c + margin} ${r + margin}h1v1h-1z`;
    }
  }

  return `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 ${total} ${total}" shape-rendering="crispEdges" role="img" aria-label="微信支付二维码" data-qr-version="${version}"><rect width="${total}" height="${total}" fill="${light}"/><path d="${path}" fill="${dark}"/></svg>`;
}

/** 输出矩阵的紧凑文本表示（测试用） */
function matrixToString(modules) {
  return modules.map((row) => row.map((v) => (v ? '1' : '0')).join('')).join('\n');
}

window.FBQr = { createQrMatrix: createQrMatrix, renderQrSvg: renderQrSvg };
})();
