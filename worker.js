import {
  normalizeMachineCode,
  isValidMachineCode,
  wenjiangKeygen,
} from './lib/wenjiang.mjs';
import {
  createWechatNativeOrder,
  parseWechatNotification,
  WECHAT_NOTIFY_OK,
} from './lib/wechatpay.mjs';

// 支持文匠自助激活的产品（组合包含 FileBeam + 文匠）
const WENJIANG_PRODUCTS = ['wenjiang', 'bundle_pack'];
// 单订单最多绑定的设备数
const WENJIANG_MAX_DEVICES = 3;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    // ── CORS preflight ──
    if (request.method === 'OPTIONS') {
      return new Response(null, {
        headers: {
          'Access-Control-Allow-Origin': '*',
          'Access-Control-Allow-Methods': 'GET, POST, PUT, OPTIONS',
          'Access-Control-Allow-Headers': 'Content-Type, X-Auth-Key',
        }
      });
    }

    const headers = {
      'Content-Type': 'application/json',
      'Access-Control-Allow-Origin': '*',
    };

    // ────────────────────────────────────────
    // 支付配置自检：GET /api/pay/config-check
    // 只返回布尔值，不泄露任何密钥内容
    // ────────────────────────────────────────
    if (url.pathname === '/api/pay/config-check' && request.method === 'GET') {
      const ali = resolveAlipayConfig(env);
      const wx = resolveWechatConfig(env);
      return new Response(JSON.stringify({
        ok: true,
        d1: !!env.DB,
        kv: !!env.ACTIVATION_KV,
        alipay: {
          app_id: !!ali.appId,
          private_key: !!ali.privateKey,
          public_key: !!ali.publicKey,
          missing: ali.missing,
        },
        wechat: {
          app_id: !!wx.appId,
          mch_id: !!wx.mchId,
          serial_no: !!wx.serialNo,
          private_key: !!wx.privateKey,
          api_v3_key: !!wx.apiV3Key,
          platform_public_key: !!wx.platformPublicKey,
          missing: wx.missing,
          notify_missing: wx.notifyMissing,
        },
        filebeam_secret: !!env.FILEBEAM_SECRET_KEY,
        wenjiang_salt: !!env.WENJIANG_SALT,
      }), { headers });
    }

    // ────────────────────────────────────────
    // Alipay PC Website Payment (alipay.trade.page.pay)
    // 1. POST /api/pay/create
    // 2. POST /api/pay/ali-notify
    // 3. GET  /api/pay/status?order_no=xxx
    // ────────────────────────────────────────
    if (url.pathname === '/api/pay/create' && request.method === 'POST') {
      try {
        if (!env.DB) {
          return new Response(JSON.stringify({ ok: false, message: 'D1 数据库未绑定' }), { status: 500, headers });
        }
        const body = await request.json();
        const productId = String(body.product_id || '').trim();
        const email = String(body.email || '').trim().slice(0, 120);
        let remark = '';
        if (body.remark !== undefined && body.remark !== null) {
          if (typeof body.remark !== 'string') {
            return new Response(JSON.stringify({ ok: false, message: '订单备注格式错误' }), { status: 400, headers });
          }
          remark = body.remark.trim();
          if (remark.length > 100) {
            return new Response(JSON.stringify({ ok: false, message: '订单备注不能超过 100 个字符' }), { status: 400, headers });
          }
        }
        const product = PAY_PRODUCTS[productId];

        if (!product) {
          return new Response(JSON.stringify({ ok: false, message: '无效的商品 ID' }), { status: 400, headers });
        }

        // 支付渠道：默认支付宝，支持微信 Native 扫码
        const payMethod = String(body.pay_method || body.channel || 'alipay').trim().toLowerCase();
        const isWechat = payMethod === 'wechat' || payMethod === 'weixin' || payMethod === 'wxpay';
        if (!isWechat && payMethod !== 'alipay') {
          return new Response(JSON.stringify({ ok: false, message: '暂不支持该支付方式' }), { status: 400, headers });
        }

        const outTradeNo = generateOutTradeNo();
        const createdAt = new Date().toISOString();

        // ── 微信支付：Native 扫码下单 ──
        if (isWechat) {
          const wx = resolveWechatConfig(env);
          if (wx.missing.length) {
            return new Response(JSON.stringify({
              ok: false,
              pay_method: 'wechat',
              message: `微信支付配置缺失：未读到 ${wx.missing.join('、')}`,
              missing: wx.missing,
            }), { status: 500, headers });
          }

          await env.DB.prepare(
            'INSERT INTO orders (out_trade_no, product_id, amount, email, remark, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)'
          )
            .bind(outTradeNo, productId, Number(product.amount), email, remark || null, 'PENDING', createdAt)
            .run();

          try {
            const wxOrder = await createWechatNativeOrder({
              appId: wx.appId,
              mchId: wx.mchId,
              serialNo: wx.serialNo,
              privateKeyPem: wx.privateKey,
              outTradeNo,
              description: product.subject,
              amountYuan: product.amount,
              notifyUrl: 'https://wojingfang.cn/api/pay/wx-notify',
            });
            return new Response(JSON.stringify({
              ok: true,
              pay_method: 'wechat',
              order_no: outTradeNo,
              code_url: wxOrder.code_url,
              amount: product.amount,
              subject: product.subject,
              remark: remark || null,
            }), { headers });
          } catch (e) {
            return new Response(JSON.stringify({
              ok: false,
              pay_method: 'wechat',
              message: '微信下单失败: ' + e.message,
            }), { status: 502, headers });
          }
        }

        // ── 支付宝：电脑网站支付 ──
        const ali = resolveAlipayConfig(env);
        if (!ali.appId || !ali.privateKey) {
          return new Response(JSON.stringify({
            ok: false,
            message: `支付宝商户配置缺失：未读到 ${ali.missing.join('、')}`,
            missing: ali.missing,
          }), { status: 500, headers });
        }

        const { timestamp } = getBeijingTimeParts();

        await env.DB.prepare(
          'INSERT INTO orders (out_trade_no, product_id, amount, email, remark, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)'
        )
          .bind(outTradeNo, productId, Number(product.amount), email, remark || null, 'PENDING', createdAt)
          .run();

        // 支付完成后回跳到对应产品页：文匠/组合包回文匠页，FileBeam 回 FileBeam 页
        const returnPage = (productId === 'wenjiang' || productId === 'bundle_pack')
          ? '/tools/wenjiang.html'
          : '/tools/filebeam.html';

        const aliParams = {
          app_id: ali.appId,
          method: 'alipay.trade.page.pay',
          format: 'JSON',
          charset: 'utf-8',
          sign_type: 'RSA2',
          timestamp,
          version: '1.0',
          notify_url: 'https://wojingfang.cn/api/pay/ali-notify',
          return_url: `https://wojingfang.cn${returnPage}`,
          biz_content: JSON.stringify({
            out_trade_no: outTradeNo,
            product_code: 'FAST_INSTANT_TRADE_PAY',
            total_amount: product.amount,
            subject: product.subject,
          }),
        };

        const signContent = buildAlipaySignContent(aliParams, ['sign']);
        const sign = await signAlipayRSA2(signContent, ali.privateKey);
        const query = new URLSearchParams({ ...aliParams, sign });
        const payUrl = `https://openapi.alipay.com/gateway.do?${query.toString()}`;

        return new Response(JSON.stringify({
          ok: true,
          order_no: outTradeNo,
          pay_url: payUrl,
          remark: remark || null,
        }), { headers });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, message: '创建订单失败: ' + e.message }), {
          status: 500,
          headers,
        });
      }
    }

    if (url.pathname === '/api/pay/ali-notify' && request.method === 'POST') {
      const textHeaders = { 'Content-Type': 'text/plain; charset=utf-8' };
      try {
        const ali = resolveAlipayConfig(env);
        if (!env.DB || !ali.publicKey || !ali.appId) {
          return new Response('failure', { status: 500, headers: textHeaders });
        }

        const rawBody = await request.text();
        const formParams = new URLSearchParams(rawBody);
        const paramsObj = {};
        for (const [k, v] of formParams.entries()) {
          paramsObj[k] = v;
        }

        const sign = paramsObj.sign || '';
        const verifyContent = buildAlipaySignContent(paramsObj, ['sign', 'sign_type']);
        const isValidSig = await verifyAlipayRSA2(verifyContent, sign, ali.publicKey);
        if (!isValidSig) {
          return new Response('failure', { status: 400, headers: textHeaders });
        }

        if (paramsObj.app_id !== ali.appId) {
          return new Response('failure', { status: 400, headers: textHeaders });
        }

        if (paramsObj.trade_status !== 'TRADE_SUCCESS' && paramsObj.trade_status !== 'TRADE_FINISHED') {
          return new Response('success', { status: 200, headers: textHeaders });
        }

        const outTradeNo = paramsObj.out_trade_no;
        if (!outTradeNo) {
          return new Response('failure', { status: 400, headers: textHeaders });
        }

        const order = await env.DB.prepare(
          'SELECT out_trade_no, product_id, amount, email, remark, status, license_key FROM orders WHERE out_trade_no = ?'
        )
          .bind(outTradeNo)
          .first();

        if (!order) {
          return new Response('failure', { status: 404, headers: textHeaders });
        }

        const expectedAmount = Number(order.amount).toFixed(2);
        const actualAmount = Number(paramsObj.total_amount).toFixed(2);
        if (expectedAmount !== actualAmount) {
          return new Response('failure', { status: 400, headers: textHeaders });
        }

        // 幂等处理：已是 PAID 直接返回 success
        if (order.status === 'PAID') {
          return new Response('success', { status: 200, headers: textHeaders });
        }

        if (order.status === 'PENDING') {
          await fulfillPaidOrder(env, order, {
            tradeNo: paramsObj.trade_no || '',
            channel: '支付宝',
            tradeNoLabel: '支付宝流水',
            amountYuan: expectedAmount,
          });
        }

        return new Response('success', { status: 200, headers: textHeaders });
      } catch (e) {
        return new Response('failure', { status: 500, headers: textHeaders });
      }
    }

    // ────────────────────────────────────────
    // 微信支付异步回调：POST /api/pay/wx-notify
    // 验签 + AES-GCM 解密 → 复用统一履约逻辑
    // ────────────────────────────────────────
    if (url.pathname === '/api/pay/wx-notify' && request.method === 'POST') {
      const jsonHeaders = { 'Content-Type': 'application/json' };
      const fail = (status, message) => new Response(
        JSON.stringify({ code: 'FAIL', message }),
        { status, headers: jsonHeaders },
      );
      const ack = () => new Response(JSON.stringify(WECHAT_NOTIFY_OK), { status: 200, headers: jsonHeaders });

      try {
        if (!env.DB) return fail(500, 'D1 数据库未绑定');

        const wx = resolveWechatConfig(env);
        if (wx.notifyMissing.length) {
          return fail(500, `微信回调配置缺失：${wx.notifyMissing.join('、')}`);
        }

        const rawBody = await request.text();
        const parsed = await parseWechatNotification({
          headers: request.headers,
          rawBody,
          platformPublicKeyPem: wx.platformPublicKey,
          apiV3Key: wx.apiV3Key,
        });
        if (!parsed.ok) {
          return fail(400, parsed.reason || '回调校验失败');
        }

        const data = parsed.data || {};
        // 非成功态（如 CLOSED / REFUND）只需应答，不发货
        if (data.trade_state !== 'SUCCESS') {
          return ack();
        }

        const outTradeNo = String(data.out_trade_no || '').trim();
        if (!outTradeNo) return fail(400, '回调缺少 out_trade_no');

        const order = await env.DB.prepare(
          'SELECT out_trade_no, product_id, amount, email, remark, status, license_key FROM orders WHERE out_trade_no = ?'
        )
          .bind(outTradeNo)
          .first();

        if (!order) return fail(404, '订单不存在');

        // 幂等：已支付直接应答成功，微信不再重试
        if (order.status === 'PAID') return ack();

        // 金额校验：微信单位为分
        const expectedFen = Math.round(Number(order.amount) * 100);
        const actualFen = Number(data.amount && data.amount.total);
        if (!Number.isFinite(actualFen) || actualFen !== expectedFen) {
          return fail(400, `金额不一致：期望 ${expectedFen} 分，实际 ${actualFen}`);
        }

        await fulfillPaidOrder(env, order, {
          tradeNo: String(data.transaction_id || ''),
          channel: '微信支付',
          tradeNoLabel: '微信流水号',
          amountYuan: (expectedFen / 100).toFixed(2),
        });

        return ack();
      } catch (e) {
        return fail(500, '处理回调失败: ' + e.message);
      }
    }

    if (url.pathname === '/api/pay/status' && request.method === 'GET') {
      try {
        if (!env.DB) {
          return new Response(JSON.stringify({ ok: false, message: 'D1 数据库未绑定' }), { status: 500, headers });
        }
        const orderNo = String(url.searchParams.get('order_no') || '').trim();
        if (!orderNo) {
          return new Response(JSON.stringify({ ok: false, message: '缺少 order_no 参数' }), { status: 400, headers });
        }

        const order = await env.DB.prepare(
          'SELECT status, product_id, license_key, remark FROM orders WHERE out_trade_no = ?'
        )
          .bind(orderNo)
          .first();

        if (!order) {
          return new Response(JSON.stringify({ ok: false, status: 'NOT_FOUND', product_id: null, license_key: null, remark: null }), {
            status: 404,
            headers,
          });
        }

        return new Response(JSON.stringify({
          ok: true,
          status: order.status,
          product_id: order.product_id,
          license_key: order.status === 'PAID' ? order.license_key : null,
          remark: order.remark || null,
        }), { headers });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, message: '查询订单失败: ' + e.message }), {
          status: 500,
          headers,
        });
      }
    }

    // ────────────────────────────────────────
    // 文匠自助激活：POST /api/activate/wenjiang
    // Body: { order_no, machine_code }
    // 规则：订单已支付且属于文匠（wenjiang / bundle_pack）
    //       同一机器码幂等返回原码；单订单最多 3 台新机器码
    // ────────────────────────────────────────
    if (url.pathname === '/api/activate/wenjiang' && request.method === 'POST') {
      try {
        if (!env.DB) {
          return new Response(JSON.stringify({ ok: false, message: 'D1 数据库未绑定' }), { status: 500, headers });
        }
        if (!env.ACTIVATION_KV) {
          return new Response(JSON.stringify({ ok: false, message: 'KV 未绑定' }), { status: 500, headers });
        }
        if (!env.WENJIANG_SALT) {
          return new Response(JSON.stringify({ ok: false, message: '服务端算号密钥未配置（WENJIANG_SALT）' }), { status: 500, headers });
        }

        let payload = {};
        try {
          payload = await request.json();
        } catch {
          return new Response(JSON.stringify({ ok: false, message: '请求格式错误' }), { status: 400, headers });
        }

        const orderNo = String(payload.order_no || '').trim().toUpperCase();
        const machineCode = normalizeMachineCode(payload.machine_code);

        if (!orderNo) {
          return new Response(JSON.stringify({ ok: false, message: '请填写订单号' }), { status: 400, headers });
        }
        if (!machineCode) {
          return new Response(JSON.stringify({ ok: false, message: '请填写机器码' }), { status: 400, headers });
        }
        if (!isValidMachineCode(machineCode)) {
          return new Response(JSON.stringify({
            ok: false,
            message: '机器码格式不正确：应为 12 位大写字母或数字（0-9、A-F）',
          }), { status: 400, headers });
        }

        // 1. 校验 D1 订单
        const order = await env.DB.prepare(
          'SELECT out_trade_no, product_id, status FROM orders WHERE out_trade_no = ?'
        )
          .bind(orderNo)
          .first();

        if (!order) {
          return new Response(JSON.stringify({
            ok: false, code: 'ORDER_NOT_FOUND', message: '未找到该订单，请核对订单号',
          }), { status: 404, headers });
        }
        if (order.status !== 'PAID') {
          return new Response(JSON.stringify({
            ok: false, code: 'ORDER_NOT_PAID', message: '该订单尚未支付成功，请完成支付后再试',
          }), { status: 403, headers });
        }
        if (!WENJIANG_PRODUCTS.includes(order.product_id)) {
          return new Response(JSON.stringify({
            ok: false, code: 'PRODUCT_MISMATCH', message: '该订单不包含文匠 Markdown_Office 授权',
          }), { status: 403, headers });
        }

        // 2. 读取/初始化订单槽位（兼容历史组合包订单：KV 无记录时现场补建）
        const orderKey = `wj:order:${orderNo}`;
        let record = await readJsonKV(env.ACTIVATION_KV, orderKey);
        if (!record) {
          record = createWenjiangRecord(orderNo, order.product_id);
        }
        if (!Array.isArray(record.machines)) record.machines = [];
        record.max = WENJIANG_MAX_DEVICES;

        // 3. 幂等：同机器码重复提交直接返回原码，不额外占名额
        const bound = record.machines.find((m) => m && m.machine_code === machineCode);
        if (bound && bound.activation_code) {
          return new Response(JSON.stringify({
            ok: true,
            idempotent: true,
            order_no: orderNo,
            product_id: record.product_id || order.product_id,
            machine_code: machineCode,
            activation_code: bound.activation_code,
            bound: record.machines.length,
            max: record.max,
            message: '该机器码已绑定，返回原激活码',
          }), { headers });
        }

        // 4. 设备数上限拦截
        if (record.machines.length >= WENJIANG_MAX_DEVICES) {
          return new Response(JSON.stringify({
            ok: false,
            code: 'DEVICE_LIMIT_REACHED',
            order_no: orderNo,
            bound: record.machines.length,
            max: record.max,
            message: `该订单已绑定 ${record.machines.length} 台设备，已达 ${WENJIANG_MAX_DEVICES} 台上限`,
          }), { status: 409, headers });
        }

        // 5. 算号并落库
        const activationCode = wenjiangKeygen(machineCode, env.WENJIANG_SALT);
        const now = new Date().toISOString();
        record.machines.push({
          machine_code: machineCode,
          activation_code: activationCode,
          created_at: now,
        });
        record.updated_at = now;

        // 先写订单槽位，再写机器码反查索引
        await writeJsonKV(env.ACTIVATION_KV, orderKey, record);
        await writeJsonKV(env.ACTIVATION_KV, `wj:mc:${machineCode}`, {
          order_no: orderNo,
          activation_code: activationCode,
          created_at: now,
        });
        // 同步旧索引，保证历史 /query 静默查询仍能命中
        await writeJsonKV(env.ACTIVATION_KV, machineCode, {
          machineCode,
          status: 'done',
          channel: 'wenjiang-self-service',
          submitTime: now,
          activationCode,
          activateTime: now,
          note: orderNo,
        });

        return new Response(JSON.stringify({
          ok: true,
          order_no: orderNo,
          product_id: record.product_id || order.product_id,
          machine_code: machineCode,
          activation_code: activationCode,
          bound: record.machines.length,
          max: record.max,
        }), { headers });
      } catch (e) {
        return new Response(JSON.stringify({ ok: false, message: '生成激活码失败: ' + e.message }), {
          status: 500,
          headers,
        });
      }
    }

    // ────────────────────────────────────────
    // FileBeam stateless activation-code verification
    // POST /api/activate { activation_code }
    // Format: FB-<8 payload chars>-<8 HMAC-SHA256 chars>
    // Zero ACTIVATION_KV reads or writes.
    // ────────────────────────────────────────
    if (url.pathname === '/api/activate' && request.method === 'POST') {
      let activationCode = '';
      try {
        const payload = await request.json();
        activationCode = String(payload.activation_code || '').trim().toUpperCase();
      } catch {
        return new Response(JSON.stringify({ valid: false, message: '请求格式错误' }), {
          status: 400,
          headers,
        });
      }

      if (!activationCode) {
        return new Response(JSON.stringify({ valid: false, message: '激活码不能为空' }), {
          status: 400,
          headers,
        });
      }

      if (!activationCode.startsWith('FB-')) {
        const raw = await env.ACTIVATION_KV.get(activationCode);
        if (!raw) {
          return new Response(JSON.stringify({ valid: false, message: '激活码不存在' }), {
            headers,
          });
        }
        try {
          const legacy = JSON.parse(raw);
          const validLegacy =
            legacy.status === 'done'
            || legacy.activationCode === activationCode
            || legacy.code === activationCode
            || legacy.type === 'license';
          return new Response(JSON.stringify({
            valid: validLegacy,
            product: validLegacy ? (legacy.product || 'Wenjiang_Markdown_Office') : null,
            message: validLegacy ? '激活码验证成功' : '激活码状态无效',
          }), { headers });
        } catch {
          return new Response(JSON.stringify({ valid: false, message: '授权数据异常' }), {
            headers,
          });
        }
      }

      const parts = activationCode.split('-');
      if (
        !env.FILEBEAM_SECRET_KEY
        || parts.length !== 3
        || parts[0] !== 'FB'
        || parts[1].length !== 8
        || parts[2].length !== 8
      ) {
        return new Response(JSON.stringify({ valid: false, message: '激活码格式不正确' }), {
          headers,
        });
      }

      const key = await crypto.subtle.importKey(
        'raw',
        new TextEncoder().encode(env.FILEBEAM_SECRET_KEY),
        { name: 'HMAC', hash: 'SHA-256' },
        false,
        ['sign'],
      );
      const signature = await crypto.subtle.sign(
        'HMAC',
        key,
        new TextEncoder().encode(`FB-${parts[1]}`),
      );
      const expected = Array.from(new Uint8Array(signature))
        .map((byte) => byte.toString(16).padStart(2, '0'))
        .join('')
        .slice(0, 8)
        .toUpperCase();

      if (parts[2] !== expected) {
        return new Response(JSON.stringify({ valid: false, message: '激活码签名无效' }), {
          headers,
        });
      }

      return new Response(JSON.stringify({
        valid: true,
        product: 'FileBeam_Pro',
        message: '激活码验证成功',
      }), {
        headers,
      });
    }

    // ────────────────────────────────────────
    // 1. 用户提交机器码（付款后点按钮触发）
    // ────────────────────────────────────────
    if (url.pathname === '/submit' && request.method === 'POST') {
      try {
        let { machineCode } = await request.json();
        if (machineCode) machineCode = machineCode.toUpperCase();

        if (!machineCode) {
          return new Response(JSON.stringify({ success: false, msg: '机器码不能为空' }), { headers });
        }

        // 检查是否已经提交过
        const existing = await env.ACTIVATION_KV.get(machineCode);
        if (existing) {
          const data = JSON.parse(existing);
          if (data.status === 'done') {
            return new Response(JSON.stringify({ success: true, status: 'done', activation: data.activationCode }), { headers });
          }
          // 已存在但未完成，重新发飞书通知
          const retryText = `通知：新激活订单提醒！用户正在等待...\n机器码: ${machineCode}\n状态: 持续待确认\n\n核实收款后请在卖家后台激活`;
          await sendFeishu(env, retryText);
          return new Response(JSON.stringify({ success: true, status: data.status, msg: '订单已提交，请耐心等待' }), { headers });
        }

        // 新订单写入
        const orderData = {
          machineCode,
          status: 'pending',
          channel: 'website',
          submitTime: new Date().toISOString(),
          activationCode: null,
          note: null
        };
        await env.ACTIVATION_KV.put(machineCode, JSON.stringify(orderData));

        // 飞书通知
        const notifyText = `🌐【网站新订单】\n机器码: ${machineCode}\n状态: 待确认\n\n请核实收款后在卖家后台激活`;
        await sendFeishu(env, notifyText);

        return new Response(JSON.stringify({ success: true, status: 'pending', msg: '提交成功，确认付款后稍作等待即可完成激活' }), { headers });
      } catch (e) {
        return new Response(JSON.stringify({ success: false, msg: '提交格式错误' }), { status: 400, headers });
      }
    }

    // ────────────────────────────────────────
    // 2. 用户查询状态（网页/软件内轮询）
    // ────────────────────────────────────────
    if (url.pathname === '/query') {
      let machineCode = url.searchParams.get('code');
      if (machineCode) machineCode = machineCode.toUpperCase();
      if (!machineCode) {
        return new Response(JSON.stringify({ success: false, msg: '缺少code参数' }), { headers });
      }

      // 采集来源信息
      const srcInfo = getSourceInfo(request, url);

      const raw = await env.ACTIVATION_KV.get(machineCode);
      if (!raw) {
        // 首次查询自动创建订单
        const orderData = {
          machineCode,
          status: 'pending',
          channel: srcInfo.channel,
          submitTime: new Date().toISOString(),
          activationCode: null,
          note: null,
          // 来源追踪字段
          _ip: srcInfo.ip,
          _referer: srcInfo.referer,
          _ua: srcInfo.ua,
          _uaShort: srcInfo.uaShort,
        };
        await env.ACTIVATION_KV.put(machineCode, JSON.stringify(orderData));

        const notifyText = `🚨【新查询订单】\n机器码: ${machineCode}\n来源: ${srcInfo.channel}\n页面: ${srcInfo.referer || '未知'}\nIP: ${srcInfo.ip}\n设备: ${srcInfo.uaShort}\n\n请核实用户是否已付款，确认后在卖家后台激活`;
        await sendFeishu(env, notifyText);

        return new Response(JSON.stringify({ success: false, msg: '订单已创建，等待审核' }), { headers });
      }

      // 已存在的订单：追加更新来源（如首次记录不完整）
      const data = JSON.parse(raw);
      if (!data._ip && srcInfo.ip) {
        data._ip = srcInfo.ip;
        data._referer = data._referer || srcInfo.referer;
        data._ua = data._ua || srcInfo.ua;
        data._uaShort = data._uaShort || srcInfo.uaShort;
        await env.ACTIVATION_KV.put(machineCode, JSON.stringify(data));
      }

      if (data.status === 'done' && data.activationCode) {
        return new Response(JSON.stringify({ success: true, status: 'done', activation: data.activationCode }), { headers });
      }
      return new Response(JSON.stringify({ success: false, status: data.status, msg: '正在处理中，请稍候' }), { headers });
    }

    // ────────────────────────────────────────
    // 3. 卖家激活接口（旧版，兼容树莓派/外部调用）
    //    POST /activate  Header: X-Auth-Key
    // ────────────────────────────────────────
    if (url.pathname === '/activate' && request.method === 'POST') {
      const authKey = request.headers.get('X-Auth-Key');
      if (authKey !== env.ADMIN_KEY) {
        return new Response(JSON.stringify({ success: false, msg: '无权限' }), { status: 403, headers });
      }

      try {
        let { machineCode, activationCode } = await request.json();
        if (machineCode) machineCode = machineCode.toUpperCase();
        if (!machineCode || !activationCode) {
          return new Response(JSON.stringify({ success: false, msg: '参数不完整' }), { status: 400, headers });
        }

        const raw = await env.ACTIVATION_KV.get(machineCode);
        let data = raw ? JSON.parse(raw) : { machineCode, submitTime: new Date().toISOString(), channel: 'manual', note: null };
        data.status = 'done';
        data.activationCode = activationCode;
        data.activateTime = new Date().toISOString();
        await env.ACTIVATION_KV.put(machineCode, JSON.stringify(data));

        return new Response(JSON.stringify({ success: true, msg: '激活码写入成功' }), { headers });
      } catch (e) {
        return new Response(JSON.stringify({ success: false, msg: '请求格式错误' }), { status: 400, headers });
      }
    }

    // ────────────────────────────────────────
    // 4. 获取待处理订单（兼容旧版树莓派拉取）
    // ────────────────────────────────────────
    if (url.pathname === '/pending' && request.method === 'GET') {
      const authKey = request.headers.get('X-Auth-Key');
      if (authKey !== env.ADMIN_KEY) return new Response('Unauthorized', { status: 403 });

      try {
        const orders = await getAllOrders(env);
        const pending = orders.filter(o => o.status === 'pending').map(o => o.machineCode);
        return new Response(JSON.stringify(pending), { headers });
      } catch (e) {
        return new Response(JSON.stringify([]), { headers });
      }
    }

    // ════════════════════════════════════════
    // 新增：卖家后台 Admin API
    // ════════════════════════════════════════

    // ────────────────────────────────────────
    // 5. 卖家一键激活（HMAC自动算号）
    //    POST /admin/activate  Header: X-Auth-Key
    //    Body: { machineCode, note? }
    // ────────────────────────────────────────
    if (url.pathname === '/admin/activate' && request.method === 'POST') {
      const authKey = request.headers.get('X-Auth-Key');
      if (authKey !== env.ADMIN_KEY) {
        return new Response(JSON.stringify({ success: false, msg: '密码错误，无权限' }), { status: 403, headers });
      }

      try {
        let { machineCode, note, product_id } = await request.json();
        if (machineCode) machineCode = machineCode.trim().toUpperCase();
        if (!machineCode) {
          return new Response(JSON.stringify({ success: false, msg: '机器码不能为空' }), { status: 400, headers });
        }

        // 产品类型：filebeam（默认，HMAC 32 位码）或 wenjiang（MD5 16 位码）
        const productType = String(product_id || 'filebeam').trim().toLowerCase();
        let activationCode;
        if (productType === 'wenjiang') {
          if (!env.WENJIANG_SALT) {
            return new Response(JSON.stringify({ success: false, msg: '服务端算号密钥未配置（WENJIANG_SALT）' }), { status: 500, headers });
          }
          const normalized = normalizeMachineCode(machineCode);
          if (!isValidMachineCode(normalized)) {
            return new Response(JSON.stringify({ success: false, msg: '文匠机器码格式不正确：应为 12 位大写字母或数字' }), { status: 400, headers });
          }
          machineCode = normalized;
          activationCode = wenjiangKeygen(normalized, env.WENJIANG_SALT);
        } else if (productType === 'filebeam') {
          activationCode = await generateActivationCode(machineCode, env.HMAC_SECRET || env.ADMIN_KEY);
        } else {
          return new Response(JSON.stringify({ success: false, msg: '不支持的产品类型' }), { status: 400, headers });
        }

        // 写入/更新 KV
        const raw = await env.ACTIVATION_KV.get(machineCode);
        let data = raw ? JSON.parse(raw) : {
          machineCode,
          submitTime: new Date().toISOString(),
          channel: 'xianyu',
        };
        data.status = 'done';
        data.activationCode = activationCode;
        data.activateTime = new Date().toISOString();
        data.note = note || data.note || null;
        await env.ACTIVATION_KV.put(machineCode, JSON.stringify(data));

        return new Response(JSON.stringify({
          success: true,
          activationCode,
          machineCode,
          msg: '激活成功'
        }), { headers });
      } catch (e) {
        return new Response(JSON.stringify({ success: false, msg: '请求格式错误: ' + e.message }), { status: 400, headers });
      }
    }

    // ────────────────────────────────────────
    // 6. 查询所有激活记录（卖家后台列表）
    //    GET /admin/orders  Header: X-Auth-Key
    // ────────────────────────────────────────
    if (url.pathname === '/admin/orders' && request.method === 'GET') {
      const authKey = request.headers.get('X-Auth-Key');
      if (authKey !== env.ADMIN_KEY) {
        return new Response(JSON.stringify({ success: false, msg: '无权限' }), { status: 403, headers });
      }

      try {
        const kvOrders = await getAllOrders(env);
        let d1Orders = [];
        if (env.DB) {
          try {
            const res = await env.DB.prepare(
              'SELECT out_trade_no, product_id, amount, email, remark, status, license_key, trade_no, created_at, paid_at FROM orders ORDER BY created_at DESC LIMIT 200'
            ).all();
            d1Orders = (res.results || []).map((o) => ({
              machineCode: o.out_trade_no,
              product_id: o.product_id,
              amount: o.amount,
              email: o.email || null,
              remark: o.remark || null,
              note: o.remark || o.email || null,
              activationCode: o.license_key || null,
              trade_no: o.trade_no || null,
              status: o.status === 'PAID' ? 'done' : 'pending',
              channel: 'alipay',
              submitTime: o.created_at,
              activateTime: o.paid_at || null,
            }));
          } catch {}
        }
        return new Response(JSON.stringify([...d1Orders, ...kvOrders]), { headers });
      } catch (e) {
        return new Response(JSON.stringify([]), { headers });
      }
    }

    // ────────────────────────────────────────
    // 7. 重新计算已存激活码（恢复用）
    //    GET /admin/recalc?code=XXX  Header: X-Auth-Key
    // ────────────────────────────────────────
    if (url.pathname === '/admin/recalc' && request.method === 'GET') {
      const authKey = request.headers.get('X-Auth-Key');
      if (authKey !== env.ADMIN_KEY) {
        return new Response(JSON.stringify({ success: false, msg: '无权限' }), { status: 403, headers });
      }
      let mc = url.searchParams.get('code');
      if (!mc) return new Response(JSON.stringify({ success: false, msg: '缺少code' }), { headers });
      mc = mc.trim().toUpperCase();
      const productType = String(url.searchParams.get('product_id') || 'filebeam').trim().toLowerCase();
      let code;
      if (productType === 'wenjiang') {
        if (!env.WENJIANG_SALT) {
          return new Response(JSON.stringify({ success: false, msg: '服务端算号密钥未配置（WENJIANG_SALT）' }), { status: 500, headers });
        }
        const normalized = normalizeMachineCode(mc);
        if (!isValidMachineCode(normalized)) {
          return new Response(JSON.stringify({ success: false, msg: '文匠机器码格式不正确' }), { status: 400, headers });
        }
        mc = normalized;
        code = wenjiangKeygen(normalized, env.WENJIANG_SALT);
      } else {
        code = await generateActivationCode(mc, env.HMAC_SECRET || env.ADMIN_KEY);
      }
      return new Response(JSON.stringify({ success: true, product_id: productType, machineCode: mc, activationCode: code }), { headers });
    }

    // ────────────────────────────────────────
    // 8. Decap CMS OAuth 认证入口
    //    GET /auth?provider=github
    // ────────────────────────────────────────
    if (url.pathname === '/auth') {
      const provider = url.searchParams.get('provider') || 'github';
      const client_id = env.GITHUB_CLIENT_ID;
      if (!client_id) {
        return new Response('Missing GITHUB_CLIENT_ID environment variable', { status: 500 });
      }

      const scope = url.searchParams.get('scope') || 'repo,user';
      // 使用 Decap CMS 传过来的 state 校验码以防止 CSRF
      const state = url.searchParams.get('state') || Math.random().toString(36).substring(2, 15);
      console.log("[OAuth Auth] CMS State:", url.searchParams.get('state'), "Final State:", state);
      
      const authUrl = `https://github.com/login/oauth/authorize?client_id=${client_id}&scope=${encodeURIComponent(scope)}&state=${state}`;
      return Response.redirect(authUrl, 302);
    }

    // ────────────────────────────────────────
    // 9. Decap CMS OAuth 回调
    //    GET /callback
    // ────────────────────────────────────────
    if (url.pathname === '/callback') {
      const code = url.searchParams.get('code');
      const state = url.searchParams.get('state'); // 提取 GitHub 返回 of state 校验码
      console.log("[OAuth Callback] GitHub State:", state);
      const client_id = env.GITHUB_CLIENT_ID;
      const client_secret = env.GITHUB_CLIENT_SECRET;

      if (!code) {
        return new Response(renderHTML('error', { message: '缺少 code 参数' }), {
          headers: { 'Content-Type': 'text/html; charset=utf-8' }
        });
      }
      if (!client_id || !client_secret) {
        return new Response(renderHTML('error', { message: 'Worker 缺少 GITHUB_CLIENT_ID 或 GITHUB_CLIENT_SECRET 环境变量配置' }), {
          headers: { 'Content-Type': 'text/html; charset=utf-8' }
        });
      }

      try {
        const tokenResponse = await fetch('https://github.com/login/oauth/access_token', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'User-Agent': 'wenjiang-oauth-worker'
          },
          body: JSON.stringify({ client_id, client_secret, code })
        });

        const tokenData = await tokenResponse.json();
        
        if (tokenData.error) {
          return new Response(renderHTML('error', { message: tokenData.error_description || tokenData.error }), {
            headers: { 'Content-Type': 'text/html; charset=utf-8' }
          });
        }

        const payload = {
          token: tokenData.access_token,
          provider: 'github',
          state: state
        };
        console.log("[OAuth Callback] Payload to CMS:", JSON.stringify(payload));

        return new Response(renderHTML('success', payload), {
          headers: { 'Content-Type': 'text/html; charset=utf-8' }
        });
      } catch (e) {
        return new Response(renderHTML('error', { message: e.message }), {
          headers: { 'Content-Type': 'text/html; charset=utf-8' }
        });
      }
    }

    // 默认响应
    return new Response(JSON.stringify({ status: 'ok', service: '文匠激活服务' }), { headers });
  }
};

