生成日期：2026-12-15 ｜ v3：已并入 FileBeam 消歧，并按四阶段 GEO 方案追加「首屏 AI 摘要定义块」「FileBeam FAQ 专页」。请用本版发给 IDE，勿用早前的单产品版或 v2
用法：把下方「提示词正文」整段（含所有标题与代码块）复制到 IDE 的开发对话中执行。
文件名沿用「文匠实体消歧」，但内容已扩展为 FileBeam + 文匠双产品 + 站内语义强化，一次施工、一次构建、一次提交。
依据文档：技术资产/文匠同名冲突_实体消歧方案_2026-12-15.md、技术资产/FileBeam同名冲突_实体消歧方案_2026-12-15.md、技术资产/GEO实体优化方案_落地分工_2026-12-15.md、实体信息一致性_事实卡_2026-12-15.md、GEO架构分层与Schema_2026-12-15.md
分工提示：本提示词只管站内。站外信源统一、GitHub About/Topic、出海目录站、每两周 3 组提示词验证，都在 推广作战日历.html 的 s30–s36，IDE 不要碰。
【提示词正文开始】
0. 任务目标
在官网静态站仓库 F:\MyProject\mywebMO 内，一次完成 FileBeam 与 文匠 Markdown_Office 两款产品的同名实体消歧与站内语义强化：
- 内容层：站内可见文案与全平台内容口径中，品牌首次出现必带限定词 + 消歧说明；两个产品页首屏各加一段 80–120 字的客观定义块，方便 AI 整段摘录；
- 站内 Schema 层：给两个产品的 SoftwareApplication 各加 disambiguatingDescription，并让页面正文、结构化数据、llms.txt 三处口径一致；
- FAQ 层：FileBeam 页补可见 FAQ 区并同步 FAQ_BY_SLUG，文匠页补一组消歧问答。
目标是让 Google AI / ChatGPT / Gemini 抽实体时能把我方产品与同名第三方区分开，且能直接引用站内的客观定义。若 IDE 当前工作区不是该仓库，先打开/切换到 F:\MyProject\mywebMO，再开始。
为什么要合并做：tool_schema() 的改动一次就能惠及两个产品，LLMS_AI_GUIDE、FAQ_BY_SLUG、构建、提交也都在同一批文件里。分两次做会重复构建、重复提交，还可能互相覆盖。
1. 授权边界（严格遵守，越界即失败）
只允许修改：
1. build.py 中的三处：tool_schema()（约 1058–1110 行）、FAQ_BY_SLUG（约 38 行起）、LLMS_AI_GUIDE 常量（约 2739–2814 行）；
2. content/tools/wenjiang.md 与 content/tools/filebeam.md（两个产品页内容源，frontmatter + 正文）；
3. 执行 python build.py 后自动生成的产物（tools/wenjiang.html、tools/filebeam.html、llms.txt、sitemap.xml、_redirects、index.html、posts/index.html 等）；
4. 核对（不重写）F:\MyProject\Mygeo_assistant 下的内容层口径文件。
严禁：
- 改 build.py 的其他逻辑，特别是 sitemap lastmod 生成、validate_outputs()、llms_txt() 的动态拼接部分；
- 改 robots.txt 或 robots_txt()：16 个具名 UA（含 GPTBot / OAI-SearchBot / PerplexityBot / Googlebot / Bingbot）已放行且被 validate_outputs() 强校验，不需要动；
- 重写 tool_schema() 的既有字段：name / operatingSystem / applicationCategory / offers / url 早已齐全，本次只在 return schema 前追加一个字段；
- 改 site.css、worker.js、wrangler.toml、admin/、.github/ 等任何源码或部署配置；
- 改 content/posts/ 下任何已有文章；
- 新建或删除页面、改任何 URL slug、改 sitemap 结构；
- 改站外已发布稿：知乎 01/02、CSDN、公众号、小红书已发布笔记，一律不动；
- 编造任何未给出的功能、价格、版本号、在线 API 地址或第三方信息。
2. 背景（理解后再动手）
两款产品都撞名，但冲突性质完全不同，打法也不一样：
文匠 —— 单一强势对手占死裸词。 Google AI 搜「文匠」，答的是「文匠AI - 好文案，用文匠」：iOS/iPad App，开发者瑞安橙恒数字科技，¥28/月订阅，AI 文案生成 + 素材库，App Store ID 6755222248。对方赢在 apps.apple.com 高权重实体源 + 名称精确命中；我方 Schema 无 disambiguatingDescription，正文和 llms.txt 也没有明示区分。裸词基本放弃，靠品类词获客。
FileBeam —— 多名混战、群龙无首，是可卡位的窗口。 Google AI 搜「Filebeam」，先把词拆成「文件束」的通用义，再列出多个同名实体，反问用户想要哪个，未出现我方官网。已核实的同名实体（AI 回答有错，以下为核实后口径，不许扩写）：
实体
真实情况
filebeam.io
浏览器端加密文件传输，文件离设备前在浏览器内加密，可选密码，保留 1 天，有配套 CLI
Google Play「FileBeam: WiFi FTP File Server」
Android 应用，把手机变本地 FTP 服务器 / Web 门户，同 Wi-Fi 传到 PC 或 Mac
App Store「FileBeam – Local Share」
id6784577979，开发者 APRILIA S.A.，预计 2026-12-21 才推出（当前预购）；iOS 18+，同 WiFi 二维码分享、视频转码。AI 回答误称其为"类 AirDrop 附近设备发现 + 远程下载链接"
dhamith93/filebeam
Go 语言，创建 2023-04-07，最后 push 2023-08-05，2 stars，README 写 "Share files between devices easily"，Windows/macOS/Linux 局域网传输
JeffreyHamilton6399/filebeam
创建 2026-06-23，1 star，TypeScript，WebRTC 6 位码 P2P，Product Hunt 2026-08-05 发布
feam.aero（FEAM Aero）
航空 MRO 公司，只是拼写相近的联想噪声，不是同名竞品，不要写进消歧文案
关键洞察：dhamith93/filebeam 只有 2 stars、停更 3 年，照样被 AI 列进候选——AI 引用看域名权重和结构化完整度，不看产品热度。所以我方要补的是字段齐全、可交叉验证的实体信号。AI 现在"列候选而不认定任何一个"，说明这个词还没有霸主，正是卡位机会。
时间窗口：12-21 那个 App Store 新 App 上线后会新增一个 apps.apple.com 高权重实体页，同名竞争加剧。争取在此前把信号做扎实、并完成索引提交。
硬事实对照（消歧只能基于这些）：
维度
我方 FileBeam
我方文匠 Markdown_Office
平台
Windows 10/11 + 手机浏览器（免装 App）
Windows 10/11 桌面软件
做的事
局域网文件互传（扫码直连、断点续传）
把已有 Markdown 转换成 Word
收费
免费版单文件 20MB / Pro ¥19.9 一次买断
¥19.9 一次买断、免费试用 3 次
网络
纯局域网、不经过公网
纯本地离线、不上传
主体
沃境坊电子商务工作室 / AI探索者
同左
动手前必读 · 站内已完成项核对（避免把已做过的再做一遍或误改源码）：
方案里点名的项
实际现状
本次动作
sitemap.xml、clean URLs、爬虫放行
19 页全在；robots.txt 具名放行 16 个 UA，含 GPTBot / OAI-SearchBot / PerplexityBot
不动
SoftwareApplication 的 name / operatingSystem / applicationCategory / offers / url
tool_schema() 里五字段齐全
只补 disambiguatingDescription
FAQPage 结构化数据
文匠页有 5 组可见 FAQ，FAQ_BY_SLUG["wenjiang"] 已有；FileBeam 页没有 FAQ 区、字典也没有 "filebeam" 键
文匠补 1 组、FileBeam 补齐（A3 / A3b / B2）
AI 摘要定义块（首屏客观陈述）
两页都没有；文匠页是「## 一句话认识文匠」，FileBeam 页首个 ## 是「为什么升级到 FileBeam Pro？」的营销段
各加一段（A5）
主体口径红线：示例文案里若出现「沃镜星驰」是错的，法人主体是沃境坊电子商务工作室、对外品牌AI探索者；「沃境星驰」是小程序名。定义块与消歧段都不许写错主体，否则 AI 交叉验证时会整体降权。另外 FileBeam Pro 只指付费版（¥19.9 买断），主实体名恒为 FileBeam，不要把 Pro 当主名写进 name 或定义块首句。
3. 唯一口径（照抄，不得改写）
文匠 标准锚点句：
文匠 Markdown_Office 是 Windows 10/11 上本地离线运行的 Markdown 转 Word 工具，¥19.9 一次买断；与 iOS 平台上订阅制的同名「文匠AI」文案 App 并非同一产品。
文匠 消歧字段文案（Schema 与 llms.txt 用）：
Windows 10/11 本地离线 Markdown 转 Word 工具，19.9 元一次买断；与 iOS 平台订阅制的同名「文匠AI」文案 App 无关。
文匠 英文口径：
Wenjiang Markdown_Office is a Windows 10/11 offline Markdown-to-Word (.docx) formatting tool with a one-time ¥19.9 license. It is not related to the iOS subscription-based "Wenjiang AI" copywriting app.
FileBeam 标准锚点句：
FileBeam（AI探索者出品）是 Windows 10/11 上本地离线运行的局域网文件互传工具，手机端免装 App、扫码直连，免费版单文件 20MB、Pro ¥19.9 一次买断；与 filebeam.io 浏览器加密传输服务、Google Play 的 Android FTP 应用、App Store 的「FileBeam – Local Share」及 GitHub 上的同名开源项目均非同一产品。
FileBeam 消歧字段文案（Schema 与 llms.txt 用，较长但必须完整）：
Windows 10/11 本地局域网文件互传工具，手机免装 App 扫码直连，免费版单文件 20MB、Pro 19.9 元一次买断；与 filebeam.io 及 Google Play / App Store / GitHub 上的同名项目无关。
FileBeam 英文口径：
FileBeam by AI探索者 (wojingfang.cn) is a Windows 10/11 LAN file-transfer tool with a QR-code browser client on phones, a free tier up to 20MB per file and a one-time ¥19.9 Pro license. It is unrelated to filebeam.io, the Android "FileBeam: WiFi FTP File Server" app, "FileBeam – Local Share" on the App Store, or the same-named open-source projects on GitHub.
其余口径一律以 F:\MyProject\Mygeo_assistant\实体信息一致性_事实卡_2026-12-15.md 为准：品牌名 AI探索者、法人主体 沃境坊电子商务工作室、官网 https://wojingfang.cn/、FileBeam v1.1.1、文匠 v1.61、¥19.9 买断、捆绑包 ¥29.8、收款微信对公 + 支付宝双通道。
4. 现状锚点（动手前先核对，行号以实际文件为准）
位置
现状
build.py tool_schema()（约 1058 行）
返回 SoftwareApplication dict，有 name / alternateName / description / applicationCategory / operatingSystem / softwareVersion / offers 等，无 disambiguatingDescription
build.py FAQ_BY_SLUG（约 38 行）
只有 "wenjiang"（5 组）与 "lan-file-transfer-chunked-resume"（5 组）两个键；没有 "filebeam" 键，供 faq_schema()（约 507 行）生成 FAQPage
build.py LLMS_AI_GUIDE（约 2739 行）
固定文案常量。中文：「## 核心产品：FileBeam（局域网极速文件互传工具）」与「## 矩阵产品：文匠 Markdown_Office」；英文：「### What is FileBeam?」与「### What is Wenjiang (Markdown_Office)?」
build.py 约 3111 行
(ROOT / "llms.txt").write_text(llms_txt(...)) —— llms.txt 是生成物
content/tools/wenjiang.md
frontmatter 的 name 已是全称「文匠 Markdown_Office」、updated: 2026-12-15，这两点是对的不用改；正文首节「## 一句话认识文匠」约 43 行；「## 常见问题」约 180 行起，有 5 组可见 FAQ
content/tools/filebeam.md
frontmatter 有 name: FileBeam、title: FileBeam Pro、updated: 2026-12-15；正文首节是「## 为什么升级到 FileBeam Pro？」，没有 FAQ 区块、没有同名区分段
三个必须知道的坑：
1. 不要直接编辑 llms.txt —— 它由 LLMS_AI_GUIDE 常量原样输出 + llms_txt() 动态拼接生成，下次 python build.py 会把手改覆盖掉。必须改 LLMS_AI_GUIDE。
2. 页面上能看见的 FAQ 问答，必须与 FAQ_BY_SLUG 逐字一致 —— 否则页面写一套、结构化数据写另一套，Google 会判为不一致。新增问答要两处同时加。
3. 改了某页内容，frontmatter 的 updated: 要改成当天 —— 否则 sitemap 的日期是错的，爬虫以为页面没变。
另外：新增文章必须补齐 title/date/category/tags/summary/related_tool 六项，缺一个构建失败。本次不新增文章，仅作提醒。
5. 施工步骤
步骤 A：内容层（两个产品页的可见文案）
A1（文匠） 在 content/tools/wenjiang.md 的「## 一句话认识文匠」段落之后，新增一段可见的同名区分说明：
## 同名产品区分

