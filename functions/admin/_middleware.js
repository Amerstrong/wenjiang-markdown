/**
 * Cloudflare Pages Function — /admin/* 口令门禁
 *
 * 作用：访问 https://wojingfang.cn/admin/ 或其任何子路径（含 index.html、config.yml）时，
 * 必须先在一个口令页输入管理员口令；通过后发一个 HttpOnly 的签名 Cookie（默认 8 小时），
 * 才放行到 Decap CMS 后台（后面仍有 GitHub 授权那一层）。
 *
 * 需要的环境变量（Cloudflare Pages → Settings → Variables and Secrets）：
 *   ADMIN_PASSWORD        必填，管理员口令，至少 8 位；未配置时本函数一律 503（失败关闭，不会裸奔）
 *   ADMIN_SESSION_SECRET  可选，Cookie 签名用的盐；不填则从 ADMIN_PASSWORD 派生
 *
 * 路由：
 *   GET  /admin/_logout   清除 Cookie
 *   POST /admin/_auth     校验口令（登录页表单提交目标）
 *   其余 /admin/*         无有效 Cookie 时只返回登录页或 401
 *
 * 说明：口令只在 Worker 里比较（比较的是 SHA-256 摘要 + 等长异或，避免时序泄露），
 * 不写任何日志；连续 5 次输错按来源 IP 锁 10 分钟（单实例内存计数，够用）。
 */

const COOKIE_NAME = "__Host-takeoff_admin";
const SESSION_TTL_SECONDS = 8 * 60 * 60;
const LOCK_LIMIT = 5;
const LOCK_WINDOW_MS = 10 * 60 * 1000;
const MAX_BODY_CHARS = 4096;

const encoder = new TextEncoder();

/** ip -> { failures, first, lockedUntil } */
const attempts = new Map();

function pruneAttempts(now) {
  if (attempts.size < 500) return;
  for (const [key, value] of attempts) {
    if (value.lockedUntil <= now && now - value.first > LOCK_WINDOW_MS) attempts.delete(key);
  }
}

function lockState(ip, now) {
  const entry = attempts.get(ip);
  if (!entry) return 0;
  if (entry.lockedUntil > now) return Math.ceil((entry.lockedUntil - now) / 1000);
  if (now - entry.first > LOCK_WINDOW_MS) attempts.delete(ip);
  return 0;
}

function recordFailure(ip, now) {
  pruneAttempts(now);
  const entry = attempts.get(ip) || { failures: 0, first: now, lockedUntil: 0 };
  if (now - entry.first > LOCK_WINDOW_MS) {
    entry.failures = 0;
    entry.first = now;
    entry.lockedUntil = 0;
  }
  entry.failures += 1;
  if (entry.failures >= LOCK_LIMIT) {
    entry.lockedUntil = now + LOCK_WINDOW_MS;
    entry.failures = 0;
  }
  attempts.set(ip, entry);
}

function clearFailures(ip) {
  attempts.delete(ip);
}

async function sleep(ms) {
  await new Promise((resolve) => setTimeout(resolve, ms));
}

function toBase64Url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

async function sha256Bytes(text) {
  return new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(text)));
}