// ════════════════════════════════════════
// 工具函数
// ════════════════════════════════════════

/**
 * 支付宝配置解析：兼容历史上可能使用过的两套变量命名。
 * 优先 ALI_*，其次 ALIPAY_*；只返回配置值与缺失项名称，绝不回显密钥内容。
 */
function resolveAlipayConfig(env) {
  const appId = env.ALI_APP_ID || env.ALIPAY_APP_ID || env.ALIPAY_APPID || '';
  const privateKey = env.ALI_PRIVATE_KEY || env.ALIPAY_PRIVATE_KEY || env.ALIPAY_APP_PRIVATE_KEY || '';
  const publicKey = env.ALI_PUBLIC_KEY || env.ALIPAY_PUBLIC_KEY || env.ALIPAY_ALIPAY_PUBLIC_KEY || '';

  const missing = [];
  if (!appId) missing.push('ALI_APP_ID');
  if (!privateKey) missing.push('ALI_PRIVATE_KEY');
  if (!publicKey) missing.push('ALI_PUBLIC_KEY');

  return { appId, privateKey, publicKey, missing };
}

/**
 * 微信支付配置解析：全部从 env 读取，不落库、不回显密钥内容。
 * 下单必需 appId / mchId / serialNo / privateKey；
 * 回调另需 apiV3Key 与 platformPublicKey。
 */