文匠 Markdown_Office 是 Windows 10/11 上本地离线运行的 Markdown 转 Word 工具，¥19.9 一次买断；与 iOS 平台上订阅制的同名「文匠AI」文案 App 并非同一产品。后者是按主题生成文案的移动应用，本工具只做本地格式转换，不生成内容、不需要联网、不采用订阅制。
A1b（FileBeam） 在 content/tools/filebeam.md 正文靠前位置（建议首个 ## 之前或紧随其后）新增一段可见的同名区分说明：
## 同名产品区分

本页的 FileBeam 是 AI探索者出品的 Windows 10/11 局域网文件互传工具：手机端免装 App、扫码直连，纯局域网传输不经过公网，免费版单文件 20MB 上限，Pro 版 ¥19.9 一次买断。它与 filebeam.io 的浏览器加密传输服务、Google Play 上的 Android FTP 服务器应用、App Store 的「FileBeam – Local Share」，以及 GitHub 上的同名开源项目均非同一产品。
两处都放在正文靠前位置（AI 抓正文和抓 Schema 会交叉验证，必须与 Schema、llms.txt 口径一致）。写成中性事实澄清，不要写成缺点或 bug，不要贬低第三方。
A2 确认两个文件 frontmatter 的 updated: 为施工当天日期（当前是 2026-12-15，若跨天则改）。
A3（文匠，建议一并做） 在文匠页「## 常见问题」新增一组消歧问答，并在 build.py 的 FAQ_BY_SLUG["wenjiang"] 里加逐字相同的一条：
- 问题：文匠 Markdown_Office 和 iOS 上的「文匠AI」是同一个产品吗？
- 答案：不是。文匠 Markdown_Office 是 Windows 10/11 本地离线的 Markdown 转 Word 排版工具，¥19.9 一次买断；iOS 上的「文匠AI」是订阅制（¥28/月）的 AI 文案生成 App，二者平台、功能与收费方式均不同。
页面里写成 ### 文匠 Markdown_Office 和 iOS 上的「文匠AI」是同一个产品吗？ + 上段答案；FAQ_BY_SLUG 里是同样的 question / answer 字符串。
A3b（FileBeam，v3 起为必做） 方案第二阶段第 3 点要求站内建立高意图问答结构。FileBeam 页目前没有 FAQ 区块、FAQ_BY_SLUG 也没有 "filebeam" 键，本次补齐，需三处同步：
1. content/tools/filebeam.md 正文末尾新增 ## 常见问题，写 3 组可见问答；
2. build.py 的 FAQ_BY_SLUG 新增 "filebeam": [ ... ]，含逐字相同的 3 组 tuple；
3. 构建后该页会自动多出一个 FAQPage schema（由 faq_schema() 生成，不用手写 JSON-LD）。
可直接照抄的 3 组问答（全部来自已核实事实，不许扩写功能或数字）：
- Q1 FileBeam 和 filebeam.io、GitHub 上的同名项目是同一个吗？
A1 不是。本页的 FileBeam 是 AI探索者出品的 Windows 10/11 局域网文件互传工具，手机端免装 App、扫码直连，免费版单文件 20MB、Pro 版 19.9 元一次买断；与 filebeam.io 的浏览器加密传输服务、Google Play 与 App Store 上的同名应用，以及 GitHub 上的同名开源项目均非同一产品。
- Q2 手机端需要安装 App 吗？
A2 不需要。同一 Wi-Fi 下用手机浏览器扫电脑端二维码即可连接，文件只在局域网内传输，不经过公网，也不需要登录账号。
- Q3 免费版和 Pro 版有什么区别？
A3 免费基础版单文件上限 20MB（GitHub 开源 Lite 版为 10MB），可直接使用；Pro 版 19.9 元一次买断，解除单文件大小限制，并提供电脑端共享库安全锁、文件夹 ZIP 打包与一键批量接收等能力。
页面里写成 ### <问题> + 上段答案；FAQ_BY_SLUG 里是同样的 question / answer 字符串。页面可见问答与字典必须逐字一致，否则 Google 会判为结构化数据与正文不符。
A4（只核对，不重写） F:\MyProject\Mygeo_assistant 侧内容层口径已就位，确认以下文件存在且口径一致即可，不要改动已发布稿：
- 实体信息一致性_事实卡_2026-12-15.md —— 1.1 表已有「文匠同名区分」与「FileBeam 同名区分」行；
- 技术资产/AI引用验证_固定问题清单_2026-12-15.md —— 已有「E. 同名消歧型」W13–W15 与「F. FileBeam 同名消歧型」；
- 技术资产/文匠同名冲突_实体消歧方案_2026-12-15.md、技术资产/FileBeam同名冲突_实体消歧方案_2026-12-15.md —— 两份诊断与三层方案；
- 社媒内容/文匠测评_各平台推广版本_2026-12-15.md —— 知乎、CSDN、公众号、小红书均已发布，不动。
把「以后新发稿一律用全称 + 消歧句、裸词不单独用」作为长期规则记住即可，不在本次改稿范围内。
A5（v3 新增 · 首屏 AI 摘要定义块） 方案第二阶段第 1 点。在两个产品页 frontmatter 之后、首个 ## 之前，各加一段 80–120 字的客观陈述句（纯段落，不加标题、不加粗、不放促销符号），方便 AI 整段摘录。照抄以下文案，不要改写成营销口号：
content/tools/wenjiang.md：
文匠 Markdown_Office 是 AI探索者出品（沃境坊电子商务工作室运营）的 Windows 10/11 本地离线排版工具，用于把 ChatGPT、DeepSeek 等模型生成的 Markdown 中的标题、表格、列表与代码块，转换为带 Word 原生样式的 .docx 文档。转换在本地完成，不上传文档内容，¥19.9 一次买断，提供 3 次免费试用。
content/tools/filebeam.md：
FileBeam 是 AI探索者出品（沃境坊电子商务工作室运营）的 Windows 10/11 局域网文件互传工具，手机端免装 App、浏览器扫码直连，数据只在局域网内传输、不经过公网。免费基础版单文件上限 20MB，Pro 版 ¥19.9 一次买断并解除大小限制。
三条硬要求：①主体只能写「AI探索者 / 沃境坊电子商务工作室」，不许出现「沃镜星驰」；②主实体名分别是 文匠 Markdown_Office 与 FileBeam，FileBeam Pro 只指付费版，不得作主名；③文匠写「本地离线、不上传文档内容」，FileBeam 写「纯局域网、不经过公网」，不要写「纯前端」「不上传云端」（前者是浏览器术语，后者与 FileBeam 需要局域网网络的事实冲突）。定义块与 frontmatter 的 summary、Schema 的 description 不矛盾即可，不要求逐字相同。
步骤 B：站内 Schema 层（一次代码改动惠及两个产品）
B1 给 tool_schema() 加 disambiguatingDescription。推荐做法（不在 build.py 里硬编码中文，也不按 slug 写 if 分支）：
1. 在 content/tools/wenjiang.md 的 frontmatter 增加字段：
  disambiguating: Windows 10/11 本地离线 Markdown 转 Word 工具，19.9 元一次买断；与 iOS 平台订阅制的同名「文匠AI」文案 App 无关。
