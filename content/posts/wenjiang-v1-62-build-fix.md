---
title: "文匠 v1.62 打包修复实录：No module named 'docx' 与白底模板失效的根因与修复"
slug: wenjiang-v1-62-build-fix
date: 2026-12-21
updated: 2026-12-21
category: 版本更新
tags:
- 文匠 Markdown_Office
- Nuitka 打包
- python-docx
- 深色模板
- Markdown 转 Word
- 本地离线工具
summary: 文匠 v1.62 打包后暴露的两个问题：转换报 No module named 'docx' 导致深色模板后处理中断；界面选「标准办公（白底）」仍输出深色背景。本文给出根因排查、具体修复（dev 环境补装 python-docx 1.2.0 与 lxml 6.2.1、导入提到模块顶部、get_template_path 区分内置模板与 config.txt）、重新打包耗时与线上分发收尾，并附参数速查表。
related_tool: wenjiang
audience: 用 Nuitka / PyInstaller 打包 Python 桌面程序遇到隐 imports 依赖丢失的开发者，以及使用文匠深色模板与自定义模板路径的用户。
keywords:
- No module named docx
- python-docx 打包缺失
- Nuitka 打包隐式依赖
- 文匠 v1.62 修复
- 深色模板背景色失效
- get_template_path
- Markdown 转 Word
- 本地离线 Word 转换
seo_title: 文匠 v1.62 打包修复：docx 缺失与白底模板失效｜AI实践者
seo_description: 复盘文匠 v1.62 两个打包 Bug：No module named 'docx' 与切换白底仍输出深色。给出根因、python-docx 1.2.0 / lxml 6.2.1 安装、get_template_path 优先级修复、Nuitka 重新打包参数与耗时，附完整参数速查。
---

## 一句话结论

v1.62 的两个问题都出在「开发机跑得通、打包后行为变了」这条缝隙上：一个是 Nuitka 没扫到写在函数内部的 `docx` 导入，一个是本地 `config.txt` 的优先级高于界面下拉框。修复只动了两处代码逻辑和一个环境依赖，没有改转换内核。

> 版本口径：文匠 Markdown_Office 由沃境坊电子商务工作室开发、AI实践者出品，官网 `wojingfang.cn`，Windows 本地离线 Markdown 转 Word 工具；与 iOS 订阅制「文匠AI」文案 App 并非同一产品。本文记录 v1.62 打包与分发阶段的真实修复过程，参数均来自本机实测与源码。

## 一、Bug 1：`No module named 'docx'` 让深色模板后处理中断

### 现象

打包后的 `wenjiang.exe` 转换时弹窗报：

```
转换失败：No module named 'docx'
```

Pandoc 其实已经把 `.docx` 生成出来了，但紧接着执行的 `python-docx` 后处理——复制深色页面背景、统一列表缩进、替换分割线——在导入阶段就报错中断。结果就是：界面选了「仿 AI 深色护眼」，输出的文件却是 Pandoc 的原始白底样式，所有后处理一项都没生效。

### 根因

两条原因叠加：

1. **环境缺依赖**：`build.bat` 用 `conda activate dev`（Python 3.12）做 Nuitka 打包，而 `dev` 环境此前没装 `python-docx`。开发机能跑是因为另一个环境里装过，打包环境却是干净的。
2. **导入位置不利于静态识别**：`converter.py` 里 `from docx import Document` 写在函数内部。Nuitka 的静态依赖扫描对这种运行时才执行的导入不敏感，即使环境里有包也可能漏打。

### 修复措施

- 在 `dev` 环境安装 `python-docx 1.2.0` 及其依赖 `lxml 6.2.1`；
- 把 docx 相关导入移到 `converter.py` **模块顶部**，让静态扫描能直接看见：

```python
import pypandoc
import os
from docx import Document
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
```

- 重新执行 `build.bat` 打包，Nuitka 成功打入 `docx` 模块及 **23 个内置模板资源**，本次耗时 **3 分 28 秒**。

### 验证

打包后的 `wenjiang.exe` 转换不再报 `No module named 'docx'`，深色模板的页面背景色、列表缩进、分割线后处理恢复正常。

## 二、Bug 2：界面选「标准办公（白底）」仍输出深色背景

### 现象

修好 docx 缺失后，转换不再报错。但下拉框选「标准办公（白底）」时，输出的 Word 依旧是深色背景——明明选了白底，结果却跟着本机历史配置走。

### 根因

`converter.py` 的 `get_template_path()` 此前把 `%LOCALAPPDATA%\WenjiangPro\config.txt` 设为**无条件最高优先级**。本机 `config.txt` 里配置过深色模板的绝对路径，于是无论界面下拉框传的是 `office_basic.docx` 还是 `office_AI_chat_style.docx`，都会被 `config.txt` 强行覆盖。

本质是一个优先级边界没划清：**用户显式选择**应该压过**上次记住的自定义路径**，原实现反过来了。

### 修复措施

把函数签名改为 `get_template_path(template_name=None)`，并重写优先级：

