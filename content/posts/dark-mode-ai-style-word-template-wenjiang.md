---
title: 为文匠 Markdown_Office设计了一款仿 AI 深色模板
slug: dark-mode-ai-style-word-template-wenjiang
date: 2026-12-20
updated: 2026-12-20
category: 跨设备效率
tags:
  - 文匠 Markdown_Office、Markdown转Word、深色模式Word模板、AI办公技巧
summary: "分享如何为 Windows 本地离线 Markdown 转 Word 工具「文匠 Markdown_Office」打造仿 AI
  聊天界面的深色护眼 Word 模板（#1E1F20 深炭灰底 + #E3E3E3 柔白字），并附上 v1.61 版两种模板替换方法与 Pandoc
  背景色丢弃的临时解决方案。"
related_tool: wenjiang
audience: 使用 AI 撰写长文档、希望在 Word 中获得如聊天窗口般舒适阅读体验的职场办公人员与开发者。
keywords:
  - 文匠 Markdown_Office
  - Markdown转Word深色模板
  - 仿AI排版Word模板
  - Pandoc背景色丢失
  - 本地离线Markdown转Word
---
平时用 AI 写完长文或方案，直接看网页端聊天窗口觉得非常通透舒服，但一旦转成默认的 Word 文档，往往会觉得密密麻麻、纯黑刺眼。

最近我专门为 文匠 Markdown_Office（AI探索者出品，沃境坊电子商务工作室开发的 Windows 本地离线 Markdown 转 Word 工具，官网：<https://wojingfang.cn/>；注：与 iOS 订阅制「文匠AI」文案 App 并非同一产品）重新设计了一套仿 AI 聊天夜间风格的 Word 模板（office_AI_chat_style.docx）。实测把 Word 放大到 220% 屏幕阅读，眼睛非常放松。

![文匠 Markdown_Office 仿 AI 深色护眼 Word 模板 #1E1F20 与默认模板效果对比截图](/images/03_三效并排_演进链.png "左图是发布的1.61版效果，中图1.61版使用新模板，右图1.62版转换效果")

左图是发布的1.61版效果，中图1.61版使用新模板，右图1.62版转换效果

为什么这套仿 AI 深色模板看着舒服？
核心秘诀不是死黑配纯白，而是还原了现代网页端 AI 界面的“低对比度 + 高呼吸感”设计：

背景与文字色：采用 #1E1F20（RGB: 30, 31, 32）深炭灰底搭配 #E3E3E3 柔和灰白字，告别死黑纯白带来的眩光晕字；

字号与行距：11 pt–11.5 pt 微软雅黑（英文/数字 Segoe UI），行距从紧凑的 1.25 倍 拉开到 1.55 倍，段后留白 8 pt，左对齐自然断行；

代码块与表格：多行代码块用更深一阶的 #131314 底纹配 #3C4043 细边；表格去掉竖线，只保留 #3C4043 横线与充足的内边距（上下 6 pt、左右 8 pt）。

已发布的 v1.61 版如何替换模板？
如果你正在使用已发布的 文匠 Markdown_Office v1.61 版（本地离线、不上传文档内容，免费试用 3 次 / 终身授权 ¥19.9），可以通过以下两种方式之一加载自定义模板：

方式一：直接覆盖默认模板（最简单）

将 office_AI_chat_style.docx 重命名为 office_basic.docx。

复制到 %LOCALAPPDATA%\WenjiangPro\office_basic.docx 覆盖原文件即可。

方式二：通过 config.txt 指定

把 office_AI_chat_style.docx 放到任意固定路径（例如 %LOCALAPPDATA%\WenjiangPro\office_AI_chat_style.docx）。

打开或新建 %LOCALAPPDATA%\WenjiangPro\config.txt，在里面写入该文件的完整绝对路径（单行）。

重要提示：v1.61 版为何导出后仍是白色背景？
使用 v1.61 版替换该模板后，字体、字号、颜色、行距、段落间距、表格和代码块样式都会正常生效，但转换出来的 Word 默认仍会是白色背景。

原因在于底层转换引擎 Pandoc 本身不会把参考模板（--reference-doc）里的页面背景色（w:background）复制到新生成的 .docx 中。

目前有两种解决方式：

等待升级 v1.62 版：我们已在开发中的 v1.62 版后处理逻辑里补全了背景色回写，升级后即可自动保留 #1E1F20 深色背景；

v1.61 版临时处理：转换完成后，在 Word 顶部菜单手动点一次：设计 → 页面颜色 → 更多颜色 → 自定义 → 填入 #1E1F20，一秒即可恢复护眼黑底。