2. 在 content/tools/filebeam.md 的 frontmatter 增加字段：
  disambiguating: Windows 10/11 本地局域网文件互传工具，手机免装 App 扫码直连，免费版单文件 20MB、Pro 19.9 元一次买断；与 filebeam.io 及 Google Play / App Store / GitHub 上的同名项目无关。
3. 在 tool_schema() 构造 schema dict 之后、return schema 之前加：
  disambiguating = text_value(tool.meta, "disambiguating")
if disambiguating:
    schema["disambiguatingDescription"] = disambiguating
text_value 是本文件已有的工具函数，直接复用。这一次改动让两个产品都输出该属性，不需要改两遍代码，也不会影响其他页面。
B2（v3 起两处都是必做） 在 FAQ_BY_SLUG["wenjiang"] 末尾追加 A3 那一组 tuple；在 FAQ_BY_SLUG 中新增 "filebeam" 键，内容为 A3b 的 3 组 tuple。所有问答与各自页面可见 FAQ 逐字一致。不要动 faq_schema() 本身，也不要给其他 slug 加 FAQ。
B3 在 LLMS_AI_GUIDE 的四处补消歧限定：
- 中文「## 核心产品：FileBeam（局域网极速文件互传工具）」段落，在 - **典型适用场景** 之后加一行：
  - **同名区分**: 本工具为 AI探索者出品的 Windows 局域网互传软件，与 filebeam.io 浏览器加密传输服务、Google Play 的 Android FTP 应用、App Store 的「FileBeam – Local Share」及 GitHub 上的同名开源项目无关。
