---
title: "实测：两款 WorkBuddy Markdown 转 Word 技能，一份打不开、一份正常"
slug: mdwordvswenjaingmarkdown
date: 2026-12-26
updated: 2026-12-26
category: "工具测评"
tags:
- "Markdown"
- "Word"
- "buddy"
- "skill"
- "测评"
- "skil测评"
summary: "技能市场里同时摆着两款 Markdown 转 Word 技能「Markdown 转 Word · 零依赖离线版」（ID skill2122207133978927104，v1.0.1）：交付结果word打不开。「文匠 Markdown 转 Word（1秒深色免Java）」v1.0.2：免装 Java/JDK，- 文匠产物 测评样本_文匠深色版.docx（14,436 B）→ 正常打开"
related_tool: wenjiang
audience: "办公职场，网站维护，程序开发"
keywords:
- "Markdown 转 Word"
- "buddy"
- "skill"
- "测评"
- "skil测评"
---

对比整理：2026-12-26｜同一份样本、同一台机器、真人用 Microsoft Word 打开验证｜口径与数据来源见文末

## 先说结论：这次没有比成排版

技能市场里同时摆着两款 Markdown 转 Word 技能，路线几乎完全相反：

- **「Markdown 转 Word · 零依赖离线版」**（ID `skill_2122207133978927104`，v1.0.1）：官方描述是「将 Markdown 文件转换为格式完整的 Word (.docx) 文档，保留标题、有序/无序列表、表格、代码块、引用、加粗/斜体/删除线/行内代码、链接、分隔线和图片。转换器为纯 Python 实现，无需 pandoc 或 python-docx，零依赖、可离线运行。」技能市场页面显示 4,249 使用量 / 5,170 下载量（数字由用户提供，2026-12-26）。安装后的 `SKILL.md` 说得更直白：脚本**直接构建 OOXML 包**，Python 3 标准库即可运行。

- **「文匠 Markdown 转 Word（1秒深色免Java）」v1.0.2**：免装 Java/JDK，典型 AI 回答体量约 1 秒出稿，真·深色页面背景 `#1E1F20`，自带 `office_basic.docx` / `office_AI_chat_style.docx` 两套模板，pandoc 缺失时自动降级不崩。

用同一份 `测评输入样本_三级标题代码块表格引用.md`（三级标题、带缩进 Python 代码块、多列对比表格、引用块）各跑一次，退出码都是 0。然后真人拿 Microsoft Word 打开两份产物：

- 竞品产物 `测评样本_零依赖离线版.docx`（**5,036 B，确实更小**）→ Word 弹窗：**「很抱歉，无法打开 测评样本_零依赖离线版.docx，因为内容有问题。」** 详细信息 `Microsoft Office cannot open this file because some parts are missing or invalid.`


- 文匠产物 `测评样本_文匠深色版.docx`（14,436 B）→ 正常打开，深色页面背景、三级标题、四列表格都渲染出来了。


**所以首先要纠正的不是"谁排版更好"，而是"能不能打开"。** 竞品这一版生成的 `.docx` 当前无法交付；文匠这一份可以。这是可用性事实，不是排版能力对决。

---

## 为什么会打不开：一个命名空间写错了

先排除常见误判。产物是**完整的 ZIP 包**，`zipfile.testzip()` 通过，`[Content_Types].xml`、`_rels/.rels`、`word/document.xml`、`word/styles.xml`、`word/numbering.xml`、`word/_rels/document.xml.rels` 六个必需部件一个不缺，`Content_Types` 里的 Override 也都写对了。问题出在**关系类型（Relationship Type）的命名空间**：

| 位置 | 实际写入 | OOXML 规范应为 |
| --- | --- | --- |
| `_rels/.rels` 的 officeDocument 关系 | `http://schemas.openxmlformats.org/package/2006/relationships/officeDocument` | `http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument` |
| `word/_rels/document.xml.rels` 的 styles / numbering 关系 | `http://schemas.openxmlformats.org/package/2006/relationships/styles` 等 | `http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles` 等 |

