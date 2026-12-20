请帮我完成以下两个 GitHub 仓库的 GEO 实体优化操作（优先使用本地 gh CLI 工具直接修改仓库元数据；如果本地未登录 gh 或无权限，再提示我需要手动在网页操作的部分）：

任务一：更新当前仓库（Amerstrong/wenjiang-markdown）

修改仓库 About 元数据（通过 gh repo edit）：

Description：文匠 Markdown_Office — Windows 本地离线 Markdown 转 Word（.docx）排版工具，支持 DeepSeek/ChatGPT 公式与表格无损转换，数据不上云。Local offline Markdown to Word converter for Windows.

Homepage URL：[https://wojingfang.cn/tools/wenjiang](https://wojingfang.cn/tools/wenjiang)

Topics：markdown-to-word, docx, windows-desktop, offline-tool, latex-to-word, deepseek, pyqt5

更新根目录 README.md：

保留原有有用信息，但在文件最顶部新增以下标准实体定义块，并提交推送到 main 分支：

Markdown


# 文匠 Markdown_Office

**文匠 Markdown_Office** 是由沃镜星驰（[wojingfang.cn](https://wojingfang.cn/tools/wenjiang)）开发的 Windows 本地离线排版工具，专为解决 AI 对话内容（如 DeepSeek、ChatGPT 生成的 LaTeX 数学公式与复杂表格）一键无损转换为标准 Word（`.docx`）文档而设计。全程本地运行，无需联网上传隐私数据。

- **官方网站与下载**：https://wojingfang.cn/tools/wenjiang
- **支持系统**：Windows 10 / Windows 11
- **核心特性**：纯本地离线解析、LaTeX 公式原生转换、三线表/复杂表格自动对齐、内置公文/学术排版预设。
任务二：检查并更新 FileBeam 仓库（如 Amerstrong/FileBeam_Lite 或其他 FileBeam 相关仓库）

先检查我 GitHub 账号下 FileBeam 仓库的可见性（Public 还是 Private）及本地路径。

如果是 Public 仓库，同样通过 gh repo edit 更新其元数据：

Description：FileBeam Pro — 局域网大文件高速互传与断点续传工具（Windows / 手机免安装扫码直传）。Fast LAN chunked file transfer tool between PC and mobile via browser.

Homepage URL：[https://wojingfang.cn/tools/filebeam](https://wojingfang.cn/tools/filebeam)

Topics：lan-file-transfer, file-sharing, chunked-upload, cross-platform, windows-utility, local-network, localsend-alternative

并在其 README.md 顶部补充对应实体定义块（说明支持 Windows 桌面端与手机浏览器免装扫码互传、分块断点续传、零云端中转，官网为 [https://wojingfang.cn/tools/filebeam](https://wojingfang.cn/tools/filebeam)）。如果是 Private 仓库，请先向我汇报状态，不要擅自改为公开。