function resolveWechatConfig(env) {
  const appId = env.WECHAT_APP_ID || '';
  const mchId = env.WECHAT_MCH_ID || '';
  const serialNo = env.WECHAT_MCH_SERIAL_NO || '';
  const privateKey = env.WECHAT_PRIVATE_KEY || '';
  const apiV3Key = env.WECHAT_API_V3_KEY || '';
  const platformPublicKey = env.WECHAT_PLATFORM_PUBLIC_KEY || '';

  const missing = [];
  if (!appId) missing.push('WECHAT_APP_ID');
  if (!mchId) missing.push('WECHAT_MCH_ID');
  if (!serialNo) missing.push('WECHAT_MCH_SERIAL_NO');
  if (!privateKey) missing.push('WECHAT_PRIVATE_KEY');

  const notifyMissing = missing.slice();
  if (!apiV3Key) notifyMissing.push('WECHAT_API_V3_KEY');
  if (!platformPublicKey) notifyMissing.push('WECHAT_PLATFORM_PUBLIC_KEY');

  return { appId, mchId, serialNo, privateKey, apiV3Key, platformPublicKey, missing, notifyMissing };
}

const PAY_PRODUCTS = {
  filebeam_pro: { amount: '19.90', subject: 'FileBeam Pro 终身版' },
  wenjiang: { amount: '19.90', subject: '文匠 Markdown_Office 终身版' },
  bundle_pack: { amount: '29.80', subject: '双子星组合包（FileBeam Pro + 文匠）' },
  test_001: { amount: '0.01', subject: 'FileBeam 支付闭环测试' },
};