`package/2006/relationships` 是 `<Relationships xmlns="...">` 这个**容器**的命名空间，不是关系**类型**的命名空间。脚本里其实两者都定义了：

- 第 42 行 `R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"`（**正确值，定义了但没用在关系 Type 上**）

- 第 43 行 `REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"`（容器命名空间）

打包时（602–607 行）用 `REL_NS` 去拼 `Type="%s/officeDocument"`，`build_document_rels`（557–560 行）同样用 `REL_NS` 拼 styles / numbering，超链接与图片关系（74、106 行）也沿用 `REL_NS`。结果 Word 按规范找不到 `officeDocument` 关系，认为主文档部件缺失或无效，直接拒绝打开。

### 三步交叉验证（都可复现）

1. **python-docx 1.2.0 打开原产物** → `KeyError: "no relationship of type 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument' in collection"`，与 Word 报错指向同一处。

1. **只修 `_rels/.rels` 里那一个字符串**生成诊断副本 `诊断副本_仅修正rels类型.docx`（5,041 B，未改任何内容 XML、未改技能源码）→ python-docx 能打开，读出 21 个段落、1 张 4 行表格。**证明打不开的原因就是这一个命名空间，与"零依赖技术路线"无关。**

1. 诊断副本里 `styles` 部件仍不可访问（`ValueError: part is not accessible from this element`），所有段落 style 回退 `Normal` —— styles / numbering 的关系 Type 同样写错，`word/styles.xml` 虽然在包里，**却没被正确挂到文档上**。包里那些 `Code`、`Heading`、`Quote` 样式定义，对 Word 来说等于不存在。

### 这件事必须说清楚的两条边界

- 这是 **v1.0.1 的实现缺陷（可修复的字符串误用）**，不是「纯 Python 拼 OOXML 所以做不出排版」的证据。脚本里连正确的 `R_NS` 都定义好了，属于用错常量。竞品修复后应当**重测**，本文结论只对这两个具体版本成立。

- 上一版稿件基于「解包看到 XML 里有样式」得出过「两平一胜、竞品样式全做齐」的判断，**现已撤回**。静态 XML 里存在样式定义 ≠ 成品能被 Word 打开 ≠ 样式真的生效。三指标的竞品侧这次全部记为「未能验证」。

## 4249 次使用与 0 失败信号：一个打不开的 .docx 是怎么留在技能市场里的？

先限定标题里「0 失败信号」的意思：**指程序链路上没有报错，不是没有人遇到问题**。技能市场页面显示 4,249 使用量 / 5,170 下载量（数字由用户提供，2026-12-26，统计口径未经独立核实）。既然 v1.0.1 每次转换都写出同样的关系类型错误，这些数字和「打不开」怎么能同时成立？拆成三层事实看：

**第一层：退出码 0，没有任何失败信号。**
`convert()` 写完 ZIP 就正常返回，`main()` 打印 `Created: <path>` 并以退出码 0 结束。Word 后来是否拒绝打开，脚本无从知晓。本次实测也是 0.472 s、退出码 0、转换阶段零报错——**所有自动化信号都在说「成功」**。

**第二层：调用链路上没有验证环节。**
`SKILL.md` 的 Workflow Step 2 就是 `python3 <skill_dir>/scripts/md_to_docx.py <input.md> [-o <output.docx>]`，Step 3 只要求「告诉用户输出路径、必要时交付」，**没有任何一步打开或校验产物**。agent 按文档执行、报告成功、平台「使用量」照常 +1。而「下载量」通常只是获取 / 安装次数，「使用量」通常是技能被触发 / 调用的次数——**两者都不是「成功产出可被 Word 打开的 docx」的次数**。计数不等于验证，这跟增长闭环里 L0「看见」与 L3「付钱」的区别是同一件事。

