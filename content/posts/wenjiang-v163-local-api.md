---
title: "文匠 v1.63 新增本地 API：WorkBuddy 直连实测 0.42 秒"
slug: wenjiang-v163-local-api
date: 2026-12-29
updated: 2026-12-29
category: "版本更新"
tags:
- "文匠 Markdown_Office"
- "v1.63"
- "本地 API"
- "WorkBuddy"
- "Markdown 转 Word"
summary: "文匠 v1.63 新增只监听 127.0.0.1:18620 的本地 API，支持 WorkBuddy 等本地工具直接调用；同一份 860 B 样本三种方式实测通过，稳定态 0.41~0.43 秒，深色产物均为 12,937 B，数据不出本机。"
related_tool: wenjiang
audience: "使用 WorkBuddy 等本地 AI 工具、需要把 Markdown 或 AI 回答转成排版规整 Word 的独立开发者与内容创作者"
keywords:
- "文匠 Markdown_Office"
- "文匠 v1.63"
- "本地 API"
- "POST /api/convert"
- "127.0.0.1:18620"
- "WorkBuddy 调用"
- "WorkBuddy Markdown 转 Word"
- "Markdown 转 Word"
- "AI 对话导出 Word"
- "深色护眼 Word 模板"
- "离线本地文档转换"
---

> 一句话先说结论：文匠 Markdown_Office v1.63 新增只监听 `127.0.0.1:18620` 的本地 API，数据不出本机；同一份 860 B 样本，三种调用方式全部通过，稳定态耗时 0.41 ~ 0.43 秒，深色模式产物均为 12,937 B。

从今年五月写下第一行转换代码算起，到今天（12 月 29 日），正好走到第 243 天。

这 243 天里，文匠经历过不少次推翻与重来：为了解决深色模式下表格边框发虚，我们一行行啃 Word 的底层 XML；为了保证代码从 Word 复制回 IDE 依然能无错运行，我们把引号、冒号、缩进和空行边界逐个拆开验证；为了守住「不上传云端、所有文档只留在用户自己电脑里」的底线，我们宁可放弃省事的云端中转，坚持走纯本地桌面架构。

今天，文匠 Markdown_Office v1.63 正式跑通本地 API 接口，支持 WorkBuddy 等本地 AI 工具直接调用。

这不是一次追风口的功能堆砌，而是我们在日常使用中撞上墙之后，老老实实砸开的一扇门。

## 一、为什么要在 v1.63 加入本地 API？

此前，在 WorkBuddy 中直接拉起 `wenjiang.exe` 时，往往会撞上系统的安全策略拦截。

摆在面前的路有两条：要么让用户关掉安全策略、手动拖拽文件；要么在本地桌面程序里，安静地开一个只监听 `127.0.0.1` 的轻量级 HTTP 服务。

我们选了第二条。

v1.63 启动后，会在本机 `127.0.0.1:18620` 提供本地接口。数据依然不出本机、不经外网，外部工具只需发一条本地请求，就能直接唤起文匠的完整排版内核。先看一眼健康检查接口的真实返回：

```json
{
  "status": "ok",
  "version": "1.63",
  "api_enabled": true,
  "activated": true
}
```

只要返回 200 OK 且状态就绪，AI 生成的 Markdown 就能顺畅地流转成排版规整的 Word 文档。

## 二、三种调用方式全实测：只写实测值，不喊空口号

过去做宣传时，很容易随手写一句「1 秒极速转换」。这一次，我们决定只把真实测出来的数字写在纸面上。

使用同一份 860 B 的测试样本，在 Windows 本地环境对三种调用方式做了完整实测：

| 调用方式 | 传入参数 | 返回结果 | 实测耗时 |
| --- | --- | --- | --- |
| ① PowerShell | `md_path` + `tpl`（省略 `output_path`） | `success: true`，默认在同目录生成同名 `.docx` | 1.675 s（首次含冷启动） |
| ② `curl.exe` 表单 | `md_path` + `output_path` + `tpl` | `success: true`，深色 / 浅色双模板均通过 | 0.429 s / 0.410 s |
| ③ JSON 直传 | `md_content` + `output_path` | `success: true` | 0.424 s |

- **稳定态耗时：0.41 ~ 0.43 秒**
- **首次冷启动耗时：1.675 秒**（首次请求包含程序与模板初始化，不代表稳定态性能）