/**
 * 获取北京时间 (UTC+8) 格式化时间与紧凑时间戳
 */
function getBeijingTimeParts(date = new Date()) {
  const bj = new Date(date.getTime() + 8 * 60 * 60 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  const yyyy = bj.getUTCFullYear();
  const mm = pad(bj.getUTCMonth() + 1);
  const dd = pad(bj.getUTCDate());
  const hh = pad(bj.getUTCHours());
  const mi = pad(bj.getUTCMinutes());
  const ss = pad(bj.getUTCSeconds());
  return {
    timestamp: `${yyyy}-${mm}-${dd} ${hh}:${mi}:${ss}`,
    compact: `${yyyy}${mm}${dd}${hh}${mi}${ss}`,
  };
}

/**
 * 生成唯一商户订单号，如 FB20261128163012A1B2C3
 */
function generateOutTradeNo() {
  const { compact } = getBeijingTimeParts();
  const randBytes = crypto.getRandomValues(new Uint8Array(3));
  const randHex = Array.from(randBytes)
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
    .toUpperCase();
  return `FB${compact}${randHex}`;
}

/**
 * 兼容带/不带 PEM 头尾及换行符的 Base64 密钥转 ArrayBuffer
 */
function pemToArrayBuffer(pem) {
  const cleaned = String(pem || '')
    .replace(/-----BEGIN [A-Z0-9 ]+-----/g, '')
    .replace(/-----END [A-Z0-9 ]+-----/g, '')
    .replace(/\s+/g, '');
  const binary = atob(cleaned);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

/**
 * 按参数名 ASCII 升序拼接待签名/待验签字符串
 */
function buildAlipaySignContent(params, excludeKeys = ['sign', 'sign_type']) {
  const excluded = new Set(excludeKeys);
  return Object.keys(params)
    .filter((k) => !excluded.has(k) && params[k] !== undefined && params[k] !== null && params[k] !== '')
    .sort()
    .map((k) => `${k}=${params[k]}`)
    .join('&');
}

/**
 * 纯 Web Crypto API 支付宝 RSA2 (PKCS8 + RSASSA-PKCS1-v1_5 + SHA-256) 签名
 */
async function signAlipayRSA2(content, privateKeyPem) {
  const keyBuffer = pemToArrayBuffer(privateKeyPem);
  const cryptoKey = await crypto.subtle.importKey(
    'pkcs8',
    keyBuffer,
    { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const signature = await crypto.subtle.sign(
    'RSASSA-PKCS1-v1_5',
    cryptoKey,
    new TextEncoder().encode(content)
  );
  const bytes = new Uint8Array(signature);
  let binary = '';
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

/**
 * 纯 Web Crypto API 支付宝 RSA2 (SPKI + RSASSA-PKCS1-v1_5 + SHA-256) 验签
 */
async function verifyAlipayRSA2(content, signBase64, publicKeyPem) {
  if (!signBase64 || !publicKeyPem) return false;
  try {
    const keyBuffer = pemToArrayBuffer(publicKeyPem);
    const cryptoKey = await crypto.subtle.importKey(
      'spki',
      keyBuffer,
      { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' },
      false,
      ['verify']
    );
    const sigBinary = atob(String(signBase64).replace(/\s+/g, ''));
    const sigBytes = new Uint8Array(sigBinary.length);
    for (let i = 0; i < sigBinary.length; i++) {
      sigBytes[i] = sigBinary.charCodeAt(i);
    }
    return await crypto.subtle.verify(
      'RSASSA-PKCS1-v1_5',
      cryptoKey,
      sigBytes,
      new TextEncoder().encode(content)
    );
  } catch {
    return false;
  }
}

/**
 * 生成 FileBeam 无状态激活码：FB-<8位随机Hex>-<8位HMAC-SHA256>
 */
async function generateFileBeamCode(secretKey) {
  const payloadBytes = crypto.getRandomValues(new Uint8Array(4));
  const payload = Array.from(payloadBytes)
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
    .toUpperCase();

  const key = await crypto.subtle.importKey(
    'raw',
    new TextEncoder().encode(secretKey),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const signature = await crypto.subtle.sign(
    'HMAC',
    key,
    new TextEncoder().encode(`FB-${payload}`)
  );
  const sig = Array.from(new Uint8Array(signature))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
    .slice(0, 8)
    .toUpperCase();

  return `FB-${payload}-${sig}`;
}

/**
 * HMAC-SHA256 确定性算号
 * 同一机器码 + 同一密钥 → 永远生成同一激活码
 * 格式：XXXXXXXX-XXXXXXXX-XXXXXXXX-XXXXXXXX（32位十六进制，4组8位）
 */
async function generateActivationCode(machineCode, secret) {
  const enc = new TextEncoder();
  const key = await crypto.subtle.importKey(
    'raw',
    enc.encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  );
  const sig = await crypto.subtle.sign('HMAC', key, enc.encode(machineCode.toUpperCase()));
  const hex = [...new Uint8Array(sig)]
    .map(b => b.toString(16).padStart(2, '0'))
    .join('')
    .toUpperCase();
  return `${hex.slice(0, 8)}-${hex.slice(8, 16)}-${hex.slice(16, 24)}-${hex.slice(24, 32)}`;
}

/**
 * 文匠订单绑定槽位记录（一码三机）
 * KV key: wj:order:<order_no>
 */
function createWenjiangRecord(orderNo, productId) {
  const now = new Date().toISOString();
  return {
    order_no: orderNo,
    product_id: productId,
    max: WENJIANG_MAX_DEVICES,
    machines: [],
    created_at: now,
    updated_at: now,
  };
}

/** 幂等初始化订单槽位；已存在则原样返回，不覆盖已绑定的机器码 */
async function initWenjiangOrder(env, orderNo, productId) {
  const key = `wj:order:${orderNo}`;
  const existing = await readJsonKV(env.ACTIVATION_KV, key);
  if (existing) return existing;
  const record = createWenjiangRecord(orderNo, productId);
  await writeJsonKV(env.ACTIVATION_KV, key, record);
  return record;
}

/**
 * 统一履约：支付宝与微信回调共用同一套发货逻辑，保证行为一致。
 * 幂等由调用方通过 order.status 判定。
 */
async function fulfillPaidOrder(env, order, { tradeNo = '', channel = '在线支付', tradeNoLabel = '支付流水', amountYuan = '' } = {}) {
  const outTradeNo = order.out_trade_no;
  const productId = order.product_id;
  const isWenjiang = WENJIANG_PRODUCTS.includes(productId);
  const isBundle = productId === 'bundle_pack';
  const needsFileBeam = productId !== 'wenjiang';

  let licenseKey = null;
  if (needsFileBeam) {
    if (!env.FILEBEAM_SECRET_KEY) {
      throw new Error('缺少 FILEBEAM_SECRET_KEY，无法生成 FileBeam 激活码');
    }
    licenseKey = await generateFileBeamCode(env.FILEBEAM_SECRET_KEY);
  }

  const paidAt = new Date().toISOString();
  await env.DB.prepare(
    'UPDATE orders SET status = ?, license_key = ?, trade_no = ?, paid_at = ? WHERE out_trade_no = ? AND status = ?'
  )
    .bind('PAID', licenseKey, tradeNo, paidAt, outTradeNo, 'PENDING')
    .run();

  let wenjiangMsg = '';
  if (isWenjiang) {
    try {
      await initWenjiangOrder(env, outTradeNo, productId);
      wenjiangMsg = '\n文匠授权: 已开启（0/3 台，等待用户输入机器码）';
    } catch (e) {
      wenjiangMsg = `\n文匠授权初始化失败: ${e.message}`;
    }
  }

  const remarkLine = order.remark ? `\n备注: ${order.remark}` : '';
  const licenseLine = licenseKey ? `\n激活码: ${licenseKey}` : '';
  const bundleLine = isBundle ? '（含文匠授权）' : '';
  await sendFeishu(
    env,
    `💰【${channel}自动成单】\n订单号: ${outTradeNo}\n商品: ${productId}${bundleLine}\n金额: ¥${amountYuan}${licenseLine}${wenjiangMsg}\n${tradeNoLabel}: ${tradeNo}${remarkLine}`
  );

  return { licenseKey };
}

async function readJsonKV(kv, key) {
  if (!kv) return null;
  const raw = await kv.get(key);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

async function writeJsonKV(kv, key, value) {
  await kv.put(key, JSON.stringify(value));
}

/**
 * 遍历 KV 获取所有订单（最多 1000 条，分页安全）
 */
async function getAllOrders(env) {
  const orders = [];
  let cursor = null;

  do {
    const listOpts = { limit: 500 };
    if (cursor) listOpts.cursor = cursor;
    const list = await env.ACTIVATION_KV.list(listOpts);

    // 并行分批读取，避免大量 KV 键串行 await 导致超时
    const batchSize = 20;
    for (let i = 0; i < list.keys.length; i += batchSize) {
      const slice = list.keys.slice(i, i + batchSize);
      const raws = await Promise.all(slice.map((k) => env.ACTIVATION_KV.get(k.name)));
      for (const raw of raws) {
        if (raw) {
          try { orders.push(JSON.parse(raw)); } catch (e) {}
        }
      }
    }

    cursor = list.list_complete ? null : list.cursor;
  } while (cursor);

  return orders;
}

/**
 * 生成支付成功邮件通知文本/HTML 模板（含订单备注，自动 HTML 转义防 XSS）
 */
function buildPaidEmailTemplate({ outTradeNo, productName, amount, licenseKey, remark }) {
  const esc = (s) => String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
  const remarkText = remark ? String(remark).trim() : '';
  const subject = `【AI实践者】支付成功 - 您的激活码（订单 ${outTradeNo}）`;
  const text = [
    '感谢购买！您的订单已支付成功。',
    `订单号：${outTradeNo}`,
    `商品套餐：${productName}`,
    `实付金额：¥${amount}`,
    `专属激活码：${licenseKey}`,
    remarkText ? `订单备注：${remarkText}` : '',
    '',
    '激活指引：打开 FileBeam Pro 客户端，点击右上角「激活」按钮并粘贴上方激活码即可。',
  ].filter(Boolean).join('\n');
  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e5e7eb;border-radius:12px;">
      <h2 style="margin:0 0 12px;color:#0d6b55;">支付成功，您的激活码已生成</h2>
      <p style="margin:6px 0;"><strong>订单号：</strong>${esc(outTradeNo)}</p>
      <p style="margin:6px 0;"><strong>商品套餐：</strong>${esc(productName)}</p>
      <p style="margin:6px 0;"><strong>实付金额：</strong>¥${esc(amount)}</p>
      ${remarkText ? `<p style="margin:6px 0;"><strong>订单备注：</strong>${esc(remarkText)}</p>` : ''}
      <div style="margin:16px 0;padding:14px 16px;background:#f0faf5;border:1.5px dashed #0d6b55;border-radius:10px;font-family:monospace;font-size:18px;font-weight:700;color:#074738;">
        ${esc(licenseKey)}
      </div>
      <p style="margin:12px 0 0;color:#4b5563;font-size:14px;">打开 FileBeam Pro 客户端，点击右上角「激活」按钮并粘贴上方激活码即可完成首次联网验签。</p>
    </div>
  `.trim();
  return { subject, text, html };
}

/**
 * 发送飞书通知（非阻塞，失败不影响主流程）
 */
async function sendFeishu(env, text) {
  if (!env.FEISHU_WEBHOOK) return;
  await fetch(env.FEISHU_WEBHOOK, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ msg_type: 'text', content: { text } })
  }).catch(() => {});
}

/**
 * 提取来源信息：IP、Referer、UA、推断渠道
 */
function getSourceInfo(request, url) {
  const ip = request.headers.get('CF-Connecting-IP')
    || request.headers.get('X-Forwarded-For')
    || '未知';

  const referer = request.headers.get('Referer') || '';
  const ua = request.headers.get('User-Agent') || '';

  // 简化 UA：提取操作系统+浏览器关键词
  let uaShort = '未知设备';
  if (/iPhone|iPad/.test(ua))       uaShort = '📱 iOS';
  else if (/Android/.test(ua))      uaShort = '📱 Android';
  else if (/Windows/.test(ua))      uaShort = '💻 Windows';
  else if (/Mac OS X/.test(ua))     uaShort = '💻 macOS';
  else if (/Linux/.test(ua))        uaShort = '💻 Linux';
  // 浏览器
  if (/MicroMessenger/.test(ua))    uaShort += ' · 微信';
  else if (/Alipay/.test(ua))       uaShort += ' · 支付宝';
  else if (/Xianyu/.test(ua))       uaShort += ' · 闲鱼';
  else if (/Chrome/.test(ua))       uaShort += ' · Chrome';
  else if (/Safari/.test(ua))       uaShort += ' · Safari';

  // 推断渠道
  const source = url.searchParams.get('source') || '';
  let channel = 'unknown';
  if (source === 'xianyu')                          channel = 'xianyu';
  else if (source === 'website')                    channel = 'website';
  else if (/xianyu\.html/.test(referer))           channel = 'xianyu';
  else if (/activate\.html/.test(referer))         channel = 'website';
  else if (/wojingfang\.cn/.test(referer))         channel = 'website';
  else if (/Xianyu/.test(ua) || /淘宝/.test(ua))   channel = 'xianyu-app';
  else if (!referer)                                channel = 'direct/软件';

  return { ip, referer, ua, uaShort, channel };
}

/**
 * 渲染 Decap CMS OAuth 结果 HTML 页面
 */
function renderHTML(status, payload) {
  return `
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
      <meta charset="utf-8">
      <title>文匠 · CMS 授权中</title>
      <style>
        body {
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          display: flex;
          align-items: center;
          justify-content: center;
          height: 100vh;
          margin: 0;
          background: #080810;
          color: #e8e8f0;
        }
        .container {
          text-align: center;
          padding: 32px 24px;
          border-radius: 16px;
          background: #111120;
          border: 1px solid #1e1e35;
          box-shadow: 0 12px 40px rgba(0,0,0,0.5);
          max-width: 360px;
          width: 100%;
        }
        .status {
          font-size: 1.3rem;
          font-weight: 800;
          margin-bottom: 12px;
          background: ${status === 'success' ? 'linear-gradient(135deg, #4ade80, #22c55e)' : 'linear-gradient(135deg, #f87171, #ef4444)'};
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
        }
        .desc {
          font-size: 0.9rem;
          color: #9898b0;
          line-height: 1.6;
        }
      </style>
    </head>
    <body>
      <div class="container">
        <div class="status">${status === 'success' ? '🎉 授权成功' : '❌ 授权失败'}</div>
        <div class="desc">${status === 'success' ? '已成功取得 GitHub 访问令牌，正在返回后台...' : (payload.message || '未知错误')}</div>
      </div>
      <script>
        (function() {
          function receiveMessage(e) {
            window.opener.postMessage(
              'authorization:github:${status}:${JSON.stringify(payload)}',
              e.origin
            );
          }
          window.addEventListener("message", receiveMessage, false);
          // 发起与 CMS 窗口的握手
          window.opener.postMessage("authorizing:github", "*");
        })()
      </script>
    </body>
    </html>
  `;
}