**第三层：反馈出现过，但被误诊到用户环境。**
`SKILL.md` 的 Troubleshooting 里已经收录了这一条：

> **Output won't open in Word** — the script always emits a standards-compliant OOXML package; if a target app is strict, confirm the file extension is exactly `.docx` and that the file was not truncated by an interrupted run.

作者断言「总是输出符合标准的 OOXML 包」，把「打不开」归因为目标应用太严格、扩展名不对、或运行被中断导致文件截断。实测结论恰恰相反：包里的关系类型命名空间不符合标准。于是反馈被归到用户环境一侧，缺陷留在了代码里。

**排除两种常见解释**：用一份只有一行标题加一句话的极简样本重跑，`_rels/.rels` 同样写错、python-docx 同样报错；`convert()` 里那行是固定字符串，与输入无关。所以既不是「样本太复杂触发了异常路径」，也不是「我们 CLI 调用方式不对、市场里走另一条路」——`SKILL.md` 写的就是这条命令。

**仍未核实的几项（不下结论）**：v1.0.1 是否为近期更新、累计数字中是否含早期可用版本，本机无历史版本可查；WPS / LibreOffice 对错误关系类型是否更宽容，本机无环境可测；计数是否含重复下载、重装、仅触发未交付，属平台口径，无法独立核实。另外 4,249 / 5,170 这两个数字只由用户提供。

所以这一节不做全量断言：**没有证据知道那 4249 次里有多少人打开过、用什么打开、有没有反馈**。能确认的只是：链路里缺少一次「打开看一眼」的验证，而一个退出码为 0 的坏产物可以毫无阻力地穿过它。这不是对竞品或用户的判断，是对**验证环节缺失**的记录。

---

## 实测记录表

|  | 零依赖离线版 v1.0.1 | 文匠 v1.0.2 |
| --- | --- | --- |
| 命令 | `python scripts/md_to_docx.py 样本.md -o 输出.docx` | `python scripts/convert.py --input 样本.md --output 输出.docx --theme dark` |
| 耗时 / 退出码 | 0.472 s / 0 | 2.510 s / 0 |
| 产物体积 | **5,036 B** | 14,436 B |
| 包内条目 | 7（word/ 下 4） | word/ 下 10 |
| ZIP 完整性 | 通过 | 通过 |
| 必需部件 | 齐全 | 齐全 |
| **Microsoft Word 打开** | **失败**（some parts are missing or invalid） | **成功**，深色页面正常渲染 |
| python-docx 打开 | 失败（officeDocument 关系缺失） | 成功（20 段、1 表） |
| 根因 | `_rels/.rels` 关系 Type 命名空间写错（详见上节） | — |

耗时与体积：两者链路不同（纯 Python 拼 XML vs pandoc + `python-docx` + 模板套版），耗时差是结构性的，不等于"引擎谁快"；**体积差也确实来自模板与样式表**。但"5 KB 更小"在当前版本里换不来"能交稿"，这一栏不能只报喜。

### 三指标判定（竞品侧未能验证）

| 指标 | 零依赖离线版 | 文匠 | 判定 |
| --- | --- | --- | --- |
| 代码块：缩进 / 等宽 / 灰底框线 / 高亮 | **未能验证**（成品打不开；XML 中可见 `Code` 样式、Consolas、`F2F2F2` 底纹、13 个 4 空格缩进片段，但样式关系未挂载） | `SourceCode` 样式：Consolas 等宽、`#131314` 底纹、段落边框、13 个 4 空格缩进片段保住；**无语法高亮** | 不成立 |
| 表格与层级 | **未能验证**（XML 中可见 `tblBorders` + `tblHeader`、`Heading1/2/3` 各 1/3/3、`Quote` 独立样式） | `Table` 样式 + `tblHeader`，`Heading3` 等分层 | 不成立 |
| 深色主题 | **未能验证**（XML 中无 `w:background`，但成品不可打开，无法目视确认） | `<w:background w:color="1E1F20"/>`，真人 Word 截图确认深色页面 | 不成立 |