三个可直接使用的最小示例：

```powershell
# ① PowerShell：md_path 模式，output_path 可省略
Invoke-RestMethod -Uri "http://127.0.0.1:18620/api/convert" -Method Post -Body @{
    md_path = "F:\文档\测试.md"
    tpl     = "office_AI_chat_style.docx"
}
```

```bat
curl.exe -s -X POST "http://127.0.0.1:18620/api/convert" ^
  --data-urlencode "md_path=F:\文档\测试.md" ^
  --data-urlencode "output_path=F:\文档\成品.docx" ^
  --data-urlencode "tpl=office_AI_chat_style.docx"
```

```powershell
# ③ JSON 直传：无需落盘临时 .md，但必须提供 output_path
$body = @{
    md_content  = "# 标题`n`n- 列表项"
    tpl         = "office_AI_chat_style.docx"
    output_path = "F:\文档\成品.docx"
} | ConvertTo-Json -Compress
Invoke-RestMethod -Uri "http://127.0.0.1:18620/api/convert" -Method Post `
  -ContentType "application/json; charset=utf-8" `
  -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
```

关键的边界与错误码也一并验证过：

- `400`：找不到源文件——按预期返回提示。
- `400`：`md_content` 直传未指定 `output_path`——按预期拦截并提示。
- `403`：`LICENSE_REQUIRED` / `API_DISABLED` 拦截逻辑已就位（因本机已激活且 API 已开启，本次实测未触发，按接口说明如实标注）。

## 三、工匠的偏执：产物要经得起逐项核对

对于一个排版工具来说，接口通了只是及格线，产物一致才是底线。

我们把三种调用方式生成的深色模式 `.docx` 拆包核对：

- **文件大小**：三种方式均为 **12,937 B**，完全一致。
- **结构与样式**：标题层级、列表缩进、三线表、代码块与引用块均按模板直出；背景色 `#1E1F20`、表头底色 `#282A2C`、列表强调色 `#8AB4F8`、`Consolas` / `Source Code` 代码样式核对一致，中文字符显示正常，无方块乱码。
- **口径说明**：三份 `.docx` 的 ZIP 包内含生成时间戳，因此文件 SHA-256 哈希并不相同；此处核对的是**文件大小与可见排版参数一致**，不宣称「逐字节相同」。

同步制作的 4 张 1080×1440 效果卡片（封面对比、深色排版全貌、三线表 / 代码块 / 引用块细节特写、调用方式与耗时数据），均基于 API 真实产出的 `API测试样本.docx` 与上述实测数据渲染制作，**并非 Word 窗口的实机截图**，供大家直观核对细节。

## 四、写在 243 天之际

独立做工具是一件很慢的事。

从 5 月份第一版发出来时的小心翼翼，到 GitHub 上收获的每一颗星、官网里的每一次访问，再到为了解决一个转义符、一条样式表熬过的深夜，支撑我们走过 243 天的，始终是同一个念头：把一个看似微小的痛点，做到自己每天都愿意放心用。

文匠 1.63 已经把路铺好了。接下来，我们会继续打磨模板细节与跨工具协作体验。

如果你也在寻找一个数据只留在本机、代码不乱、排版省心的 Markdown 转 Word 工具，欢迎免费试用 3 次，满意再激活。

## 常见问题

**文匠 v1.63 的本地 API 是什么？**
它是只监听 `127.0.0.1:18620` 的本地 HTTP 接口，让 WorkBuddy 等本机工具把 Markdown 交给文匠的完整排版内核生成 `.docx`，数据不经外网。

**调用 `/api/convert` 一定要先保存 .md 文件吗？**
不一定。`md_path` 模式传文件路径，`output_path` 可省略；`md_content` 文本直传无需临时 `.md`，但必须提供 `output_path`，否则返回 400。

**为什么首次调用比后续慢？**
首次请求包含程序与模板初始化，本次实测 1.675 秒；稳定态同一份 860 B 样本为 0.41 ~ 0.43 秒。

---


本文对应版本：`wenjiang.exe` v1.63（2026-12-29 编译）｜实测环境：Windows 本机 `127.0.0.1:18620`

首发于 AI实践者（沃境坊）官网 https://wojingfang.cn