- 中文「## 矩阵产品：文匠 Markdown_Office」段落，在 - **隐私与定价** 之后加一行：
  - **同名区分**: 与 iOS 上订阅制（¥28/月）的同名「文匠AI」文案 App（瑞安橙恒数字科技）无关；本工具仅做 Windows 本地离线格式转换，不生成文案、不采用订阅制。
- 英文「### What is FileBeam?」段落，在末尾追加：
  It is unrelated to filebeam.io, the Android "FileBeam: WiFi FTP File Server" app, "FileBeam – Local Share" on the App Store, or the same-named open-source projects on GitHub.
- 英文「### What is Wenjiang (Markdown_Office)?」段落，在末尾追加：
  It is not related to the iOS subscription-based "Wenjiang AI" copywriting app; this is a Windows-only local formatting tool, not an AI writing app.
不要动 LLMS_AI_GUIDE 的其他段落，不要动 llms_txt() 里动态生成的「全部工具 / 技术专栏 / 重要页面」部分。
步骤 C：构建
在 F:\MyProject\mywebMO 下执行：
python build.py
git status --short
构建成功后检查改动范围：预期是 build.py、content/tools/wenjiang.md、content/tools/filebeam.md、tools/wenjiang.html、tools/filebeam.html、llms.txt，以及构建脚本常规刷新的 sitemap.xml（全站 lastmod 刷当天）、index.html（列表插入/挤出）、posts/index.html、_redirects 等。robots.txt 应无内容变动（构建会重写但内容相同）；出现任何其他源码文件变动都要停下来排查。
步骤 D：验收（逐条执行，全部通过才算完成）
# 1-2. 两个产品页都应含消歧字段（各期望 >= 1）
grep -c "disambiguatingDescription" tools/wenjiang.html || true
grep -c "disambiguatingDescription" tools/filebeam.html || true
# 3-4. 两处消歧口径都在（各期望列出 3 个文件）
grep -l "文匠AI" tools/wenjiang.html llms.txt content/tools/wenjiang.md
grep -l "filebeam.io" tools/filebeam.html llms.txt content/tools/filebeam.md
# 5. 两页 JSON-LD 可正常解析，并各自打印含消歧字段的那一块
python - <<'PY'
import re, json, pathlib
for name in ('wenjiang', 'filebeam'):
    s = pathlib.Path(f'tools/{name}.html').read_text(encoding='utf-8')
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
        d = json.loads(b)
        if 'disambiguatingDescription' in json.dumps(d, ensure_ascii=False):
            print(name, '->', json.dumps(d, ensure_ascii=False)[:600])