async function hmacBytes(secret, message) {
  const key = await crypto.subtle.importKey(
    "raw",
    encoder.encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  return new Uint8Array(await crypto.subtle.sign("HMAC", key, encoder.encode(message)));
}

function safeEqualBytes(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a[i] ^ b[i];
  return diff === 0;
}

function safeEqualText(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i += 1) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

async function passwordMatches(input, expected) {
  const [a, b] = await Promise.all([sha256Bytes(input), sha256Bytes(expected)]);
  return safeEqualBytes(a, b);
}

function signingSecret(env) {
  const custom = (env.ADMIN_SESSION_SECRET || "").trim();
  return custom ? custom : `pw-session:${env.ADMIN_PASSWORD}`;
}

async function issueToken(env) {
  const exp = String(Math.floor(Date.now() / 1000) + SESSION_TTL_SECONDS);
  const sig = toBase64Url(await hmacBytes(signingSecret(env), `takeoff-admin:v1:${exp}`));
  return `${exp}.${sig}`;
}

async function verifyToken(env, token) {
  if (!token) return false;
  const dot = token.indexOf(".");
  if (dot <= 0) return false;
  const exp = token.slice(0, dot);
  const sig = token.slice(dot + 1);
  if (!/^\d{10,12}$/.test(exp)) return false;
  if (Number(exp) < Math.floor(Date.now() / 1000)) return false;
  const expected = toBase64Url(await hmacBytes(signingSecret(env), `takeoff-admin:v1:${exp}`));
  return safeEqualText(sig, expected);
}

function getCookie(request, name) {
  const raw = request.headers.get("Cookie") || "";
  for (const part of raw.split(";")) {
    const eq = part.indexOf("=");
    if (eq < 0) continue;
    if (part.slice(0, eq).trim() === name) {
      try {
        return decodeURIComponent(part.slice(eq + 1).trim());
      } catch (_err) {
        return "";
      }
    }
  }
  return "";
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const BASE_CSS = `
  *{box-sizing:border-box}
  body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px;
    background:#f4f3ef;color:#1b1b1b;font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}
  .card{width:100%;max-width:380px;background:#fff;border:1px solid #e3e1da;border-radius:14px;padding:30px 28px 26px;
    box-shadow:0 12px 32px rgba(20,20,20,.06)}
  .kicker{margin:0 0 6px;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#7a7a72}
  h1{margin:0 0 8px;font-size:21px;line-height:1.35;font-weight:650}
  p.lead{margin:0 0 20px;color:#5c5c55;font-size:14px}
  label{display:block;margin:0 0 6px;font-size:13px;color:#3d3d38}
  input[type=password]{width:100%;height:44px;padding:0 12px;border:1px solid #d6d4cc;border-radius:9px;font-size:15px;
    background:#fff;color:#1b1b1b;outline:none}
  input[type=password]:focus{border-color:#1b1b1b;box-shadow:0 0 0 3px rgba(27,27,27,.08)}
  button{width:100%;height:44px;margin-top:14px;border:0;border-radius:9px;background:#1b1b1b;color:#fff;
    font-size:15px;font-weight:600;cursor:pointer}
  button:hover{background:#333}
  .msg{margin:0 0 16px;padding:10px 12px;border-radius:9px;font-size:13.5px;line-height:1.5}
  .msg.err{background:#fdf0ef;color:#9d2c22;border:1px solid #f3d3cf}
  .msg.warn{background:#fdf7e8;color:#8a5a10;border:1px solid #f0e2bd}
  .foot{margin:18px 0 0;font-size:12.5px;color:#8a8a82;text-align:center}
  code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;background:#f0efea;padding:1px 5px;border-radius:4px}
  ol{margin:14px 0 0;padding-left:20px;color:#4a4a44;font-size:13.5px}
  li{margin:6px 0}
`;

function htmlResponse(body, status = 200) {
  return new Response(body, {
    status,
    headers: {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store, max-age=0",
      "X-Content-Type-Options": "nosniff",
      "X-Frame-Options": "DENY",
      "Referrer-Policy": "no-referrer",
      "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    },
  });
}

function loginPage({ status = 200, error = "", lockSeconds = 0 } = {}) {
  let notice = "";
  if (lockSeconds > 0) {
    notice = `<p class="msg warn">口令连续输错次数过多，请约 ${Math.ceil(lockSeconds / 60)} 分钟后再试。</p>`;
  } else if (error) {
    notice = `<p class="msg err">${escapeHtml(error)}</p>`;
  }
  const body = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>官网后台 · 管理员验证</title>
<style>${BASE_CSS}</style>
</head>
<body>
<main class="card">
  <p class="kicker">wojingfang.cn</p>
  <h1>官网后台</h1>
  <p class="lead">这里是管理员入口，需要输入口令后才能继续到文章编辑页面。</p>
  ${notice}
  <form method="post" action="/admin/_auth" autocomplete="off">
    <label for="pw">管理员口令</label>
    <input id="pw" name="password" type="password" autocomplete="current-password" required minlength="8" autofocus>
    <button type="submit">进入后台</button>
  </form>
  <p class="foot">登录状态保持 8 小时 · 与工作台的管理员口令相互独立</p>
</main>
</body>
</html>`;
  return htmlResponse(body, status);
}

function setupPage() {
  const body = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>官网后台 · 尚未配置</title>
<style>${BASE_CSS}</style>
</head>
<body>
<main class="card">
  <p class="kicker">wojingfang.cn</p>
  <h1>后台尚未启用</h1>
  <p class="msg warn">没有检测到环境变量 <code>ADMIN_PASSWORD</code>，为保证安全后台暂时关闭。</p>
  <ol>
    <li>Cloudflare 控制台 → Workers &amp; Pages → 本站项目 → Settings → Variables and Secrets；</li>
    <li>新增变量 <code>ADMIN_PASSWORD</code>，至少 8 位，类型选 Secret；</li>
    <li>保存后在 Deployments 里对最新一次部署点 Retry deployment；</li>
    <li>回到本页刷新，输入口令即可。</li>
  </ol>
</main>
</body>
</html>`;
  return htmlResponse(body, 503);
}

function redirect(location, extraHeaders = {}) {
  return new Response(null, {
    status: 303,
    headers: { Location: location, "Cache-Control": "no-store", ...extraHeaders },
  });
}

function sessionCookie(token, maxAge) {
  return `${COOKIE_NAME}=${encodeURIComponent(token)}; Path=/; Max-Age=${maxAge}; HttpOnly; Secure; SameSite=Lax`;
}

export async function onRequest(context) {
  const { request, env, next } = context;
  const url = new URL(request.url);
  const path = url.pathname;

  const password = (env.ADMIN_PASSWORD || "").trim();
  if (password.length < 8) return setupPage();

  const now = Date.now();
  const ip = request.headers.get("CF-Connecting-IP") || "unknown";

  if (path === "/admin/_logout") {
    return redirect("/admin/", { "Set-Cookie": sessionCookie("", 0) });
  }

  if (path === "/admin/_auth") {
    if (request.method !== "POST") return redirect("/admin/");
    const locked = lockState(ip, now);
    if (locked > 0) return loginPage({ status: 429, lockSeconds: locked });

    let submitted = "";
    try {
      const raw = (await request.text()).slice(0, MAX_BODY_CHARS);
      submitted = new URLSearchParams(raw).get("password") || "";
    } catch (_err) {
      submitted = "";
    }
    submitted = submitted.trim();

    if (submitted && (await passwordMatches(submitted, password))) {
      clearFailures(ip);
      const token = await issueToken(env);
      return redirect("/admin/", { "Set-Cookie": sessionCookie(token, SESSION_TTL_SECONDS) });
    }

    recordFailure(ip, now);
    await sleep(600);
    const lockedNow = lockState(ip, now + 600);
    return loginPage({
      status: lockedNow > 0 ? 429 : 401,
      error: "口令不正确，请重试。",
      lockSeconds: lockedNow,
    });
  }

  if (await verifyToken(env, getCookie(request, COOKIE_NAME))) {
    return next();
  }

  const accept = request.headers.get("Accept") || "";
  if (request.method === "GET" && accept.includes("text/html")) {
    return loginPage({ status: 401 });
  }
  return new Response("401 需要先登录：请用浏览器打开 /admin/ 输入口令。\n", {
    status: 401,
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Robots-Tag": "noindex, nofollow",
    },
  });
}