```python
def get_template_path(template_name=None):
    if template_name is None:
        # 仅未指定内置模板时，才读 config.txt 里的自定义路径
        if os.path.exists(config_file):
            with open(config_file, "r", encoding="utf-8") as f:
                path = f.read().strip()
                if path and os.path.exists(path):
                    return path
        template_name = "office_basic.docx"
    # 界面明确传入模板名时，直接使用内置模板，不再被 config.txt 覆盖
    local_tpl = os.path.join(base_dir, "templates", template_name)
    ...
```

规则变成一句话：**界面传了模板名，就用内置模板；没传，才查 `config.txt`；再兜底 `office_basic.docx`。**

重新执行 `build.bat` 打包 `wenjiang.exe`，本次耗时 **40 秒**（依赖已缓存，未触发全量重建）。

### 验证

在界面分别切换两个模板：选「标准办公（白底）」输出白底，选「仿 AI 深色护眼」输出深炭灰 `#1E1F20`，下拉框与结果一致。

## 三、配套文件与线上分发收尾

代码修完，分发侧同步收尾：

- **说明书更新**：把「打包配套文件」里的 v1.61 说明书换成 `文匠wenjiang_markdown_v1.62_win10+ 使用说明书.docx`，补齐 v1.62 全部新功能与深色模板的打印提示，并复制到 `dist\main.dist\`。
- **版本接口更新**：把重新打包上传后的蓝奏云链接写入 `wenjiang-version.json` 并推送到仓库（commit `6b7faf5`）。当前线上接口 `https://wojingfang.cn/wenjiang-version.json` 返回 HTTP 200，`version` 为 `1.62`，`mirror_url` 指向新链接，`download_url` 指向 GitHub Releases。
- **一处刻意没改**：核对了 `buy.html` 里的蓝奏云链接，它属于 FileBeam，不是文匠，因此没有误改。

## 四、两个 Bug 的共性：打包期与运行期的边界

把这两次修复放在一起看，有一个共同的教训：

1. **隐式依赖要在打包前显式化**。开发机上「能 import」不等于打包器「能扫到」。把 `from docx import Document` 从函数内提到模块顶部，既让 Nuitka 看见，也让依赖清单更诚实。
2. **配置优先级要有清晰层级**。界面显式选择、本地配置文件、默认值，三者必须排序；把配置文件设成无条件最高优先级，会让用户的选择失效，而且很难从现象反推。
3. **打包产物要单独验一遍**。这两个问题都只在打包后的 `wenjiang.exe` 上出现，开发环境测不出来。发版前的检查清单里应当有「打包后实测」这一项，尤其是涉及模板资源、外部依赖的功能。

## 参数速查表

| 项目 | 参数 |
|---|---|
| 打包工具 | Nuitka（`python -m nuitka main.py --standalone`） |
| 构建环境 | `conda activate dev`，Python 3.12 |
| 关键插件 | `--enable-plugin=pyqt5 --mingw64 --lto=no --windows-disable-console` |
| 模板资源 | `--include-data-dir=templates=templates`（23 个内置模板） |
| 输出 | `--output-filename=wenjiang.exe`，目录 `dist\main.dist` |
| 版本标识 | `--windows-file-version=1.62.0.0`、`--windows-product-version=1.62.0.0` |
| 修复依赖 | python-docx `1.2.0`、lxml `6.2.1` |
| 首次打包耗时 | 3 分 28 秒（打入 docx 与模板资源） |
| 二次打包耗时 | 40 秒（仅改代码逻辑） |
| 深色背景色值 | `#1E1F20` |
| 版本接口 | `https://wojingfang.cn/wenjiang-version.json` |
| 备用下载 | `https://wwamg.lanzn.com/iOY9B4kep5rg`（密码 `2bw3`） |
| 接口提交 | `6b7faf5` |

## 边界与可信度声明

- 文中代码逻辑、导入位置、打包参数均来自 `F:/MyProject/md2word-pro` 下的 `converter.py` 与 `build.bat`，逐条对应源码，未虚构实现。
- 依赖版本、模板数量、打包耗时、链接与提交哈希来自本机实测与分发记录，不是估算。
- 深色模板的打印限制仍然成立：Word 默认不打印页面背景色，导出带底色 PDF 需勾「打印背景色和图像」。
- 未对 GUI 做端到端计时，因此不写"点击耗时""几秒完成"一类数据。
- 价格与授权口径以事实卡为准：免费试用 3 次，终身授权 ¥19.9 一次买断（非订阅），个人多设备（一个订单最多绑定 3 台电脑），微信对公 + 支付宝双通道。

## 小结

1. `No module named 'docx'` 是打包环境缺依赖 + 函数内导入不被静态扫描共同造成，解法是装包并把导入提到模块顶部；
2. 白底模板失效是 `config.txt` 优先级压过界面选择，解法是让显式选择优先、配置文件仅在未指定时兜底；
3. 两个问题都只在打包产物上暴露，说明发版前必须单独验一遍 `wenjiang.exe`；
4. 分发侧已同步：v1.62 说明书、蓝奏云新链接与版本接口全部更新，FileBeam 的链接未被误改。

---

**相关工具**：文匠 Markdown_Office 是本文对象——Windows 本地离线 Markdown 转 Word 工具，免费试用 3 次，¥19.9 一次买断，官网收银台支持微信对公与支付宝。官网 `wojingfang.cn`，产品页 `https://wojingfang.cn/tools/wenjiang`。

---

##