两家 XML 里都是 **0 个着色 run、0 个 `w:highlight`**，即都没有语法高亮——这一项同样只到 XML 层面，竞品侧不构成成品对照。

### 发布前回填表

| 记录项 | 结果 |
| --- | --- |
| 技能 ID / 版本 / 安装日期 | `skill_2122207133978927104` / v1.0.1 / 2026-12-26 |
| 输入样本 | `测评输入样本_三级标题代码块表格引用.md`（未改动） |
| 命令与耗时 / 退出码 / 报错 | `python scripts/md_to_docx.py 样本.md -o 输出.docx`；0.472 s；退出码 0；转换阶段无报错 |
| 产物路径 | `docs/shots/测评样本_零依赖离线版.docx`（5,036 B） |
| Word 打开结果 | **失败**：「因为内容有问题」/ `some parts are missing or invalid`（用户真机截图） |
| 根因 | `_rels/.rels` officeDocument 关系 Type 用 `package/2006/relationships`，应为 `officeDocument/2006/relationships`；styles / numbering / hyperlink / image 同类 |
| 诊断副本 | `docs/shots/诊断副本_仅修正rels类型.docx`（5,041 B），仅改 1 个字符串即可被 python-docx 打开 |
| 三指标判定 | 竞品侧三项全部「未能验证」；文匠侧可核查 |
| 图片 / 删除线 / 链接 / 行距 | 未测（样本未含或需 Word 目视；竞品侧成品不可用） |

---

## 维度一：依赖与离线——声明上对方赢，成品上没兑现

|  | 零依赖离线版 | 文匠（v1.0.2） |
| --- | --- | --- |
| 运行依赖 | 纯 Python 标准库，无需 pandoc / python-docx | `python-docx`、`lxml`、`pypandoc_binary`，由运行环境按 `requirements.txt` 准备 |
| 离线 | 官方声明可离线运行，本次实测转换阶段无网络行为 | 转换脚本只读指定输入、写出 `.docx`，不额外上传；`SKILL.md` 明确写了**不等同于「100% 离线零上云」** |
| 环境门槛 | 无 | 免装 Java/JDK；**脚本不会自行安装依赖**，缺失时给明确提示并以退出码 2 结束 |
| 引擎兜底 | 不涉及 | pandoc 不可用时降级为纯 `python-docx` 解析（降级 49.9 ms / 正常完整排版 571.7 ms） |

一个容易写错的点：不是"首次自动补齐 python-docx + pypandoc_binary"，源码口径是"由运行环境按 requirements.txt 准备，脚本不自行安装"。文匠的"免 Java"只是免掉了 Java 系竞品那个几十 MB 的运行时，**不等于零依赖**。

但也要如实写：零依赖、离线、5 KB 这些优势在**当前 v1.0.1 产物打不开**的前提下，还无法在"交稿"这件事上兑现。技术路线的取舍值得尊重，缺陷应该由修复来解决，不该被写成路线原罪，也不该替它遮掩。

## 维度二到四：这次不打分

代码块、表格与层级、深色主题这三节，上一版稿件写成了「两平一胜」，依据是解包 XML 里的样式定义。现在知道那些定义没被正确挂到文档上、Word 也打不开，**三节判定整体作废**，不再逐项比较。能确认的只有文匠这一侧：深色页面背景 `#1E1F20`、`SourceCode` 与 `Table` 样式、三级标题分层，都在真人 Word 截图里看得见。

等竞品修复关系类型后，用同一份样本重跑、再拍并排图，才谈得上"比颜值 / 比实战排版"。**届时的结论按结果走**：修好之后若缩进、等宽、灰底框线、表格边框真的渲染出来，代码块与表格两项就该如实写平甚至写输；若竞品也补了页面背景，就不能再写"独家深色"。文章的价值在于把取舍讲清楚，不是必须赢。

---

## 截图证据与发布前检查

