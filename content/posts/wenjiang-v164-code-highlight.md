---
title: "文匠Markdown_Office v1.64 新增代码高亮：18 种字符样式直出 Word"
slug: wenjiang-v164-code-highlight
date: 2027-01-01
updated: 2027-01-01
category: "版本更新"
tags:
- "文匠 Markdown_Office"
- "v1.64"
- "代码高亮"
- "Word 字符样式"
- "Markdown 转 Word"
summary: "文匠Markdown_Office v1.64 把代码块语法高亮写入真实 Word 字符样式，同一份样本实测命中 18 种 token 样式，Python/JSON/Bash 均可解压核对、可编辑，深色护眼与本地 API 保持不变。"
related_tool: wenjiang
audience: "经常把 AI 回答或技术文档转成 Word、需要代码块保留语法高亮且可继续编辑的开发者与技术写作者"
keywords:
- "文匠 v1.64"
- "Markdown 转 Word 代码高亮"
- "Word 代码块语法高亮"
- "18 种字符样式"
- "Pygments Word 样式"
- "AI 对话导出 Word"
- "深色护眼 Word 模板"
- "本地 API 127.0.0.1:18620"
- "离线 Markdown 转 Word"
- "Consolas 代码块"
- "WorkBuddy 转 Word"
---

# 文匠 v1.64 新增代码高亮：18 种字符样式直出 Word

> **发布日期**：2027-01-01  
> **适用对象**：Windows 10 / 11 64 位用户，已安装 v1.62 或 v1.63 的现有用户可按升级方式覆盖主程序  
> **核验样本**：`代码高亮测试.docx`（14,121 B，2027-01-01 生成），包含 Python / JSON / Bash 三段代码块与验收对照表  
> **本地接口实测**：`GET /api/health` 返回 `{"status":"ok","version":"1.64","api_enabled":true,"activated":true}`

---

## 一、这次改了什么

v1.63 解决了「让 WorkBuddy 等本地工具通过 `127.0.0.1:18620` 直接调用文匠」，但代码块仍只保留独立底色与等宽字体，**关键字、字符串、注释是同一种颜色**。

v1.64 把代码块语法高亮补上了：转换时按语言把代码拆成 token，为每一类 token 写入 Word 原生的**字符样式**（Pygments 样式名，如 `KeywordTok`、`StringTok`、`CommentTok`），最终保存在 `.docx` 的 `word/styles.xml` 中；`word/document.xml` 里按 token 引用对应样式。

这不是把代码块截成图片贴进去，也不是富文本粘贴——打开 Word 后，代码仍然可以选中、复制、改字，颜色跟着字符样式走。

![v1.64 代码高亮：页面与代码块真实样式参数](/assets/uploads/2027/01/ae14daaaacf4408d8fb480cf.png)

---

## 二、可核查的样式参数

以下数值均直接取自 `代码高亮测试.docx` 的 OOXML，可在任意解压工具中复核：

| 项目 | 实际值 | 来源 |
| --- | --- | --- |
| 页面背景 | `#1E1F20` | `word/document.xml` `<w:background>`，且 `displayBackgroundShape` 已开启 |
| 代码块段落底色 | `#131314` | `Source Code` 段落样式 `<w:shd>` |
| 代码块四边细框 | `#3C4043` | `Source Code` 段落样式 `<w:pBdr>` |
| 代码块字体 / 字号 | Consolas，9.5 pt | `Source Code` 样式 `<w:rFonts>`、`<w:sz w:val="19"/>` |
| Token 底色 | `#333537` | 字符样式继承自 `VerbatimChar` 的 `<w:shd>` |
| 本次命中 token 样式 | 18 种 | `word/document.xml` 中实际引用的 `<w:rStyle>` 去重统计 |

主要 token 配色：