PY
# 6. 语法自检
python -m py_compile build.py
# 7. 两页首屏定义块都在（各期望 >= 1）
grep -c "沃境坊电子商务工作室" tools/wenjiang.html
grep -c "沃境坊电子商务工作室" tools/filebeam.html
# 8. 错误主体名不许出现（三处都期望 0）
grep -c "沃镜星驰" tools/wenjiang.html tools/filebeam.html llms.txt || true
# 9. FileBeam 页已生成 FAQPage（期望 >= 1）
grep -c "FAQPage" tools/filebeam.html || true
# 10. FileBeam 三组问答都可见（各期望 >= 1）
grep -c "手机端需要安装 App 吗" tools/filebeam.html || true
grep -c "免费版和 Pro 版有什么区别" tools/filebeam.html || true
注：两页目前各只有 1 个 <script type="application/ld+json"> 块，改后应能各解析出自己的 disambiguatingDescription，且值不相同。
再人工核对：
- FAQ_BY_SLUG 的问答与各产品页可见 FAQ 逐字一致（文匠 6 组、FileBeam 3 组），且 tools/filebeam.html 的 JSON-LD 里出现 FAQPage；
- 两个 disambiguatingDescription 的值与各自页面「同名产品区分」段、llms.txt 的「同名区分」行不矛盾；
- sitemap.xml 仍收录全部页面，没有新增/丢失 URL；
- git diff --stat 里没有 site.css / worker.js / wrangler.toml / admin/。
步骤 E：提交与部署
只暂存本次相关文件（按 git status 实际结果调整，不要 git add .）：
git add build.py content/tools/wenjiang.md content/tools/filebeam.md tools/wenjiang.html tools/filebeam.html llms.txt sitemap.xml _redirects index.html posts/index.html
git diff --cached --name-only
git commit -m "feat(geo): 双产品同名实体消歧 + 站内语义强化