用户已提供两张真机图（2026-12-26）：
![Markdown 转 Word · 零依赖离线版skill打不开](/assets/uploads/2026/12/b44e49f9a9964d308e077cbe.jpg)

- `竞品打不开.JPG` —— Word 错误对话框，可读到 `Microsoft Office cannot open this file because some parts are missing or invalid.`

- 文匠的.JPG` —— 文匠深色版正常渲染：深色页面、白字标题「把本地 Markdown 批量转成 Word：一份可直接照做的清单」、1.1 三级标题、四列表格（方案 / 依赖 / 复杂排版 / 适合场景）。
![文匠 Markdown 转 Word（1秒深色免Java）skill正常转换为word](/assets/uploads/2026/12/2f868e8a263b4952ab130696.jpg)
**并排图为什么拍不出来**：竞品没有可渲染的文档窗口，只有一个错误对话框，所以"同一缩放、同一起始页并排"在修复前客观上做不到。两张图已构成可用性对照，别拿示意图冒充并排成品图。

### 发布前检查清单

1. 回填表填满，「未测 / 未能验证」项明确标注 ✅

1. 真机 Word 结果证据齐备（错误对话框原图 + 自家成品截图）✅

1. 官方声明、静态 XML、成品渲染三者分开标注，推断未升级成事实 ✅

1. 「如实写出的边界」整段保留 ✅

1. 结论与实际结果一致，缺陷与路线分开写，没有拉踩句 ✅

1. 标题带「实测」：条件为满足第 2 项 → **已满足，本文标题带「实测」**

1. 并排成品图 ⬜ **竞品修复前不可能完成**；修复后重测时再补

标题不使用原先那个"谁更能直接交稿"的擂台式版本：这次的答案是"一份打不开"，不是靠排版赢下来的。若竞品修复后重测并补齐并排图，可换成《实测 WorkBuddy 两款热门 Markdown 转 Word 技能：5170 下载的"零依赖版" vs 文匠"深色模板版"，谁更能直接交稿？》。

## 文匠侧历史实测数据（2026-12-22）

| 测试项 | 数值 |
| --- | --- |
| 首次冷启动端到端 | 1.031 s |
| 1 KB · 深色 | 0.977 s |
| 1 KB · 白底 | 1.010 s |
| 100 KB | 约 2.3~2.5 s |
| 1 MB · 深色 / 白底 | 14.25 s / 16.30 s |
| pandoc 正常路径 / 降级路径 | 571.7 ms / 49.9 ms |
| 重复次数 | 每档 5 次，退出码均为 0 |

耗时随数据量近似线性增长，波动小；脱敏报告不含技能 ID 与真实姓名。注意这份是 12-22 的历史数据，与本文 2.510 s 的单次样本实测条件不同，别混着引用。

## 如实写出的边界（这段别删）

- **不做**复杂 LaTeX 可编辑公式，学术场景请用学术专用工具。竞品 `SKILL.md` 也明确写 math 不支持、降级为纯文本，这是**同类边界**，不是我方独有短板。

- 深色模板有等宽字体与灰底框线，但**不做语法高亮着色**（产物复核：0 个着色 run、0 个 `w:highlight`）。

- 1 MB 约 14~16 s，不建议用于整本书稿。

- 内容交给运行环境处理，**不等同于 100% 离线零上云**；完全离线、图形化批量、内置阅读器属桌面完整版能力。就声明与转换阶段行为而言，竞品在离线这一项更强，但当前产物不可用使该优势无法在成品上兑现。

- 依赖由运行环境按 `requirements.txt` 准备，脚本不自行安装。

- 竞品官方声明保留**图片、删除线、链接**，本次样本未含这些元素，**两家均未验证**；不默认两边都全中，也不默认我方没有。

- 彩色 emoji 在 Word 里变方框，根因是 Word 字体不做 emoji 回退，属于**两家都可能遇到**的共性问题，不是转换器的锅，别拿来当对比结论。

- 本文对竞品的结论**仅适用于 v1.0.1 这次产物**：关系类型命名空间写错是可修复的实现缺陷，不是零依赖路线的固有短板。修复后须重测。

## 结论

> 这次实测没有比成排版。用同一份样本跑完，「零依赖离线版」v1.0.1 生成的 5 KB `.docx` 在 Microsoft Word 里打不开，报错是"some parts are missing or invalid"；追下去发现是 `_rels/.rels` 里 officeDocument 关系的 Type 命名空间写错了，只改这一个字符串的诊断副本就能被程序读出。这是**一个可修复的实现缺陷，不是零依赖做不出排版的证据**。「文匠 Markdown 转 Word（1秒深色免Java）」v1.0.2 的深色版在同一份样本上正常打开，深色页面、三级标题、多列表格都看得见。

所以当前能直接交稿的只有文匠这一份，但理由要写准：**不是因为排版质感赢了，是因为对方这一版的产物还打不开**。零依赖、离线、5 KB 这些优势依然成立在声明与转换阶段，等它修好、重跑同一份样本、补上并排图，再谈"谁更能直接交稿"。

这轮最值钱的也不是"谁赢"，是两次纠偏：先推翻了"零依赖就做不好样式"的推测，再推翻了"解包看到样式就算样式做齐"的判断。**静态 XML ≠ 可用成品**，这句话比任何胜负结论都更经得起懂行的人看。

---

## 给读者的 3 条可执行建议

1. **选 Markdown 转 Word 技能时，别只看下载量**：拿一段含表格 + 代码块的样本，真机用 Microsoft Word 打开看一眼。下载量统计的是获取 / 触发次数，不是「产物可用」的次数。

1. **看到「打不开」先别怀疑自己电脑或扩展名**：可以用 `python-docx` 快速验一下包内关系表（`python -c "import docx; docx.Document('文件.docx')"`）；若报 `no relationship of type ... officeDocument`，问题在包内关系类型，不在你的环境。

1. **想省去排查麻烦、要一份开箱即用且经过真机验证的方案**：可以试试「文匠 Markdown 转 Word」，或离线桌面完整版（本文同一样本已在 Microsoft Word 真机打开验证）。

> 注：第 3 条是作者自家产品，按本文一贯口径显式标注，不作为对比结论的一部分，也不构成对竞品技术路线的否定。

---

## 关于本文的数据来源

- 竞品信息：技能市场短描述（用户 2026-12-26 18:23 提供）、展示数字（用户提供）、安装后 `C:/Users/mywo/.workbuddy/skills/markdown-to-word/SKILL.md`（v1.0.1，声明直接构建 OOXML 包及各类样式映射）、`scripts/md_to_docx.py`（本轮为定位打不开原因做了源码核对，涉及第 42/43、74、106、557–560、600–613 行）。

- 实测记录：2026-12-26 在本机以 `python scripts/md_to_docx.py 测评输入样本_三级标题代码块表格引用.md -o 测评样本_零依赖离线版.docx` 运行，退出码 0、0.472 s、5,036 B；文匠侧同日以 `--theme dark` 跑同一份样本，退出码 0、2.510 s、14,436 B，未触发降级。两份成品与诊断副本在 `docs/shots/`。

- 交叉验证：`zipfile.testzip()`、六个必需部件与 `Content_Types` 核对；python-docx 1.2.0 打开两份产物与诊断副本；诊断副本**仅修改 `_rels/.rels` 中 1 个关系 Type 字符串**，未改内容 XML、未改竞品技能源码、未写回安装目录。

- 真机截图：

- 文匠信息：此次对比的是workbuddy里面的skill.如需使用更强大的功能，请使用离线版文匠 Markdown_Office。

- 所有耗时为单次本机实测，未经第三方复现，引用请注明测试条件；行距、图片、删除线、链接等需 Word 目视的项目标为「未测」；竞品侧三指标标为「未能验证」。