| 字符样式 | 色值 | 典型 token |
| --- | --- | --- |
| `ImportTok` / `BuiltInTok` | `#008000` | `import`、`from`、`str`、`echo` |
| `KeywordTok` / `ControlFlowTok` | `#007020` | `def`、`return` |
| `StringTok` | `#4070a0` | `"dark"`、`"ok"` |
| `CommentTok` | `#60a0b0`（斜体） | `#!/bin/bash`、文档字符串 |
| `DecValTok` | `#40a070` | `10`、`0.42`、`163` |
| `DataTypeTok` | `#902000` | JSON 键名 |
| `AttributeTok` | `#7d9029` | `-e`、`-sS`、`-X` |
| `VerbatimChar` | `#F28B82` | 行内代码与未单独着色的 token |

---

## 三、三种语言实测

同一样本分别放入 Python、JSON、Bash 三段代码，逐 token 核对着色与缩进。

### 1. Python：关键字、类型、字符串与中文注释

`import` / `from` 为绿色加粗，`def` 为深绿加粗，`str` / `dict` 为绿色，字符串为蓝色，数字为青绿，4 空格缩进与中文注释均保留原样。

![v1.64 Python 代码块 token 高亮](/assets/uploads/2027/01/cdf875818c7348848dbf6d6a.png)

### 2. JSON 与 Bash：键名、数值、参数与命令

JSON 的键名与字符串、数值分开着色；Bash 的 shebang 注释为斜体蓝灰，`echo` / `curl` 与 `-sS`、`-X`、`-H` 参数各有区分。

![v1.64 JSON 与 Bash 代码块 token 高亮](/assets/uploads/2027/01/a9b9ce2605b040a9b1c3e94a.png)

---

## 四、与 v1.63 的关系及升级方式

| 版本 | 核心变化 |
| --- | --- |
| v1.62 | 双模板、深色护眼真实页面背景、粘贴直转、批量处理、开始支持软件内检查更新 |
| v1.63 | 新增只监听 `127.0.0.1:18620` 的本地 HTTP API，WorkBuddy 等本机工具可直接调用 |
| v1.64 | 代码块写入真实 Word 字符样式高亮，代码仍可编辑 |

v1.62 升级到 v1.63 的方式不变：关闭旧版 → 用补丁中的 `wenjiang.exe` 覆盖原目录 → 重启，激活状态、转换历史与双模板全部保留。**v1.64 的公开升级包发布节奏以官网下载页与软件内「检查更新」提示为准**，本稿仅对本地已验证的 v1.64 转换结果负责，不提前给出未上传的下载链接。

---

## 五、已知不足、限制与下一版方向

**限制**：本次仅逐项核对 Python、JSON、Bash 三种语言，其他语言的高亮效果未逐一验证，不适用「全语言零误差」的绝对结论。

**代价与取舍**：v1.64 直接沿用 Pygments 默认字符配色，没有另做深色主题定制调色。在 `#131314` 的深色代码块底色上，个别深色调 token（例如 `FunctionTok` `#06287e`、`KeywordTok` `#007020`）对比度偏低，长时间阅读不如浅色主题醒目。选择先保证「样式真实写入且可编辑」，再把配色对比度留到下一版优化。

本次核验的结论限定为：**代码块语法高亮已作为真实 Word 字符样式写入 `.docx`，可解压核对、可在 Word 中编辑**，不宣称配色已达到最优对比度，也不代表对所有编程语言做了逐一验证。

---

## 常见问题

**代码高亮是截图吗？能复制修改吗？**  
不是截图。高亮通过 Word 字符样式实现，代码仍是普通可编辑文本，可选中、复制、改动后颜色按样式保留。

**深色护眼背景还在吗？**  
在。页面背景 `#1E1F20` 与代码块底色 `#131314` 均保留，v1.63 的本地 API 与双模板也不受影响。

**需要联网或装 Java / Python / Pandoc 吗？**  
不需要。转换全程在本机完成，自带运行库，绿色免安装；仅在你手动点「检查更新」时联网。

---

本文对应版本：`wenjiang.exe` v1.64（2027-01-01 本地实测）｜首发于 AI实践者（沃境坊）官网 https://wojingfang.cn ｜免费试用 3 次，正版买断 19.9 元。