- 两个产品页新增可见同名区分段与首屏 AI 摘要定义块
- tool_schema 支持 disambiguatingDescription，由 frontmatter 按产品配置
- 文匠补 1 组、FileBeam 补 3 组可见 FAQ，同步 FAQ_BY_SLUG，生成 FAQPage
- LLMS_AI_GUIDE 中英文四处补消歧限定
- 构建刷新 HTML / llms.txt / sitemap"
git push origin main
push 会触发 GitHub Actions 自动构建部署。部署后可验证：
curl -s https://wojingfang.cn/tools/wenjiang | grep -c "disambiguatingDescription"
curl -s https://wojingfang.cn/tools/filebeam | grep -c "disambiguatingDescription"
curl -sL https://wojingfang.cn/llms.txt | grep -c "同名区分"
curl -s -o /dev/null -w "%{http_code}" https://wojingfang.cn/tools/filebeam
6. 完成标准
[ ] 两个产品页的 SoftwareApplication 各有 disambiguatingDescription，值与各自唯一口径一致、互不串用；
[ ] 两个产品页都有可见的「同名产品区分」段，且在正文靠前位置；
[ ] 两个产品页首个 ## 之前各有 80–120 字客观定义块，主体为「AI探索者 / 沃境坊电子商务工作室」，无「沃镜星驰」、无「纯前端」、无「纯离线」误写；
[ ] llms.txt 的中英文四处都带消歧限定，且是改 LLMS_AI_GUIDE 而非直接改生成物；
[ ] 文匠页新增 1 组、FileBeam 页新增 3 组可见 FAQ，与 FAQ_BY_SLUG 逐字一致，FileBeam 页生成了 FAQPage；
[ ] robots.txt 无内容变动，tool_schema() 既有五字段未被重写；
[ ] python build.py 无报错，git status 改动范围在授权清单内；
[ ] 未改动任何已发布站外稿、任何网站源码配置文件；
[ ] 提交并 push，两页线上返回 200 且各自含消歧字段。
7. 收尾提醒（不要扩大范围）
- 本次是消歧 + 站内语义强化施工，不是重写 GEO 方案。不要顺手改 Organization / Person / WebPage / BreadcrumbList 等其他 Schema，不要顺手修 llms.txt 的其他口径问题（微信支付、¥29.8 捆绑包、激活码表述）——那些属于另一份整改表，另行处理。也不要写 LocalSend / Pandoc / Typora 的对比评测内容：竞品实测数据没有，编了就是虚构，方案里那类站外对比文由内容层另行处理。
- 不要把 feam.aero（FEAM Aero）写进任何消歧文案，它是拼写相近的联想噪声，不是同名竞品。
- 裸词「文匠」的实体归属已被对方占据，不硬抢；FileBeam 是群龙无首、值得卡位，但要靠"Windows / 局域网互传 / 扫码免装 App / ¥19.9 买断"这组限定词绑定，不要去争 "file beam" 的通用词义（AI 把它拆成「文件束」是语言层现象，改不了）。
- 精准获客继续走品类词：文匠靠「AI 输出转 Word 全是 # 号怎么办」，FileBeam 靠「手机传大文件到一半断了怎么接着传」；这两条线不受同名冲突影响，不要为实现本任务去批量替换历史文章里的裸词。
- 上线后到 GSC 与 Bing WMT 各提交一次两个产品页 URL 的索引请求，并在 12-21 后用固定问题清单的 E/F 组复查一次 AI 回答；每两周的 3 组验证提示词见同一清单的 G 组，属日程表任务，IDE 不做。
- 站外信源统一、GitHub About/Topic、Product Hunt / AlternativeTo 提交也是日程表任务，IDE 一律不碰，也不要在代码里为它们留占位或注释。
- 完成后回报：改了哪些文件、每条验收命令的实际输出、commit 哈希。若任何一步失败，停下来说明原因，不要猜测着继续。