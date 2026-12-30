#!/usr/bin/env python3
"""Build the AI Practitioner Laboratory static site using only the Python stdlib."""

from __future__ import annotations

import html
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape


ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
TOOLS_DIR = CONTENT_DIR / "tools"
POSTS_DIR = CONTENT_DIR / "posts"
SITE_URL = "https://wojingfang.cn"
SITE_NAME = "AI实践者"
SITE_AUTHOR = "AI实践者"
CONTACT_EMAIL = "xiaoyu12657@qq.com"
ICP_BEIAN = "鲁ICP备2025138763号"
ICP_URL = "https://beian.miit.gov.cn/"
LEGAL_NAME = "沃境坊电子商务工作室"

# 实体图节点 ID：全站复用同一对 ID，AI 才能把 17 个页面看成同一个实体
ORG_ID = f"{SITE_URL}/#organization"
PERSON_ID = f"{SITE_URL}/about#person"
LOGO_PATH = "/favicon_io/android-chrome-512x512.png"

# 页面上已有可见问答的页面，这里补 FAQPage 标记。
# 文案必须与页面正文逐字一致，改正文时同步改这里。
FAQ_BY_SLUG: dict[str, list[tuple[str, str]]] = {
    "wenjiang": [
        (
            "永久使用是真的吗？",
            "是的。授权版采用买断方式，已购买版本可以持续在对应设备上运行。V1.x 版本内的常规更新免费；未来若推出 V2.0 重大版本，老用户可享受升级优惠，但不强制升级。",
        ),
        (
            "激活码可以绑定几台电脑？",
            "一个订单最多支持绑定 3 台电脑。每台电脑凭自己的机器码生成一枚对应激活码，同一台电脑重复提交只会返回原激活码，不会额外占用名额。超过 3 台后系统会提示已达设备上限。",
        ),
        (
            "需要联网激活吗？",
            "软件内的激活验证在本地完成，不要求联网。查询激活码时使用本网站的激活中心。",
        ),
        (
            "可以自定义代码样式吗？",
            "可以。文匠使用 Word 样式模板控制代码块、行内代码与正文格式，熟悉 Word 样式的用户可以进一步调整字体、背景、边框和行距。",
        ),
        (
            "软件类产品可以退款吗？",
            "软件类产品激活后不支持退款。建议先使用 3 次免费试用，确认功能、系统和文档场景都符合需求后再购买。",
        ),
        (
            "文匠 Markdown_Office 和 iOS 上的「文匠AI」是同一个产品吗？",
            "不是。文匠 Markdown_Office 是 Windows 10/11 本地离线的 Markdown 转 Word 排版工具，¥19.9 一次买断；iOS 上的「文匠AI」是订阅制（¥28/月）的 AI 文案生成 App，二者平台、功能与收费方式均不同。",
        ),
    ],
    "filebeam": [
        (
            "FileBeam 和 filebeam.io、GitHub 上的同名项目是同一个吗？",
            "不是。本页的 FileBeam 是 AI实践者出品的 Windows 10/11 局域网文件互传工具，手机端免装 App、扫码直连，免费版单文件 20MB、Pro 版 19.9 元一次买断；与 filebeam.io 的浏览器加密传输服务、Google Play 与 App Store 上的同名应用，以及 GitHub 上的同名开源项目均非同一产品。",
        ),
        (
            "手机端需要安装 App 吗？",
            "不需要。同一 Wi-Fi 下用手机浏览器扫电脑端二维码即可连接，文件只在局域网内传输，不经过公网，也不需要登录账号。",
        ),
        (
            "免费版和 Pro 版有什么区别？",
            "免费基础版单文件上限 20MB（GitHub 开源 Lite 版为 10MB），可直接使用；Pro 版 19.9 元一次买断，解除单文件大小限制，并提供电脑端共享库安全锁、文件夹 ZIP 打包与一键批量接收等能力。",
        ),
    ],
    "lan-file-transfer-chunked-resume": [
        (
            "FileBeam 的分片传输会让速度变慢吗？",
            "不会。分片只增加少量元数据开销，同一时刻仍可连续发送，实际速度取决于路由器和网线/无线链路，不取决于分片机制。",
        ),
        (
            "中途关掉 FileBeam，已传的部分还在吗？",
            "在服务端临时文件里按片保留。重新连接并带上原 session_id 初始化，服务端会返回已收到的片号集合，客户端跳过这些片继续传。",
        ),
        (
            "手机热点也能用 FileBeam 吗？",
            "可以。FileBeam 会识别手机热点网段（如 172.20.10.x）并优先选路，适用出差、宿舍、无外网环境。",
        ),
        (
            "FileBeam 免费版能传大文件吗？",
            "免费版单文件上限 20MB，不限时长；超过 20MB 的大视频、大文件夹需要 Pro 终身版（19.9 元买断，无订阅）。两个版本用同一个安装包，软件内输入激活码即可解锁。",
        ),
        (
            "FileBeam 传输的数据会经过第三方服务器吗？",
            "不会。传输只在同一个局域网的两台设备间直连完成，不上传云端。",
        ),
    ],
}

# 产品页右侧预览框使用的真实界面截图
TOOL_SHOTS = {
    "wenjiang": {
        "src": "/assets/wenjiang-ui.webp",
        "alt": "文匠 Markdown_Office 主界面：机器码授权状态、Markdown 输入区与转换按钮",
        "title": "wenjiang_markdown_v1.61",
        "w": 713,
        "h": 602,
    },
    "filebeam": {
        "src": "/assets/filebeam-ui.webp",
        "alt": "FileBeam 电脑端扫码连接与手机端待发送文件列表",
        "title": "filebeam · PC + 手机端",
        "w": 1254,
        "h": 1254,
    },
}


@dataclass(slots=True)
class Document:
    source: Path
    meta: dict[str, Any]
    body: str

    @property
    def slug(self) -> str:
        return str(self.meta.get("slug") or self.source.stem)

    @property
    def title(self) -> str:
        return str(self.meta.get("title") or self.slug)


def parse_scalar(raw: str) -> Any:
    value = raw.strip()
    if not value:
        return ""
    if (value.startswith('"') and value.endswith('"')) or (
        value.startswith("'") and value.endswith("'")
    ):
        return value[1:-1]
    lowered = value.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [parse_scalar(item) for item in inner.split(",")]
    return value


BLOCK_SCALAR_MARKERS = {">", ">-", ">+", "|", "|-", "|+"}


def _dedent_block(lines: list[str]) -> list[str]:
    indents = [len(line) - len(line.lstrip(" ")) for line in lines if line.strip()]
    indent = min(indents) if indents else 0
    return [line[indent:] if line.strip() else "" for line in lines]


def _join_block_scalar(lines: list[str], marker: str) -> str:
    """还原 YAML 块标量：> 折叠为空格，| 保留换行。

    Decap CMS 会把长摘要写成 `summary: >-` 加缩进多行，
    这里按 YAML 语义拼回一个字符串。
    """
    style = marker[0]
    chomp = marker[1:2]
    cleaned = _dedent_block(lines)
    if style == "|":
        text = "\n".join(cleaned)
    else:
        parts: list[str] = []
        for line in cleaned:
            if not line.strip():
                parts.append("\n")
            elif parts and parts[-1] != "\n":
                parts[-1] = f"{parts[-1]} {line.strip()}"
            else:
                parts.append(line.strip())
        text = "".join(parts)
    text = text.rstrip("\n")
    if chomp == "+":
        text += "\n"
    return text


def parse_frontmatter(text: str, source: Path) -> Document:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.startswith("---\n"):
        raise ValueError(f"{source}: Markdown 必须包含 Frontmatter")
    try:
        _, metadata, body = normalized.split("---", 2)
    except ValueError as exc:
        raise ValueError(f"{source}: Frontmatter 未正确闭合") from exc

    result: dict[str, Any] = {}
    active_key = ""
    lines = metadata.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].rstrip()
        index += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue

        item = re.match(r"^\s*-\s+(.*)$", line)
        if item and active_key:
            if not isinstance(result.get(active_key), list):
                result[active_key] = []
            result[active_key].append(parse_scalar(item.group(1).strip()))
            continue

        if ":" not in line:
            # YAML 允许长标量续行：接到上一个非空标量后面
            if active_key and isinstance(result.get(active_key), str) and result[active_key]:
                result[active_key] = f"{result[active_key]} {line.strip()}"
                continue
            raise ValueError(f"{source}: 无法解析 Frontmatter 行: {line}")

        key, raw_value = line.split(":", 1)
        key = key.strip()
        value = raw_value.strip()
        active_key = key

        if value in BLOCK_SCALAR_MARKERS:
            block: list[str] = []
            while index < len(lines):
                candidate = lines[index]
                if candidate.strip() and not candidate[:1].isspace():
                    break
                block.append(candidate)
                index += 1
            result[key] = _join_block_scalar(block, value)
            continue

        result[key] = [] if not value else parse_scalar(value)

    return Document(source=source, meta=result, body=body.strip())


def load_documents(folder: Path) -> list[Document]:
    documents: list[Document] = []
    for source in sorted(folder.glob("*.md")):
        documents.append(parse_frontmatter(source.read_text(encoding="utf-8-sig"), source))
    return documents


def text_value(meta: dict[str, Any], key: str, default: str = "") -> str:
    value = meta.get(key, default)
    return str(value).strip() if value is not None else default


def text_list(meta: dict[str, Any], key: str) -> list[str]:
    value = meta.get(key, [])
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def bool_value(meta: dict[str, Any], key: str, default: bool = False) -> bool:
    value = meta.get(key, default)
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def heading_id(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value)
    value = re.sub(r"[`*_~\[\](){}:：,，。.!！?？/\\|]+", "", value)
    value = re.sub(r"\s+", "-", value.strip())
    return value or "section"


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
HEADING_TAGS = {1: "h2", 2: "h2", 3: "h3", 4: "h4", 5: "h5", 6: "h6"}
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
BACKSLASH_ESCAPE_RE = re.compile(
    r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])"
)
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"([^\"]*)\")?\)")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
EMPHASIS_RULES = (
    (r"\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*", r"<strong><em>\1</em></strong>"),
    (r"(?<![A-Za-z0-9_])___(?=\S)(.+?)(?<=\S)___(?![A-Za-z0-9_])", r"<strong><em>\1</em></strong>"),
    (r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>"),
    (r"(?<![A-Za-z0-9_])__(?=\S)(.+?)(?<=\S)__(?![A-Za-z0-9_])", r"<strong>\1</strong>"),
    (r"(?<!\*)\*(?=\S)([^*]+?)(?<=\S)\*(?!\*)", r"<em>\1</em>"),
    (r"(?<![A-Za-z0-9_])_(?=\S)(.+?)(?<=\S)_(?![A-Za-z0-9_])", r"<em>\1</em>"),
)


def match_heading(line: str) -> tuple[int, str] | None:
    match = HEADING_RE.match(line.strip())
    if not match:
        return None
    title = re.sub(r"\s+#+\s*$", "", match.group(2)).strip()
    if not title:
        return None
    return len(match.group(1)), title


def apply_emphasis(text: str) -> str:
    for pattern, replacement in EMPHASIS_RULES:
        text = re.sub(pattern, replacement, text, flags=re.S)
    return text


def inline_markdown(value: str) -> str:
    tokens: list[str] = []

    def stash(rendered_html: str) -> str:
        tokens.append(rendered_html)
        return f"\x00{len(tokens) - 1}\x00"

    def restore(text: str) -> str:
        # 链接标签等 token 内部可能还嵌着行内代码 token，需要逐层还原
        for _ in range(len(tokens) + 1):
            updated = re.sub(
                r"\x00(\d+)\x00",
                lambda match: tokens[int(match.group(1))],
                text,
            )
            if updated == text:
                break
            text = updated
        return text

    def attr(item: str) -> str:
        # 文本已经过 html.escape，这里只需补上属性值里的引号转义，避免 & 被二次转义
        return item.replace('"', "&quot;")

    def code_span(match: re.Match[str]) -> str:
        content = match.group(2).replace("\n", " ")
        if len(content) >= 2 and content.startswith(" ") and content.endswith(" ") and content.strip():
            content = content[1:-1]
        return stash(f"<code>{html.escape(content, quote=False)}</code>")

    def image(match: re.Match[str]) -> str:
        alt = match.group(1)
        src = match.group(2)
        title = match.group(3) or alt
        return stash(
            f'<img src="{attr(src)}" alt="{attr(alt)}" title="{attr(title)}" loading="lazy">'
        )

    def link(match: re.Match[str]) -> str:
        label = apply_emphasis(match.group(1))
        url = match.group(2)
        external = url.startswith(("http://", "https://"))
        extra = ' target="_blank" rel="noopener noreferrer"' if external else ""
        return stash(f'<a href="{attr(url)}"{extra}>{label}</a>')

    # 先抽出行内代码和反斜杠转义，避免里面的 * _ 被后续强调规则误处理
    rendered = INLINE_CODE_RE.sub(code_span, value)
    rendered = BACKSLASH_ESCAPE_RE.sub(
        lambda match: stash(html.escape(match.group(1), quote=False)), rendered
    )
    rendered = html.escape(rendered, quote=False)

    rendered = IMAGE_RE.sub(image, rendered)
    rendered = LINK_RE.sub(link, rendered)
    rendered = apply_emphasis(rendered)
    return restore(rendered)


def split_table_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|") and not text.endswith("\\|"):
        text = text[:-1]

    cells: list[str] = []
    buffer: list[str] = []
    index = 0
    code_ticks = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and index + 1 < len(text) and text[index + 1] == "|" and not code_ticks:
            buffer.append("|")
            index += 2
            continue
        if char == "`":
            end = index
            while end < len(text) and text[end] == "`":
                end += 1
            run = end - index
            if not code_ticks:
                code_ticks = run
            elif run == code_ticks:
                code_ticks = 0
            buffer.append(text[index:end])
            index = end
            continue
        if char == "|" and not code_ticks:
            cells.append("".join(buffer).strip())
            buffer = []
            index += 1
            continue
        buffer.append(char)
        index += 1
    cells.append("".join(buffer).strip())
    return cells


def is_table_separator(line: str) -> bool:
    text = line.strip()
    if "|" not in text or "-" not in text:
        return False
    cells = split_table_row(text)
    return bool(cells) and all(re.fullmatch(r":?-+:?", cell) for cell in cells)


def is_table_start(lines: list[str], index: int) -> bool:
    if index + 1 >= len(lines):
        return False
    header = lines[index].strip()
    if "|" not in header or header.startswith(">") or match_heading(header):
        return False
    return is_table_separator(lines[index + 1])


def render_markdown(markdown_text: str) -> str:
    lines = markdown_text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    result: list[str] = []
    index = 0

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped:
            index += 1
            continue

        if stripped.startswith("```"):
            language = stripped[3:].strip()
            index += 1
            code_lines: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code_lines.append(lines[index])
                index += 1
            index += 1
            language_class = f' class="language-{html.escape(language, quote=True)}"' if language else ""
            code = html.escape("\n".join(code_lines))
            result.append(f"<pre><code{language_class}>{code}</code></pre>")
            continue

        if stripped.startswith("<") and not stripped.startswith("<http"):
            html_lines: list[str] = []
            while index < len(lines) and lines[index].strip():
                html_lines.append(lines[index])
                index += 1
            result.append("\n".join(html_lines))
            continue

        heading = match_heading(stripped)
        if heading:
            level, title = heading
            tag = HEADING_TAGS[level]
            result.append(f'<{tag} id="{heading_id(title)}">{inline_markdown(title)}</{tag}>')
            index += 1
            continue

        if re.fullmatch(r"-{3,}|\*{3,}", stripped):
            result.append("<hr>")
            index += 1
            continue

        if is_table_start(lines, index):
            headers = split_table_row(stripped)
            column_count = len(headers)
            index += 2
            rows: list[list[str]] = []
            while index < len(lines):
                row_line = lines[index].strip()
                if not row_line or "|" not in row_line or match_heading(row_line):
                    break
                cells = split_table_row(row_line)
                cells = cells[:column_count] + [""] * max(0, column_count - len(cells))
                rows.append(cells)
                index += 1
            table = ['<div class="table-scroll"><table>', "<thead><tr>"]
            table.extend(f"<th>{inline_markdown(cell)}</th>" for cell in headers)
            table.append("</tr></thead><tbody>")
            for row in rows:
                table.append("<tr>")
                table.extend(f"<td>{inline_markdown(cell)}</td>" for cell in row)
                table.append("</tr>")
            table.append("</tbody></table></div>")
            result.append("".join(table))
            continue

        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while index < len(lines) and lines[index].strip().startswith(">"):
                quote_lines.append(lines[index].strip()[1:].strip())
                index += 1
            result.append(f"<blockquote><p>{inline_markdown(' '.join(quote_lines))}</p></blockquote>")
            continue

        unordered = re.match(r"^[-*+]\s+(.+)$", stripped)
        ordered = re.match(r"^\d+[.)]\s+(.+)$", stripped)
        if unordered or ordered:
            ordered_list = bool(ordered)
            tag = "ol" if ordered_list else "ul"
            items: list[str] = []
            pattern = r"^\d+[.)]\s+(.+)$" if ordered_list else r"^[-*+]\s+(.+)$"
            while index < len(lines):
                candidate = re.match(pattern, lines[index].strip())
                if not candidate:
                    break
                items.append(f"<li>{inline_markdown(candidate.group(1))}</li>")
                index += 1
            result.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue

        paragraph_lines = [stripped]
        index += 1
        while index < len(lines):
            candidate = lines[index].strip()
            if not candidate:
                break
            if (
                match_heading(candidate)
                or candidate.startswith(("```", ">", "<"))
                or is_table_start(lines, index)
                or re.match(r"^[-*+]\s+", candidate)
                or re.match(r"^\d+[.)]\s+", candidate)
            ):
                break
            paragraph_lines.append(candidate)
            index += 1
        result.append(f"<p>{inline_markdown(' '.join(paragraph_lines))}</p>")

    return "\n".join(result)


def canonical_for(route: str) -> str:
    """把内部路由转换为规范 URL：公开页统一去掉 .html 后缀。

    - "" / "index.html"        -> https://wojingfang.cn/
    - "tools/index.html"       -> https://wojingfang.cn/tools/
    - "tools/filebeam.html"    -> https://wojingfang.cn/tools/filebeam
    """
    route = route.lstrip("/")
    if route in {"", "index.html"}:
        return f"{SITE_URL}/"
    if route.endswith("/index.html"):
        route = route[: -len("index.html")]
    elif route.endswith(".html"):
        route = route[: -len(".html")]
    return f"{SITE_URL}/{route}"


def absolute_asset(path: str) -> str:
    if path.startswith(("http://", "https://")):
        return path
    return f"{SITE_URL}/{path.lstrip('/')}"


def organization_schema() -> dict[str, Any]:
    """全站唯一的组织实体节点。所有页面复用同一个 @id，AI 才认得出是同一家公司。"""
    return {
        "@type": "Organization",
        "@id": ORG_ID,
        "name": SITE_NAME,
        "alternateName": ["AI 实践者", LEGAL_NAME],
        "legalName": LEGAL_NAME,
        "url": f"{SITE_URL}/",
        "logo": {"@type": "ImageObject", "url": absolute_asset(LOGO_PATH)},
        "email": CONTACT_EMAIL,
        "description": (
            "专注隐私优先、纯本地离线运行的 Windows 效率软件矩阵，"
            "代表产品为 FileBeam（局域网文件互传）与文匠 Markdown_Office（离线 Markdown 转 Word）。"
        ),
        "brand": [
            {"@type": "Brand", "name": "FileBeam"},
            {"@type": "Brand", "name": "文匠 Markdown_Office"},
        ],
        "identifier": {
            "@type": "PropertyValue",
            "propertyID": "ICP备案号",
            "value": ICP_BEIAN,
        },
        "sameAs": [
            "https://github.com/Amerstrong/FileBeam_Lite",
            "https://github.com/Amerstrong/wenjiang-markdown",
        ],
    }


def person_schema() -> dict[str, Any]:
    return {
        "@type": "Person",
        "@id": PERSON_ID,
        "name": SITE_AUTHOR,
        "jobTitle": "独立开发者",
        "url": f"{SITE_URL}/about",
        "email": CONTACT_EMAIL,
        "knowsAbout": [
            "本地离线AI",
            "跨设备效率工具",
            "Markdown转Word",
            "局域网文件传输",
            "Jetson",
            "树莓派",
            "自动化脚本",
        ],
        "worksFor": {"@id": ORG_ID},
    }


def breadcrumb_schema(route: str, leaf: str | None = None) -> dict[str, Any] | None:
    clean = route.strip("/")
    if not clean or clean == "index.html":
        return None
    items: list[tuple[str, str]] = [("首页", f"{SITE_URL}/")]
    segments = clean.split("/")
    if len(segments) > 1:
        if segments[0] == "tools":
            items.append(("工具库", f"{SITE_URL}/tools/"))
        elif segments[0] == "posts":
            items.append(("技术专栏", f"{SITE_URL}/posts/"))
    label = leaf or segments[-1].removesuffix(".html")
    items.append((label, canonical_for(clean)))
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": index + 1, "name": name, "item": url}
            for index, (name, url) in enumerate(items)
        ],
    }


def faq_schema(route: str) -> dict[str, Any] | None:
    slug = route.strip("/").split("/")[-1].removesuffix(".html")
    entries = FAQ_BY_SLUG.get(slug)
    if not entries:
        return None
    return {
        "@type": "FAQPage",
        "@id": f"{canonical_for(route)}#faq",
        "mainEntity": [
            {
                "@type": "Question",
                "name": question,
                "acceptedAnswer": {"@type": "Answer", "text": answer},
            }
            for question, answer in entries
        ],
    }


def brand_mark() -> str:
    return """
<svg viewBox="0 0 32 32" aria-hidden="true">
  <path d="M7 9.5 16 4l9 5.5v10L16 25l-9-5.5z" fill="none" stroke="white" stroke-width="1.8"/>
  <circle cx="16" cy="14.5" r="3.2" fill="#ff8a62"/>
  <path d="M10.5 19.2 16 22l5.5-2.8M16 17.7V22" fill="none" stroke="white" stroke-width="1.6" stroke-linecap="round"/>
</svg>""".strip()


def header_html(active: str) -> str:
    links = [
        ("home", "/", "首页"),
        ("wenjiang", "/tools/wenjiang", "文匠 Markdown"),
        ("filebeam", "/tools/filebeam", "FileBeam Pro"),
        ("activate", "/activate", "自助激活"),
        ("posts", "/posts/", "技术博客"),
    ]
    items = "\n".join(
        f'<a href="{href}"{" aria-current=\"page\"" if key == active else ""}>{label}</a>'
        for key, href, label in links
    )
    return f"""
<a class="skip-link" href="#main">跳到正文</a>
<header class="site-header">
  <div class="nav-shell">
    <a class="brand" href="/" aria-label="{SITE_NAME}首页">
      <span class="brand-mark">{brand_mark()}</span>
      <span class="brand-copy"><strong>AI实践者</strong><small>AI PRACTITIONER</small></span>
    </a>
    <nav class="site-nav" aria-label="主导航">
      {items}
    </nav>
  </div>
</header>
"""


def footer_html() -> str:
    return f"""
<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-brand">
      <a class="brand" href="/">
        <span class="brand-mark">{brand_mark()}</span>
        <span class="brand-copy"><strong>AI实践者</strong><small>LOCAL · EDGE · OPEN</small></span>
      </a>
      <p>记录本地离线 AI、跨设备工具、边缘硬件与自动化脚本的实战过程。</p>
    </div>
    <div class="footer-links">
      <strong>探索</strong>
      <a href="/tools/">工具库</a>
      <a href="/posts/">技术专栏</a>
      <a href="/about">关于AI实践者</a>
      <a href="/buy">购买授权</a>
    </div>
    <div class="footer-links">
      <strong>索引与联系</strong>
      <a href="/support">技术支持</a>
      <a href="/privacy">隐私政策</a>
      <a href="/terms">服务条款</a>
      <a href="/sitemap.xml">Sitemap</a>
      <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>
    </div>
  </div>
  <div class="footer-copy">© 2026 {SITE_NAME} · 本站使用无 CDN 的静态 HTML 构建 · woJingFang.cn</div>
  <div class="footer-copy">
    <span>版权主体：{LEGAL_NAME}</span>
    <a href="{ICP_URL}" target="_blank" rel="nofollow noopener">{ICP_BEIAN}</a>
    <span>售后邮箱：{CONTACT_EMAIL}</span>
    <a href="/admin/" rel="nofollow noopener">管理员入口</a>
  </div>
</footer>
"""


def build_qr_asset() -> str:
    """把 lib/qrcode.mjs 转成浏览器可直接加载的经典脚本（暴露 window.FBQr）。"""
    source = (ROOT / "lib" / "qrcode.mjs").read_text(encoding="utf-8").replace("\r\n", "\n")
    body = re.sub(r"^export\s+", "", source, flags=re.MULTILINE)
    return (
        "/* 由 build.py 自动生成，请勿直接修改；源码见 lib/qrcode.mjs */\n"
        "(function(){\n"
        f"{body}\n"
        "window.FBQr = { createQrMatrix: createQrMatrix, renderQrSvg: renderQrSvg };\n"
        "})();\n"
    )


def page_html(
    *,
    route: str,
    title: str,
    description: str,
    keywords: str,
    content: str,
    active: str,
    schema: dict[str, Any],
    image: str = "/favicon_io/android-chrome-512x512.png",
    page_type: str = "website",
    crumb_title: str | None = None,
) -> str:
    canonical = canonical_for(route)
    styles = (ROOT / "site.css").read_text(encoding="utf-8")
    # 每页统一挂「组织 + 作者」实体，再叠加本页自己的节点（产品/文章/面包屑/问答）。
    # 用 @graph 而不是多条 script，AI 解析时能直接看到节点之间的引用关系。
    nodes: list[dict[str, Any]] = [organization_schema(), person_schema()]
    for extra in (schema, breadcrumb_schema(route, crumb_title), faq_schema(route)):
        if not extra:
            continue
        nodes.append({key: value for key, value in extra.items() if key != "@context"})
    schema_json = json.dumps(
        {"@context": "https://schema.org", "@graph": nodes},
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    og_image = absolute_asset(image)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description, quote=True)}">
  <meta name="keywords" content="{html.escape(keywords, quote=True)}">
  <meta name="author" content="{SITE_AUTHOR}">
  <meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1">
  <link rel="canonical" href="{canonical}">
  <link rel="icon" type="image/png" sizes="32x32" href="/favicon_io/favicon-32x32.png">
  <link rel="icon" type="image/png" sizes="16x16" href="/favicon_io/favicon-16x16.png">
  <link rel="apple-touch-icon" sizes="180x180" href="/favicon_io/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <meta name="theme-color" content="#0d6b55">
  <meta property="og:locale" content="zh_CN">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:type" content="{page_type}">
  <meta property="og:title" content="{html.escape(title, quote=True)}">
  <meta property="og:description" content="{html.escape(description, quote=True)}">
  <meta property="og:url" content="{canonical}">
  <meta property="og:image" content="{og_image}">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title, quote=True)}">
  <meta name="twitter:description" content="{html.escape(description, quote=True)}">
  <meta name="twitter:image" content="{og_image}">
  <script type="application/ld+json">{schema_json}</script>
  <script src="/assets/qr.js" defer></script>
  <style>
{styles}
  </style>
</head>
<body>
{header_html(active)}
<main id="main">
{content}
</main>
{footer_html()}
</body>
</html>
"""


def tag_html(label: str, warm: bool = False) -> str:
    class_name = "tag warm" if warm else "tag"
    return f'<span class="{class_name}">{html.escape(label)}</span>'


def tool_cover(tool: Document, large: bool = False) -> str:
    cover = text_value(tool.meta, "cover")
    alt = text_value(tool.meta, "cover_alt", text_value(tool.meta, "name", tool.title))
    if cover:
        return (
            f'<div class="tool-cover"><span class="cover-badge">'
            f'{html.escape(text_value(tool.meta, "category", "工具"))}</span>'
            f'<img src="{html.escape(cover, quote=True)}" alt="{html.escape(alt, quote=True)}"'
            f' loading="{"eager" if large else "lazy"}"></div>'
        )
    return f"""
<div class="tool-cover cover-filebeam">
  <span class="cover-badge">LOCAL TRANSFER</span>
  <div class="signal-map" aria-label="电脑与手机在同一局域网内直接互传文件">
    <div class="signal-device"><strong>PC</strong>浏览器上传</div>
    <div class="signal-link">⇄</div>
    <div class="signal-device"><strong>PHONE</strong>扫码即用</div>
  </div>
</div>""".strip()


def tool_card(tool: Document) -> str:
    tags = text_list(tool.meta, "features")[:2]
    return f"""
<article class="tool-card">
  {tool_cover(tool)}
  <div class="tool-body">
    <div class="tag-row">
      {''.join(tag_html(item) for item in tags)}
      {tag_html(text_value(tool.meta, "price_label", "查看详情"), warm=True)}
    </div>
    <h3><a href="/tools/{tool.slug}">{html.escape(text_value(tool.meta, "name", tool.title))}</a></h3>
    <p>{html.escape(text_value(tool.meta, "summary"))}</p>
    <div class="tool-meta">
      <span>{html.escape(text_value(tool.meta, "platform", "跨平台"))}</span>
      <a href="/tools/{tool.slug}">查看详情 →</a>
    </div>
  </div>
</article>"""


def post_date(post: Document) -> str:
    return text_value(post.meta, "date", "2026-01-01")


def post_row(post: Document) -> str:
    category = text_value(post.meta, "category", "技术专栏")
    date = post_date(post)
    return f"""
<a class="post-row" href="/posts/{post.slug}">
  <time class="post-row-date" datetime="{html.escape(date)}">{html.escape(date)}</time>
  <span class="post-row-main">
    <strong>{html.escape(post.title)}</strong>
    <em>{html.escape(text_value(post.meta, "summary"))}</em>
  </span>
  <span class="post-row-tag">{html.escape(category)}</span>
  <span class="post-row-arrow" aria-hidden="true">→</span>
</a>""".strip()


def post_card(post: Document) -> str:
    """列表卡片：左元信息栏（日期 + 栏目）+ 右正文栏（标题 + 摘要），最右为阅读入口。"""
    category = text_value(post.meta, "category", "技术专栏")
    date = post_date(post)
    slug = post.slug
    return f"""
<article class="post-card">
  <div class="post-meta">
    <time class="post-meta-date" datetime="{html.escape(date)}">{html.escape(date)}</time>
    <span class="post-meta-cat">{html.escape(category)}</span>
  </div>
  <div class="post-main">
    <h3><a href="/posts/{slug}">{html.escape(post.title)}</a></h3>
    <p>{html.escape(text_value(post.meta, "summary"))}</p>
  </div>
  <a class="post-more" href="/posts/{slug}" aria-label="阅读全文：{html.escape(post.title)}">阅读全文 <span aria-hidden="true">→</span></a>
</article>""".strip()


def build_home(tools: list[Document], posts: list[Document]) -> str:
    featured_tools = [tool for tool in tools if bool_value(tool.meta, "featured", True)][:3]
    latest_posts = sorted(posts, key=post_date, reverse=True)[:3]
    content = f"""
<div class="page-shell">
  <section class="hero-clean" aria-labelledby="home-title">
    <div class="hero-clean-grid">
      <!-- 左侧：价值主张与核心动作 -->
      <div class="hero-content">
        <div class="hero-badge">
          <span class="pulse-dot"></span>
          <span>LOCAL-FIRST · 买断制 · 无订阅</span>
        </div>
        
        <h1 id="home-title">用实用工具<br>解决真实生活中的小麻烦</h1>
        
        <p class="hero-desc">
          两款 Windows 本地效率工具：文匠把 AI 内容稳定转成 Word，FileBeam 让手机与电脑在同一局域网内直接互传文件。<br>
          一次购买，永久使用，付款后在线自助获取激活码。
        </p>

        <div class="hero-buttons">
          <a class="button accent" href="#products">
            探索效率工具 <span aria-hidden="true">→</span>
          </a>
          <a class="button outline" href="/activate">
            订单自助激活
          </a>
        </div>

        <!-- 提炼后的特征卡片：扁平精致化 -->
        <div class="feature-strip">
          <div class="feature-item">
            <span class="feature-tag">LOCAL</span>
            <span class="feature-label">离线运行，数据本机</span>
          </div>
          <div class="feature-sep"></div>
          <div class="feature-item">
            <span class="feature-tag">EDGE</span>
            <span class="feature-label">Jetson / 树莓派实验</span>
          </div>
          <div class="feature-sep"></div>
          <div class="feature-item">
            <span class="feature-tag">OPEN</span>
            <span class="feature-label">免费开源，踩坑记录</span>
          </div>
        </div>
      </div>

      <!-- 右侧：高质感极客终端 -->
      <div class="hero-visual">
        <div class="terminal-card">
          <div class="terminal-header">
            <div class="terminal-controls">
              <span class="dot close"></span>
              <span class="dot min"></span>
              <span class="dot max"></span>
            </div>
            <span class="terminal-name">explorer_lab.log</span>
            <span class="status-indicator">ONLINE</span>
          </div>
          
          <div class="terminal-content">
            <p class="cmd-line"><span class="cmd-prompt">$</span> run pipeline --real-problem</p>
            
            <div class="step-list">
              <div class="step-item"><span class="check">✓</span> 锁定高频繁琐需求</div>
              <div class="step-item"><span class="check">✓</span> 优先本地单机与隐私保护</div>
              <div class="step-item"><span class="check">✓</span> 封装为开箱即用工具</div>
              <div class="step-item"><span class="check">✓</span> 完整记录踩坑与发布过程</div>
            </div>

            <div class="terminal-flow">
              <div class="flow-node">
                <span class="node-title">IDEA</span>
                <span class="node-sub">真实痛点</span>
              </div>
              <div class="flow-arrow">
                <svg width="24" height="12" viewBox="0 0 24 12" fill="none">
                  <path d="M0 6H20M20 6L15 1M20 6L15 11" stroke="currentColor" stroke-width="1.8"/>
                </svg>
              </div>
              <div class="flow-node active">
                <span class="node-title">TOOL</span>
                <span class="node-sub">落地软件</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <section class="section" id="products" aria-labelledby="products-title">
    <div class="section-head">
      <div><span class="section-kicker">PRODUCTS</span><h2 id="products-title">两款买断制效率工具</h2></div>
      <p>本地运行，无需注册账号，付款后在线自助获取激活码。</p>
    </div>
    <div class="product-grid">
      <article class="product-card">
        <figure class="product-shot">
          <img src="/assets/wenjiang-ui.webp" alt="文匠 Markdown_Office 软件界面" width="713" height="602" loading="lazy" decoding="async">
        </figure>
        <span class="product-badge">Windows · 离线运行</span>
        <h3>文匠 Markdown_Office</h3>
        <p>把 ChatGPT、DeepSeek 等模型输出的 Markdown 转成排版完整的 Word，标题、表格、代码块结构不塌陷。</p>
        <ul class="product-points">
          <li>完全本地转换，文档不上传</li>
          <li>代码块等宽字体与底色稳定保留</li>
          <li>一次购买最多绑定 3 台电脑</li>
        </ul>
        <div class="product-foot">
          <span class="product-price">¥19.90 <small>买断</small></span>
          <a class="button accent small" href="/tools/wenjiang">查看详情 →</a>
        </div>
      </article>
      <article class="product-card">
        <figure class="product-shot">
          <img src="/assets/filebeam-ui.webp" alt="FileBeam 电脑端与手机端界面" width="1254" height="1254" loading="lazy" decoding="async">
        </figure>
        <span class="product-badge">Windows · 局域网</span>
        <h3>FileBeam Pro</h3>
        <p>手机与电脑连同一个 Wi-Fi，扫码即可互传文件，不经过云端服务器，大文件也能稳定跑满局域网带宽。</p>
        <ul class="product-points">
          <li>点对点直连，文件不经第三方服务器</li>
          <li>支持大文件、ZIP 打包与共享库</li>
          <li>一次购买永久授权</li>
        </ul>
        <div class="product-foot">
          <span class="product-price">¥19.90 <small>买断</small></span>
          <a class="button accent small" href="/tools/filebeam">查看详情 →</a>
        </div>
      </article>
    </div>
    <div class="bundle-banner">
      <div class="bundle-copy">
        <strong>双子星组合包</strong>
        <span>FileBeam Pro + 文匠 Markdown_Office，两套授权一起拿</span>
      </div>
      <div class="bundle-side">
        <span class="bundle-price">¥29.80 <small>立省 ¥10</small></span>
        <a class="button accent small" href="/tools/filebeam#checkout">立即购买 →</a>
      </div>
    </div>
  </section>

  <section class="section" id="patches" aria-labelledby="patches-title">
    <div class="section-head">
      <div><span class="section-kicker">UPDATES &amp; PATCHES</span><h2 id="patches-title">老用户升级补丁下载</h2></div>
      <a class="button outline small" href="/tools/">查看全部工具</a>
    </div>
    <div class="product-grid">
      <article class="product-card">
        <span class="product-badge">v1.63 · 升级补丁</span>
        <h3>文匠 Markdown_Office 升级包</h3>
        <p>已安装旧版本的老用户可直接下载补丁包覆盖升级（约 4.6 MB），保留原有激活状态与模板设置。国内访问 GitHub 受限时请使用蓝奏云备用链接（提取码：<code>dbvh</code>）。</p>
        <div class="product-foot">
          <span class="product-price"><small>WenjiangPro_v1.63_patch.zip</small></span>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <a class="button outline small" href="https://github.com/Amerstrong/wenjiang-markdown/releases/download/v1.63/WenjiangPro_v1.63_patch.zip" target="_blank" rel="noopener noreferrer">GitHub 下载</a>
            <a class="button accent small" href="https://wwamg.lanzn.com/iVqmc4l5id1i" target="_blank" rel="noopener noreferrer">蓝奏云下载 →</a>
          </div>
        </div>
      </article>
      <article class="product-card">
        <span class="product-badge">v1.1.1 · 完整升级包</span>
        <h3>文传 FileBeam Pro 升级包</h3>
        <p>本版含核心程序改动（20MB 上限、批量下载引擎与 ZIP64），请下载完整包覆盖旧目录即可完成升级。</p>
        <div class="product-foot">
          <span class="product-price"><small>FileBeam_Pro_1.1.1_win64.zip</small></span>
          <a class="button outline small" href="https://raw.githubusercontent.com/Amerstrong/filebeam-updates/main/FileBeam_Pro_1.1.1_win64.zip" target="_blank" rel="noopener noreferrer">下载升级包 →</a>
        </div>
      </article>
    </div>
  </section>

  <section class="section" aria-labelledby="flow-title">
    <div class="section-head">
      <div><span class="section-kicker">HOW IT WORKS</span><h2 id="flow-title">付款到激活，三步完成</h2></div>
      <a class="button outline small" href="/activate">前往自助激活</a>
    </div>
    <ol class="flow-steps">
      <li class="flow-step">
        <span class="flow-num">01</span>
        <h3>在线下单</h3>
        <p>在产品页选择支付宝或微信扫码付款，无需注册账号，也不用填写任何个人资料。</p>
      </li>
      <li class="flow-step">
        <span class="flow-num">02</span>
        <h3>复制机器码</h3>
        <p>打开软件激活窗口，软件会显示本机机器码，点击复制即可。</p>
      </li>
      <li class="flow-step">
        <span class="flow-num">03</span>
        <h3>自助生成激活码</h3>
        <p>把订单号与机器码填进自助激活页，立即拿到激活码。同一订单最多绑定 3 台电脑。</p>
      </li>
    </ol>
  </section>

  <section class="section" aria-labelledby="posts-title">
    <div class="section-head">
      <div><span class="section-kicker">FIELD NOTES</span><h2 id="posts-title">技术专栏 · 实战踩坑记录</h2></div>
      <a class="button outline small" href="/posts/">查看全部文章</a>
    </div>
    <div class="post-list">{''.join(post_row(post) for post in latest_posts)}</div>
  </section>

  <section class="section" id="about">
    <div class="home-band">
      <div class="home-band-grid">
        <div>
          <h2>一个持续做工具、记过程的 AI 实践者</h2>
          <p>关注本地优先、数据可控和真正能省时间的软件。这里不只展示成品，也记录需求判断、工程取舍、失败路径与可复现的解决方法。</p>
        </div>
        <a class="button light" href="/about">关于AI实践者 →</a>
      </div>
    </div>
  </section>
</div>"""
    schema = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "alternateName": "AI 实践者",
        "url": f"{SITE_URL}/",
        "description": "AI实践者（wojingfang.cn）专注本地离线、一次买断的 Windows 效率工具：文匠 Markdown_Office（Markdown 转 Word，非「文匠AI」）与 FileBeam（局域网文件互传，非 filebeam.io）。",
        "inLanguage": "zh-CN",
        "publisher": {"@id": ORG_ID},
    }
    return page_html(
        route="",
        title="AI实践者｜AI与实用工具解决真实生活中的小麻烦",
        description="AI实践者（wojingfang.cn）专注本地离线、一次买断的 Windows 效率工具：文匠 Markdown_Office（Markdown 转 Word，非「文匠AI」）与 FileBeam（局域网文件互传，非 filebeam.io）。",
        keywords="AI实践者,本地离线AI,FileBeam,文匠,Wenjiang,Jetson,树莓派,跨设备文件传输,Markdown转Word,自动化脚本,免费开源工具",
        content=content,
        active="home",
        schema=schema,
    )


def build_tools_index(tools: list[Document]) -> str:
    cards = "".join(tool_card(tool) for tool in tools)
    content = f"""
<div class="page-shell">
  <header class="page-heading">
    <span class="section-kicker">TOOL LIBRARY</span>
    <h1>工具库：每一个工具都来自具体麻烦</h1>
    <p>这里的软件优先本地运行、低依赖、可解释。免费开源工具直接下载；需要授权维护的商业工具会清楚标注试用、价格与激活方式。</p>
  </header>
  <section class="section" aria-labelledby="choose-title">
    <div class="section-head">
      <div><span class="section-kicker">WHICH ONE</span><h2 id="choose-title">FileBeam 还是文匠？先看你要解决什么问题</h2></div>
    </div>
    <div class="answer-box">
      <strong>一句话结论</strong>
      <p>要在手机和电脑之间搬文件，选 <a href="/tools/filebeam">FileBeam</a>；要把 AI 写好的内容变成能交出去的 Word，选 <a href="/tools/wenjiang">文匠 Markdown_Office</a>。两者解决的不是同一个问题，很多人两个都装——双子星捆绑包 ¥29.8，比分两次买省 ¥10。</p>
    </div>
    <div class="table-scroll">
      <table class="compare-table">
        <thead><tr><th>你的情况</th><th>选哪个</th><th>为什么</th></tr></thead>
        <tbody>
          <tr><td>手机相册、视频要传到电脑，不想给手机装 App</td><td>FileBeam</td><td>手机扫码即传，原画质不压缩，不走云端也不占手机流量</td></tr>
          <tr><td>出差、宿舍、涉密内网，没有外网可用</td><td>FileBeam</td><td>纯局域网直连，断外网也能传；手机热点网段会自动识别选路</td></tr>
          <tr><td>传到一半手机锁屏，不想从头再传</td><td>FileBeam</td><td>512KB 分片 + 会话恢复，500MB 视频断在第 999 片只重传半兆</td></tr>
          <tr><td>论文、报告、书稿需要 Word 目录和代码块</td><td>文匠</td><td>转出的是 Word 原生目录控件，点「更新目录」生成带页码大纲</td></tr>
          <tr><td>常把 ChatGPT / DeepSeek / Kimi 的内容贴进 Word 再重排</td><td>文匠</td><td>保留标题层级、列表、表格与代码块样式，不用手工重排</td></tr>
          <tr><td>两个需求都有</td><td>双子星捆绑包</td><td>¥29.8 拿到两套独立终身授权，激活码分别下发</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <section class="section" aria-labelledby="compare-title">
    <div class="section-head">
      <div><span class="section-kicker">SIDE BY SIDE</span><h2 id="compare-title">两款软件的关键参数对比</h2></div>
    </div>
    <div class="table-scroll">
      <table class="compare-table">
        <thead><tr><th>维度</th><th>FileBeam</th><th>文匠 Markdown_Office</th></tr></thead>
        <tbody>
          <tr><td>解决什么问题</td><td>手机与电脑之间传文件，不经云端</td><td>把 AI 生成的 Markdown 转成排好版的 Word</td></tr>
          <tr><td>运行平台</td><td>Windows 10/11 + iOS / Android / 鸿蒙手机</td><td>Windows 10 / 11</td></tr>
          <tr><td>手机端要不要装 App</td><td>不用，浏览器或微信扫码即连，也可输 6 位 PIN</td><td>不涉及，纯电脑端工具</td></tr>
          <tr><td>免费额度</td><td>单文件 20MB 以内，不限使用时长</td><td>完整试用 3 次</td></tr>
          <tr><td>终身价格</td><td>Pro ¥19.9 一次买断</td><td>¥19.9 一次买断</td></tr>
          <tr><td>联网要求</td><td>局域网内直连；首次激活后纯离线可用</td><td>激活本地校验；转换全程不联网</td></tr>
          <tr><td>数据流向</td><td>只在本地 Wi-Fi 内网，不经第三方服务器</td><td>只在你的电脑上，文档不上传</td></tr>
          <tr><td>当前版本</td><td>v1.1.1</td><td>v1.62</td></tr>
          <tr><td>可核验的硬指标</td><td>512KB 分片、session_id 会话恢复、ZIP64 支持 4GB+ 打包</td><td>内置 pandoc 引擎中位 122.9 ms；30 个文件批量平均 121.6 ms</td></tr>
        </tbody>
      </table>
    </div>
    <p style="margin-top:14px;color:var(--ink-soft)">两款软件都是买断制，没有订阅，也不会自动续费。文件与文档全程留在你自己的设备上——这是它们共同的设计前提，也是本地优先工具和云端服务最本质的区别。</p>
  </section>

  <section class="section" aria-label="全部工具">
    <div class="tool-grid">{cards}</div>
  </section>
</div>"""
    schema = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "AI实践者工具库",
        "url": f"{SITE_URL}/tools/",
        "description": "收录FileBeam、文匠 Markdown_Office等本地优先、跨设备与效率类软件。",
        "inLanguage": "zh-CN",
        "hasPart": [
            {"@type": "SoftwareApplication", "name": text_value(tool.meta, "name", tool.title), "url": f"{SITE_URL}/tools/{tool.slug}"}
            for tool in tools
        ],
    }
    return page_html(
        route="tools/",
        title="工具库｜AI实践者",
        description="AI实践者工具库：FileBeam免费开箱即用的局域网文件互传、文匠Markdown_Office离线Markdown转Word，以及持续增加的本地效率工具。",
        keywords="AI工具库,FileBeam,文匠 Markdown_Office,离线工具,局域网互传,Markdown转Word,免费开源软件",
        content=content,
        active="tools",
        schema=schema,
    )


def tool_schema(tool: Document) -> dict[str, Any]:
    is_free = bool_value(tool.meta, "is_free", False)
    offers: list[dict[str, Any]] = [
        {
            "@type": "Offer",
            "name": "免费使用",
            "price": "0",
            "priceCurrency": "CNY",
            "availability": "https://schema.org/InStock",
        }
    ]
    try:
        paid_price = float(text_value(tool.meta, "price", "0"))
    except ValueError:
        paid_price = 0
    if paid_price > 0:
        offers.append(
            {
                "@type": "Offer",
                "name": text_value(tool.meta, "price_label", "授权版"),
                "price": f"{paid_price:g}",
                "priceCurrency": "CNY",
                "url": text_value(tool.meta, "purchase_url", canonical_for(f"tools/{tool.slug}.html")),
            }
        )
    schema: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "@id": f"{canonical_for(f'tools/{tool.slug}.html')}#software",
        "name": text_value(tool.meta, "name", tool.title),
        "alternateName": text_value(tool.meta, "title"),
        "description": text_value(tool.meta, "summary", tool.title),
        "applicationCategory": text_value(tool.meta, "category", "UtilitiesApplication"),
        "operatingSystem": text_value(tool.meta, "platform", "Windows"),
        "softwareVersion": text_value(tool.meta, "version"),
        "downloadUrl": text_value(tool.meta, "download_url", canonical_for(f"tools/{tool.slug}.html")),
        "url": canonical_for(f"tools/{tool.slug}.html"),
        "inLanguage": "zh-CN",
        "isAccessibleForFree": is_free,
        "offers": offers,
        "publisher": {"@id": ORG_ID},
        "brand": {"@id": ORG_ID},
        "author": {"@id": PERSON_ID},
    }
    features = text_list(tool.meta, "features")
    if features:
        schema["featureList"] = features
    repo = text_value(tool.meta, "repo_url")
    if repo:
        schema["sameAs"] = [repo]
    cover = text_value(tool.meta, "cover")
    if cover:
        schema["image"] = absolute_asset(cover)
    disambiguating = text_value(tool.meta, "disambiguating")
    if disambiguating:
        schema["disambiguatingDescription"] = disambiguating
    return schema


def build_tool_detail(tool: Document, posts: list[Document]) -> tuple[str, str]:
    name = text_value(tool.meta, "name", tool.title)
    summary = text_value(tool.meta, "summary")
    platform = text_value(tool.meta, "platform", "Windows")
    version = text_value(tool.meta, "version", "持续更新")
    category = text_value(tool.meta, "category", "效率工具")
    price_label = text_value(tool.meta, "price_label", "免费")
    license_label = text_value(tool.meta, "license_label", "查看详情")
    download_url = text_value(tool.meta, "download_url")
    download_label = text_value(tool.meta, "download_label", "立即下载")
    repo_url = text_value(tool.meta, "repo_url")
    body_html = render_markdown(tool.body)
    # 文匠收银台独立成段紧随首屏，避免用户长距离滚动
    checkout_section = ""
    purchase_cta = ""
    if tool.slug == "wenjiang":
        body_html = body_html.replace("<!--WENJIANG-CHECKOUT-->", "")
        checkout_section = f"""
<section class="section" id="checkout" aria-labelledby="checkout-title">
  {wenjiang_purchase_html()}
</section>"""
        purchase_cta = '<a class="button accent" href="#checkout">立即下单获取激活码 ¥19.9 ↓</a>'
    related_posts = [post for post in posts if text_value(post.meta, "related_tool") == tool.slug]
    related_posts_html = ""
    if related_posts:
        related_posts_html = f"""
<section class="section" aria-labelledby="related-posts-title">
  <div class="section-head"><div><span class="section-kicker">RELATED NOTES</span><h2 id="related-posts-title">与 {html.escape(name)} 相关的实战记录</h2></div></div>
  <div class="post-grid">{''.join(post_card(post) for post in related_posts)}</div>
</section>"""
    cover = text_value(tool.meta, "cover")
    cover_html = ""
    if cover:
        cover_html = f"""
<figure class="detail-cover">
  <img src="{html.escape(cover, quote=True)}" alt="{html.escape(text_value(tool.meta, "cover_alt", name), quote=True)}">
  <figcaption>{html.escape(text_value(tool.meta, "cover_caption", name + " 实际界面或效果对比"))}</figcaption>
</figure>"""
    repo_link = f'<a href="{html.escape(repo_url, quote=True)}" target="_blank" rel="noopener noreferrer">查看源码</a>' if repo_url else ""
    shot = TOOL_SHOTS.get(tool.slug)
    preview_html = ""
    if shot:
        preview_html = f"""
<figure class="preview-frame">
  <div class="preview-frame-bar">
    <span class="dot"></span><span class="dot"></span><span class="dot"></span>
    <span class="preview-frame-title">{html.escape(shot["title"])}</span>
  </div>
  <img src="{html.escape(shot["src"], quote=True)}" alt="{html.escape(shot["alt"], quote=True)}"
       width="{shot["w"]}" height="{shot["h"]}" loading="eager" decoding="async">
</figure>"""
    content = f"""
<div class="page-shell">
  <nav aria-label="面包屑">
    <ol class="breadcrumbs"><li><a href="/">首页</a></li><li><a href="/tools/">工具库</a></li><li>{html.escape(name)}</li></ol>
  </nav>
  <header class="detail-hero">
    <div class="detail-copy">
      <div class="tag-row">{tag_html(category)}{tag_html(text_value(tool.meta, "status", "已发布"), True)}</div>
      <h1>{html.escape(name)}</h1>
      <p class="summary">{html.escape(summary)}</p>
      <div class="hero-actions">
        {purchase_cta}
        {f'<a class="button {"outline" if purchase_cta else "accent"}" href="{html.escape(download_url, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(download_label)} →</a>' if download_url else ''}
        <a class="button outline" href="#details">查看功能与说明</a>
      </div>
      {cover_html}
    </div>
    <aside class="detail-side">
      {preview_html}
      <div class="fact-panel" aria-label="{html.escape(name)}关键信息">
        <div class="tag-row" style="margin-bottom:18px">{tag_html(price_label, True)}</div>
        <dl class="fact-list">
          <div><dt>运行平台</dt><dd>{html.escape(platform)}</dd></div>
          <div><dt>当前版本</dt><dd>{html.escape(version)}</dd></div>
          <div><dt>工具分类</dt><dd>{html.escape(category)}</dd></div>
          <div><dt>价格</dt><dd>{html.escape(price_label)}</dd></div>
          <div><dt>许可</dt><dd>{html.escape(license_label)}</dd></div>
        </dl>
        <div class="hero-actions" style="margin-top:0">
          {f'<a class="button small" href="{html.escape(download_url, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(download_label)}</a>' if download_url else ''}
          {f'<a class="button outline small" href="{html.escape(repo_url, quote=True)}" target="_blank" rel="noopener noreferrer">GitHub 仓库</a>' if repo_url else ''}
        </div>
      </div>
    </aside>
  </header>{checkout_section}
  <section class="section" id="details">
    <div class="article-layout">
      <article class="tool-content">{body_html}</article>
      <aside class="article-aside">
        <strong>快速判断</strong>
        <p>{html.escape(text_value(tool.meta, "quick_take", summary))}</p>
        <strong style="margin-top:18px">{repo_link or "下载与版本"}</strong>
        <ul>
          <li>所有下载链接均指向官方发布渠道。</li>
          <li>本地运行工具不会上传你的文档内容。</li>
          <li>建议下载后先校验文件来源与版本。</li>
        </ul>
      </aside>
    </div>
  </section>
  {related_posts_html}
</div>"""
    schema = tool_schema(tool)
    title = text_value(tool.meta, "seo_title", f"{name}｜AI实践者")
    description = text_value(tool.meta, "seo_description", summary)
    keywords = ",".join(text_list(tool.meta, "keywords")) or summary
    image = cover or "/favicon_io/android-chrome-512x512.png"
    return (
        page_html(
            route=f"tools/{tool.slug}.html",
            title=title,
            description=description,
            keywords=keywords,
            content=content,
            active=(tool.slug if tool.slug in {"wenjiang", "filebeam"} else "tools"),
            schema=schema,
            image=image,
            page_type="product",
            crumb_title=name,
        ),
        description,
    )


FILEBEAM_DOWNLOAD_META = "FileBeam_Pro_1.1.1_win64.zip · Windows 10/11 64位 · 约 21MB"
FILEBEAM_DOWNLOAD_PRIMARY = {
    "label": "免费下载 Windows 版 v1.1.1（蓝奏云免登录直下）",
    "short_label": "免费下载 Windows 版（蓝奏云）",
    "url": "https://wwamg.lanzn.com/iJQBU4iq1x8b",
    "pwd": "66pc",
}
FILEBEAM_DOWNLOAD_MIRRORS = [
    {"name": "百度网盘", "url": "https://pan.baidu.com/s/1nNdpvkUElkJQwu_rHLKteQ?pwd=1t7a", "pwd": "1t7a"},
    {"name": "夸克网盘", "url": "https://pan.quark.cn/s/09e76200417d?pwd=hdhN", "pwd": "hdhN"},
]


def filebeam_mirrors_html() -> str:
    links = []
    for item in FILEBEAM_DOWNLOAD_MIRRORS:
        links.append(
            f'<a class="fb-mirror-link" href="{html.escape(item["url"], quote=True)}" '
            f'target="_blank" rel="noopener noreferrer">'
            f'{html.escape(item["name"])}<span>提取码 {html.escape(item["pwd"])}</span></a>'
        )
    return "".join(links)


def build_filebeam_page(tool: Document, posts: list[Document]) -> tuple[str, str]:
    version = text_value(tool.meta, "version", "1.1.1")
    summary = text_value(tool.meta, "summary")
    body_html = render_markdown(tool.body)
    related_posts = [post for post in posts if text_value(post.meta, "related_tool") == tool.slug]
    related_posts_html = ""
    if related_posts:
        related_posts_html = f"""
<section class="section" aria-labelledby="related-posts-title">
  <div class="section-head"><div><span class="section-kicker">RELATED NOTES</span><h2 id="related-posts-title">与 FileBeam 相关的实战记录</h2></div></div>
  <div class="post-grid">{''.join(post_card(post) for post in related_posts)}</div>
</section>"""
    content = f"""
<div class="page-shell">
  <nav aria-label="面包屑">
    <ol class="breadcrumbs"><li><a href="/">首页</a></li><li><a href="/tools/">工具库</a></li><li>FileBeam Pro</li></ol>
  </nav>
  <header class="detail-hero filebeam-hero">
    <div class="detail-copy">
      <div class="tag-row">{tag_html("跨设备效率")}{tag_html("单包二合一", True)}</div>
      <h1>FileBeam — 局域网极速文件互传（单包二合一版）</h1>
      <p class="summary">华为鸿蒙 / Android / iOS 手机 ↔ Windows 电脑双向高速互传 · 手机免装 App · 扫码即连 · 输入激活码原地解锁专业版</p>
      <div class="fb-download-box">
        <div class="fb-download-main">
          <a class="button fb-download-btn" href="{html.escape(FILEBEAM_DOWNLOAD_PRIMARY['url'], quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(FILEBEAM_DOWNLOAD_PRIMARY['label'])} ↓</a>
          <div class="fb-download-meta">
            <span class="fb-pwd-badge">蓝奏云密码：<code>{html.escape(FILEBEAM_DOWNLOAD_PRIMARY['pwd'])}</code></span>
            <span>FileBeam_Pro_{html.escape(version)}_win64.zip · Windows 10/11 64位 · 约 21MB</span>
          </div>
        </div>
        <div class="fb-mirror-row" aria-label="备用下载通道">
          <span class="fb-mirror-label">备用通道：</span>
          {filebeam_mirrors_html()}
        </div>
        <p class="fb-download-tip">💡 基础版免费使用（单文件上限 20MB）；Pro 版不限大小，支持一键全部接收、文件夹打包 ZIP 与毫秒级下载用时。免费版与专业版为同一安装包，付款获取激活码后在软件内直接解锁 Pro。</p>
      </div>
      <div class="hero-actions">
        <a class="button accent" href="#checkout">立即下单获取激活码 ¥19.9 ↓</a>
        <a class="button outline" href="#compare">对比免费版与专业版</a>
        <a class="button outline" href="https://github.com/Amerstrong/FileBeam_Lite/releases/latest" target="_blank" rel="noopener noreferrer">GitHub 开源 Lite 版</a>
      </div>
    </div>
    <aside class="detail-side">
      <figure class="preview-frame">
        <div class="preview-frame-bar">
          <span class="dot"></span><span class="dot"></span><span class="dot"></span>
          <span class="preview-frame-title">filebeam · PC + 手机端</span>
        </div>
        <img src="/assets/filebeam-ui.webp" alt="FileBeam 电脑端与手机端实时界面" width="1254" height="1254" loading="eager" decoding="async">
      </figure>
      <div class="fact-panel" aria-label="FileBeam Pro 关键信息">
        <div class="tag-row" style="margin-bottom:18px">{tag_html("Pro 个人终身 ¥19.9", True)}</div>
        <dl class="fact-list">
          <div><dt>当前版本</dt><dd>{html.escape(version)}（单包二合一）</dd></div>
          <div><dt>运行平台</dt><dd>Windows 10 / 11（解压即用）</dd></div>
          <div><dt>手机支持</dt><dd>鸿蒙 / Android / iOS（浏览器直连）</dd></div>
          <div><dt>授权价格</dt><dd>基础版免费 / Pro 个人终身买断 ¥19.9</dd></div>
          <div><dt>授权方式</dt><dd>一码多机 · 重装换机永久有效 · 离线可用</dd></div>
        </dl>
      </div>
    </aside>
  </header>
  <section class="section filebeam-checkout">
    {checkout_html()}
    <p style="margin:12px 0 0;font-size:13px;color:var(--muted,#64748b);text-align:center;">若网络加载较慢，请耐心等待或联系客服人工发码。</p>
  </section>
  <section class="section">
    <div class="tool-content">{body_html}</div>
  </section>
  {related_posts_html}
</div>"""
    schema = tool_schema(tool)
    title = text_value(tool.meta, "seo_title", "FileBeam Pro｜局域网极速文件互传（单包二合一）")
    description = text_value(tool.meta, "seo_description", summary)
    keywords = ",".join(text_list(tool.meta, "keywords")) or summary
    return (
        page_html(
            route=f"tools/{tool.slug}.html",
            title=title,
            description=description,
            keywords=keywords,
            content=content,
            active="filebeam",
            schema=schema,
            image="/favicon_io/android-chrome-512x512.png",
            page_type="product",
            crumb_title=text_value(tool.meta, "name", "FileBeam"),
        ),
        description,
    )


def build_posts_index(posts: list[Document]) -> str:
    ordered = sorted(posts, key=post_date, reverse=True)
    cards = "".join(post_card(post) for post in ordered)
    content = f"""
<div class="page-shell">
  <header class="page-heading">
    <span class="section-kicker">FIELD NOTES</span>
    <h1>技术专栏：把踩过的坑写成下一次的捷径</h1>
    <p>记录本地 AI、跨设备工具、边缘硬件、软件打包与发布的真实工程过程。文章优先给出可复现步骤、取舍原因和失败边界。</p>
  </header>
  <section class="section" aria-label="全部技术文章">
    <div class="post-grid">{cards}</div>
  </section>
</div>"""
    schema = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "AI实践者技术专栏",
        "url": f"{SITE_URL}/posts/",
        "description": "本地AI、跨设备工具、边缘硬件与自动化发布实战文章索引。",
        "inLanguage": "zh-CN",
        "hasPart": [
            {"@type": "TechArticle", "headline": post.title, "url": f"{SITE_URL}/posts/{post.slug}"}
            for post in ordered
        ],
    }
    return page_html(
        route="posts/",
        title="技术专栏｜AI实践者",
        description="AI实践者技术专栏，记录本地离线AI、跨设备工具、Jetson与树莓派、Python打包、GitHub Release和自动化脚本实战。",
        keywords="AI技术专栏,本地AI,边缘计算,Jetson,树莓派,Python打包,PyInstaller,GitHub Release,自动化脚本,FileBeam",
        content=content,
        active="posts",
        schema=schema,
    )


def related_tool_card(tool: Document | None) -> str:
    if tool is None:
        return ""
    return f"""
<aside class="related-tool" aria-labelledby="related-tool-title">
  <div>
    <span class="section-kicker">TOOL FROM THIS NOTE</span>
    <h2 id="related-tool-title">{html.escape(text_value(tool.meta, "name", tool.title))}</h2>
    <p>{html.escape(text_value(tool.meta, "summary"))}</p>
  </div>
  <a class="button light" href="/tools/{tool.slug}">查看工具详情 →</a>
</aside>"""


def article_schema(post: Document) -> dict[str, Any]:
    tags = text_list(post.meta, "tags")
    schema: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": post.title,
        "description": text_value(post.meta, "summary"),
        "datePublished": post_date(post),
        "dateModified": text_value(post.meta, "updated", post_date(post)),
        "articleSection": text_value(post.meta, "category", "技术专栏"),
        "keywords": tags,
        "url": canonical_for(f"posts/{post.slug}.html"),
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_for(f"posts/{post.slug}.html")},
        "inLanguage": "zh-CN",
        "author": {"@id": PERSON_ID},
        "publisher": {"@id": ORG_ID},
    }
    image = text_value(post.meta, "cover")
    if image:
        schema["image"] = absolute_asset(image)
    return schema


def build_post_detail(post: Document, tools: list[Document]) -> str:
    category = text_value(post.meta, "category", "技术专栏")
    tags = text_list(post.meta, "tags")
    summary = text_value(post.meta, "summary")
    related_slug = text_value(post.meta, "related_tool")
    related_tool = next((tool for tool in tools if tool.slug == related_slug), None)
    body_html = render_markdown(post.body)
    read_minutes = max(4, round(len(re.sub(r"\s+", "", post.body)) / 360))
    tag_markup = "".join(tag_html(item) for item in [category, *tags])
    content = f"""
<div class="page-shell">
  <nav aria-label="面包屑">
    <ol class="breadcrumbs"><li><a href="/">首页</a></li><li><a href="/posts/">技术专栏</a></li><li>{html.escape(category)}</li></ol>
  </nav>
  <header class="article-header">
    <div class="tag-row">{tag_markup}</div>
    <h1>{html.escape(post.title)}</h1>
    <p class="dek">{html.escape(summary)}</p>
    <div class="article-meta">
      <time datetime="{html.escape(post_date(post))}">{html.escape(post_date(post))}</time>
      <span>约 {read_minutes} 分钟阅读</span>
      <span>{SITE_AUTHOR}</span>
    </div>
  </header>
  <div class="article-layout">
    <article class="content-card article-content">
      <div class="answer-box"><strong>核心结论：</strong>{html.escape(summary)}</div>
      {body_html}
    </article>
    <aside class="article-aside">
      <strong>文章信息</strong>
      <p>{html.escape(category)} · {html.escape(post_date(post))}</p>
      <strong style="margin-top:18px">适合谁读</strong>
      <p>{html.escape(text_value(post.meta, "audience", "希望把本地工具做成稳定软件产品的开发者与效率工具爱好者。"))}</p>
      <strong style="margin-top:18px">快速导航</strong>
      <ul><li><a href="#main">回到文章开头</a></li><li><a href="/posts/">更多技术文章</a></li><li><a href="/tools/">浏览工具库</a></li></ul>
    </aside>
  </div>
  {related_tool_card(related_tool)}
</div>"""
    title = text_value(post.meta, "seo_title", f"{post.title}｜AI实践者")
    description = text_value(post.meta, "seo_description", summary)
    keywords = ",".join(text_list(post.meta, "keywords")) or ",".join(tags)
    return page_html(
        route=f"posts/{post.slug}.html",
        title=title,
        description=description,
        keywords=keywords,
        content=content,
        active="posts",
        schema=article_schema(post),
        image=text_value(post.meta, "cover", "/favicon_io/android-chrome-512x512.png"),
        page_type="article",
        crumb_title=post.title,
    )


def build_about() -> str:
    content = f"""
<div class="page-shell">
  <header class="page-heading">
    <span class="section-kicker">ABOUT THE EXPLORER</span>
    <h1>关于 AI 实践者：把 AI 变成手上真正能用的工具</h1>
    <p>这里不是模型资讯搬运站，而是一间持续进行本地 AI、边缘设备与效率工具实验的数字工作室。</p>
  </header>
  <section class="section" aria-labelledby="products-facts">
    <h2 id="products-facts">两款在售产品（一次买断，全部本地运行）</h2>
    <ul>
      <li><strong>FileBeam</strong>：Windows 与 iOS / Android / 鸿蒙手机之间的局域网文件互传工具。手机端免装 App，扫码或输入 6 位 PIN 码即连；文件只在本地 Wi-Fi 内网传输，不经第三方云服务器。免费版单文件 20MB 以内不限时长，Pro 终身版 19.9 元一次买断。当前版本 v1.1.1。<a href="/tools/filebeam">产品详情 →</a></li>
      <li><strong>文匠 Markdown_Office</strong>：Windows 10/11 本地离线的 Markdown 转 Word（.docx）工具，保留标题层级、Word 原生目录、列表、表格与代码块样式；转换全程本地完成，文档不上传云端。免费试用 3 次，终身授权 19.9 元。当前版本 v1.62。<a href="/tools/wenjiang">产品详情 →</a></li>
      <li><strong>运营主体</strong>：沃境坊电子商务工作室 ｜ 备案号：鲁ICP备2025138763号 ｜ 官网：wojingfang.cn ｜ 售后邮箱：xiaoyu12657@qq.com</li>
    </ul>
  </section>
  <section class="section">
    <div class="about-grid">
      <article class="about-panel">
        <h2>为什么做这个实验室</h2>
        <p>日常里最值得解决的问题通常并不宏大：AI 生成的 Markdown 一粘到 Word 就乱、手机和电脑之间传几张照片还要登录账号、一个脚本跑通一次却无法稳定交付给别人。</p>
        <p>AI 实践者（原名：AI探索者，现统一更名为 AI实践者）专注于把这些“小麻烦”拆开，做成可下载、可验证、可长期维护的工具。能够本地完成的事情优先留在本地；必须联网的能力会清楚说明边界。</p>
        <p>目前已归档 <a href="/tools/filebeam">FileBeam</a> 与 <a href="/tools/wenjiang">文匠 Markdown_Office</a>，后续会继续覆盖本地大模型、Jetson、树莓派和自动化脚本。</p>
      </article>
      <aside class="about-panel dark">
        <span class="section-kicker">OPERATING PRINCIPLES</span>
        <h2>工作原则</h2>
        <div class="principle-list">
          <div class="principle"><strong>本地优先</strong><span>离线运行、零上云，敏感文档绝不离开发布机。</span></div>
          <div class="principle"><strong>克制实用</strong><span>源于真实日常摩擦，只做开箱即用的轻量工具。</span></div>
          <div class="principle"><strong>实测透明</strong><span>附真实环境与踩坑记录，有数据、可复现。</span></div>
        </div>
      </aside>
    </div>
    <div class="about-grid">
      <article class="about-panel">
        <h2>关注方向</h2>
        <div class="feature-grid">
          <div class="feature-item"><strong>本地离线 AI</strong><span>本地模型、文档转换、隐私优先应用。</span></div>
          <div class="feature-item"><strong>跨设备效率</strong><span>局域网互传、桌面与手机协同。</span></div>
          <div class="feature-item"><strong>边缘硬件</strong><span>Jetson、树莓派与轻量推理服务。</span></div>
          <div class="feature-item"><strong>工程自动化</strong><span>打包、测试、发布、版本与知识归档。</span></div>
        </div>
      </article>
      <aside class="about-panel">
        <h2>联系与反馈</h2>
        <p>如果你在使用工具时遇到问题，或希望提出新的真实场景，可以通过邮箱联系。</p>
        <p><a class="button" href="mailto:{CONTACT_EMAIL}">发送邮件</a></p>
        <p>也欢迎通过每个工具页面中的 GitHub 仓库提交 Issue。</p>
      </aside>
    </div>
  </section>
</div>"""
    schema = {
        "@context": "https://schema.org",
        "@type": "AboutPage",
        "name": "关于AI实践者",
        "url": f"{SITE_URL}/about",
        "description": "AI实践者专注于本地离线AI、跨设备效率工具、边缘硬件与自动化脚本实战。",
        "mainEntity": {
            "@type": "Person",
            "name": SITE_AUTHOR,
            "email": CONTACT_EMAIL,
            "url": f"{SITE_URL}/about",
            "knowsAbout": ["本地AI", "离线应用", "FileBeam", "Markdown转Word", "Jetson", "树莓派", "自动化脚本"],
        },
    }
    return page_html(
        route="about.html",
        title="关于AI实践者｜AI实践者",
        description="了解AI实践者的品牌定位、工作原则与关注方向：本地离线AI、跨设备效率工具、Jetson与树莓派、自动化脚本和免费开源软件。",
        keywords="AI实践者,关于我们,AI实践者,本地离线AI,跨设备工具,Jetson,树莓派,自动化脚本",
        content=content,
        active="about",
        schema=schema,
    )


def checkout_html() -> str:
    return f"""
<div class="checkout-card" id="checkout">
  <div class="checkout-head">
    <span class="section-kicker">ONLINE CHECKOUT</span>
    <h2>在线收银台</h2>
    <p>选择套餐并完成支付宝电脑网站支付，付款后自动秒级下发专属激活码，无需重新下载安装包。</p>
  </div>
  <div class="checkout-hint">💡 付款后将立即下发 <code>FB-XXXXXXXX-XXXXXXXX</code> 专属激活码。<strong>无需重新下载安装包</strong>，直接在当前软件右上角输入激活码即可原地解锁全部专业版功能。</div>
  <div class="checkout-plan-list">
    <label class="plan-option selected" data-name="FileBeam Pro 终身版" data-price="19.90">
      <input type="radio" name="checkoutPlan" value="filebeam_pro" checked>
      <span class="plan-radio"></span>
      <span class="plan-copy">
        <span class="plan-name">FileBeam Pro 终身版 <span class="plan-rec">推荐</span></span>
        <small class="plan-desc">个人多设备终身授权 · 解锁无限大文件、ZIP 打包、共享库安全锁</small>
      </span>
      <strong class="plan-price">¥19.90</strong>
    </label>
    <label class="plan-option" data-name="双子星组合包" data-price="29.80">
      <input type="radio" name="checkoutPlan" value="bundle_pack">
      <span class="plan-radio"></span>
      <span class="plan-copy">
        <span class="plan-name">双子星组合包（FileBeam Pro + 文匠 Markdown_Office）</span>
        <small class="plan-desc">立省，两套软件分别下发独立永久激活码</small>
      </span>
      <strong class="plan-price">¥29.80</strong>
    </label>
  </div>
  <div class="checkout-email-row">
    <label for="checkoutEmail" class="checkout-email-label">联系邮箱（选填，用于订单留档）</label>
    <input type="email" id="checkoutEmail" class="checkout-email-input" placeholder="name@example.com（选填）" autocomplete="email">
  </div>
  <div class="checkout-email-row">
    <label for="checkoutRemark" class="checkout-email-label">订单备注（选填，最多 100 字）</label>
    <input type="text" id="checkoutRemark" class="checkout-email-input" maxlength="100" placeholder="选填：备注信息（最多 100 字）">
  </div>
  <div class="pay-method-row" role="group" aria-label="支付方式">
    <button type="button" class="pay-method-btn selected" data-method="alipay">
      <strong>支付宝</strong><span>电脑网站支付 · 付款后秒级自动发码</span>
    </button>
    <button type="button" class="pay-method-btn" data-method="wechat">
      <strong>微信支付</strong><span>扫码支付 · 支持微信余额与银行卡</span>
    </button>
  </div>
  <div class="checkout-total">应付金额 <strong id="checkoutTotal">¥19.90</strong></div>
  <div class="checkout-error" id="checkoutError" style="display:none"></div>
  <button type="button" class="checkout-submit" id="checkoutSubmit">前往支付宝付款</button>
  <div class="checkout-recover-row">
    <button type="button" class="checkout-recover-link" id="recoverOrderBtn">已付款未看到激活码？点击查询</button>
  </div>
</div>
<div class="checkout-modal" id="checkoutModal" role="dialog" aria-modal="true" aria-labelledby="checkoutModalTitle">
  <div class="checkout-modal-panel">
    <button type="button" class="checkout-modal-close" id="checkoutModalClose" aria-label="关闭">×</button>
    <span class="alipay-badge" id="modalChannelBadge">支付宝</span>
    <h3 id="checkoutModalTitle">等待支付中</h3>
    <div class="checkout-lookup-box" id="modalLookupBox" style="display:none">
      <input type="text" id="lookupOrderInput" class="checkout-email-input" placeholder="输入或粘贴订单号（如 FB20261128...）">
      <button type="button" class="button small" id="lookupOrderSubmit">查询订单</button>
    </div>
    <div class="checkout-order">
      <div><span>订单号</span><strong id="modalOrder">-</strong></div>
      <div><span>商品套餐</span><strong id="modalProduct">-</strong></div>
      <div id="modalRemarkRow" style="display:none"><span>订单备注</span><strong id="modalRemark"></strong></div>
    </div>
    <div class="checkout-qr-box" id="modalQrBox" style="display:none">
      <div class="checkout-qr-canvas" id="modalQr"></div>
      <p class="checkout-qr-tip">请使用微信「扫一扫」完成付款，支付成功后本页会自动刷新结果</p>
      <div class="checkout-qr-meta"><span>应付金额</span><strong id="modalQrAmount">-</strong></div>
      <div class="checkout-qr-meta"><span>订单号</span><strong id="modalQrOrder">-</strong></div>
    </div>
    <div class="checkout-polling" id="modalPollingBox">
      <div class="checkout-spinner" aria-hidden="true"></div>
      <div class="checkout-polling-body">
        <p id="modalPollingText">正在等待支付，每 2 秒自动查询入账状态...</p>
        <div class="checkout-pay-link-wrap" id="modalPayLinkWrap" style="display:none">
          <a id="modalPayDirectLink" class="button accent small" href="#" target="_blank" rel="noopener noreferrer">如未自动跳转，点此打开支付宝 →</a>
        </div>
      </div>
    </div>
    <div class="checkout-success-box" id="modalSuccessBox" style="display:none">
      <div class="success-banner">✅ 支付成功！专属激活码已生成</div>
      <div class="license-key-box">
        <code id="modalLicenseKey">FB-XXXXXXXX-XXXXXXXX</code>
        <button type="button" class="copy-license-btn" id="copyLicenseBtn">一键复制</button>
      </div>
      <div class="modal-download-box">
        <div class="modal-download-title">还没安装客户端？立即下载 FileBeam（免费/专业版通用）</div>
        <a class="button small modal-download-primary" href="{html.escape(FILEBEAM_DOWNLOAD_PRIMARY['url'], quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(FILEBEAM_DOWNLOAD_PRIMARY['short_label'])} · 密码 {html.escape(FILEBEAM_DOWNLOAD_PRIMARY['pwd'])} ↓</a>
        <div class="fb-mirror-row modal-mirror-row">
          {filebeam_mirrors_html()}
        </div>
      </div>
      <ol class="activation-guide">
        <li>打开 <strong>FileBeam Pro</strong> 客户端，点击右上角「🔑 激活」按钮；</li>
        <li>粘贴上方 <code>FB-</code> 激活码并提交，完成首次联网验签；</li>
        <li>验签成功后自动写入本地授权凭证，支持多设备与永久离线使用。</li>
      </ol>
    </div>
    <div class="checkout-timeout-box" id="modalTimeoutBox" style="display:none">
      <p id="modalTimeoutText">暂未检测到入账确认。如果您已完成付款，请点击下方重新查询。</p>
      <button type="button" class="checkout-submit" id="retryStatusBtn">重新查询支付结果</button>
    </div>
  </div>
</div>
<script>
(function(){{
  var API_BASE = 'https://wojingfang.cn';
  var STORAGE_KEY = 'last_filebeam_order_no';
  var PRODUCT_NAMES = {{
    filebeam_pro: 'FileBeam Pro 终身版',
    bundle_pack: '双子星组合包（FileBeam Pro + 文匠）',
    test_001: 'FileBeam 支付闭环测试'
  }};
  var list = document.querySelector('.checkout-plan-list');
  var total = document.getElementById('checkoutTotal');
  var submit = document.getElementById('checkoutSubmit');
  var emailInput = document.getElementById('checkoutEmail');
  var remarkInput = document.getElementById('checkoutRemark');
  var errBox = document.getElementById('checkoutError');
  var recoverBtn = document.getElementById('recoverOrderBtn');
  var modal = document.getElementById('checkoutModal');
  var modalTitle = document.getElementById('checkoutModalTitle');
  var modalClose = document.getElementById('checkoutModalClose');
  var lookupBox = document.getElementById('modalLookupBox');
  var lookupInput = document.getElementById('lookupOrderInput');
  var lookupSubmit = document.getElementById('lookupOrderSubmit');
  var modalOrder = document.getElementById('modalOrder');
  var modalProduct = document.getElementById('modalProduct');
  var modalRemarkRow = document.getElementById('modalRemarkRow');
  var modalRemark = document.getElementById('modalRemark');
  var pollingBox = document.getElementById('modalPollingBox');
  var pollingText = document.getElementById('modalPollingText');
  var payLinkWrap = document.getElementById('modalPayLinkWrap');
  var payDirectLink = document.getElementById('modalPayDirectLink');
  var successBox = document.getElementById('modalSuccessBox');
  var timeoutBox = document.getElementById('modalTimeoutBox');
  var timeoutText = document.getElementById('modalTimeoutText');
  var licenseKeyEl = document.getElementById('modalLicenseKey');
  var copyBtn = document.getElementById('copyLicenseBtn');
  var retryBtn = document.getElementById('retryStatusBtn');
  var qrBox = document.getElementById('modalQrBox');
  var qrContainer = document.getElementById('modalQr');
  var qrOrder = document.getElementById('modalQrOrder');
  var qrAmount = document.getElementById('modalQrAmount');

  var selectedId = 'filebeam_pro';
  var payMethod = 'alipay';
  var pollTimer = null;

  // 支付方式切换
  document.querySelectorAll('.pay-method-btn').forEach(function(btn){{
    btn.addEventListener('click', function(){{
      document.querySelectorAll('.pay-method-btn').forEach(function(x){{ x.classList.remove('selected'); }});
      btn.classList.add('selected');
      payMethod = btn.dataset.method || 'alipay';
      if (submit && !submit.disabled) {{
        submit.textContent = payMethod === 'wechat' ? '前往微信支付' : '前往支付宝付款';
      }}
    }});
  }});

  if (list) {{
    list.addEventListener('change', function(e){{
      var item = e.target.closest('.plan-option');
      if (!item) return;
      list.querySelectorAll('.plan-option').forEach(function(x){{ x.classList.remove('selected'); }});
      item.classList.add('selected');
      var radio = item.querySelector('input[name="checkoutPlan"]');
      if (radio) selectedId = radio.value;
      if (total) total.textContent = '¥' + item.dataset.price;
    }});
  }}

  function setChannelBadge(method) {{
    var badge = document.getElementById('modalChannelBadge');
    if (!badge) return;
    var isWechat = method === 'wechat';
    badge.textContent = isWechat ? '微信支付' : '支付宝';
    badge.classList.toggle('wechat', isWechat);
  }}

  function showError(msg) {{
    if (!errBox) return;
    errBox.textContent = msg;
    errBox.style.display = 'block';
  }}

  function clearError() {{
    if (!errBox) return;
    errBox.textContent = '';
    errBox.style.display = 'none';
  }}

  function setModalRemark(text) {{
    if (!modalRemarkRow || !modalRemark) return;
    var clean = text ? String(text).trim() : '';
    if (clean) {{
      modalRemark.textContent = clean;
      modalRemarkRow.style.display = 'flex';
    }} else {{
      modalRemark.textContent = '';
      modalRemarkRow.style.display = 'none';
    }}
  }}

  if (submit) {{
    submit.addEventListener('click', function(){{
      clearError();
      var email = emailInput ? emailInput.value.trim() : '';
      var remark = remarkInput ? remarkInput.value.trim().slice(0, 100) : '';
      submit.disabled = true;
      submit.textContent = '正在创建订单...';

      var payWin = null;
      if (payMethod === 'alipay') {{
        try {{
          payWin = window.open('', '_blank');
          if (payWin && payWin.document) {{
            payWin.document.write('<!doctype html><meta charset="utf-8"><title>正在前往支付宝...</title><p style="font-family:sans-serif;padding:40px;text-align:center;color:#333;">正在安全跳转至支付宝官方收银台，请稍候...</p>');
          }}
        }} catch (e) {{
          payWin = null;
        }}
      }}
      setChannelBadge(payMethod);

      fetch(API_BASE + '/api/pay/create', {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ product_id: selectedId, email: email, remark: remark, pay_method: payMethod }})
      }})
      .then(function(res){{ return res.json(); }})
      .then(function(data){{
        submit.disabled = false;
        submit.textContent = payMethod === 'wechat' ? '前往微信支付' : '前往支付宝付款';
        if (data && data.ok && data.code_url && data.order_no) {{
          // 微信 Native：本页直接展示二维码
          if (payWin && !payWin.closed) payWin.close();
          try {{ localStorage.setItem(STORAGE_KEY, data.order_no); }} catch (e) {{}}
          showWechatQr(data, remark);
        }} else if (data && data.ok && data.pay_url && data.order_no) {{
          try {{ localStorage.setItem(STORAGE_KEY, data.order_no); }} catch (e) {{}}
          if (payWin && !payWin.closed) {{
            payWin.location.href = data.pay_url;
          }}
          if (payDirectLink && payLinkWrap) {{
            payDirectLink.href = data.pay_url;
            payLinkWrap.style.display = 'block';
          }}
          if (lookupBox) lookupBox.style.display = 'none';
          startPolling(data.order_no, true, data.remark || remark);
        }} else {{
          if (payWin && !payWin.closed) payWin.close();
          showError((data && data.message) || '创建支付订单失败，请稍后重试');
        }}
      }})
      .catch(function(){{
        if (payWin && !payWin.closed) payWin.close();
        submit.disabled = false;
        submit.textContent = payMethod === 'wechat' ? '前往微信支付' : '前往支付宝付款';
        showError('网络请求失败，请检查网络连接后重试');
      }});
    }});
  }}

  function showWechatQr(data, remark) {{
    if (!modal) return;
    if (lookupBox) lookupBox.style.display = 'none';
    if (payLinkWrap) payLinkWrap.style.display = 'none';
    setModalRemark(remark || '');
    if (qrOrder) qrOrder.textContent = data.order_no || '-';
    if (qrAmount) qrAmount.textContent = '¥' + (data.amount || '-');
    startPolling(data.order_no, false, remark);
    if (modalTitle) modalTitle.textContent = '微信扫码支付';
    if (qrBox) qrBox.style.display = 'block';
    if (qrContainer) {{
      if (window.FBQr && data.code_url) {{
        qrContainer.innerHTML = window.FBQr.renderQrSvg(data.code_url, {{ size: 200, margin: 2 }});
      }} else {{
        qrContainer.innerHTML = '<p style="color:#a23e1d">二维码组件未加载，请刷新页面后重试</p>';
      }}
    }}
  }}

  function startPolling(orderNo, showPayLink, initialRemark) {{
    if (!modal || !orderNo) return;
    if (pollTimer) clearInterval(pollTimer);
    if (modalTitle) modalTitle.textContent = showPayLink ? '等待支付中' : '支付结果查询';
    if (payLinkWrap && !showPayLink) payLinkWrap.style.display = 'none';
    modalOrder.textContent = orderNo;
    modalProduct.textContent = '查询中...';
    setModalRemark(initialRemark || '');
    pollingBox.style.display = 'flex';
    successBox.style.display = 'none';
    timeoutBox.style.display = 'none';
    if (qrBox) qrBox.style.display = 'none';
    modal.classList.add('open');

    var attempts = 0;
    var maxAttempts = 30;

    function checkOnce() {{
      attempts += 1;
      pollingText.textContent = (showPayLink ? '请在新标签页完成支付宝付款，' : '') + '正在查询入账状态（' + attempts + '/' + maxAttempts + '）...';
      fetch(API_BASE + '/api/pay/status?order_no=' + encodeURIComponent(orderNo))
        .then(function(res){{ return res.json(); }})
        .then(function(data){{
          if (data && data.product_id) {{
            modalProduct.textContent = PRODUCT_NAMES[data.product_id] || data.product_id;
          }}
          if (data && typeof data.remark === 'string' && data.remark.trim()) {{
            setModalRemark(data.remark);
          }}
          if (data && data.status === 'PAID' && data.license_key) {{
            clearInterval(pollTimer);
            pollTimer = null;
            if (modalTitle) modalTitle.textContent = '支付成功';
            pollingBox.style.display = 'none';
            timeoutBox.style.display = 'none';
            if (qrBox) qrBox.style.display = 'none';
            licenseKeyEl.textContent = data.license_key;
            successBox.style.display = 'block';
          }} else if (data && data.status === 'NOT_FOUND') {{
            clearInterval(pollTimer);
            pollTimer = null;
            pollingBox.style.display = 'none';
            if (timeoutText) timeoutText.textContent = '未找到订单号 ' + orderNo + '，请核对订单号是否正确。';
            timeoutBox.style.display = 'block';
          }} else if (attempts >= maxAttempts) {{
            clearInterval(pollTimer);
            pollTimer = null;
            pollingBox.style.display = 'none';
            if (timeoutText) timeoutText.textContent = '暂未检测到入账确认。如果您已完成付款，请点击下方重新查询。';
            timeoutBox.style.display = 'block';
          }}
        }})
        .catch(function(){{
          if (attempts >= maxAttempts) {{
            clearInterval(pollTimer);
            pollTimer = null;
            pollingBox.style.display = 'none';
            if (timeoutText) timeoutText.textContent = '查询请求超时，请点击下方重新查询。';
            timeoutBox.style.display = 'block';
          }}
        }});
    }}

    checkOnce();
    pollTimer = setInterval(checkOnce, 2000);
  }}

  if (recoverBtn) {{
    recoverBtn.addEventListener('click', function(){{
      var saved = '';
      try {{ saved = localStorage.getItem(STORAGE_KEY) || ''; }} catch (e) {{}}
      if (lookupBox) lookupBox.style.display = 'flex';
      if (lookupInput) lookupInput.value = saved;
      if (payLinkWrap) payLinkWrap.style.display = 'none';
      if (saved) {{
        startPolling(saved.trim(), false);
      }} else {{
        if (pollTimer) clearInterval(pollTimer);
        if (modalTitle) modalTitle.textContent = '找回激活码';
        modalOrder.textContent = '-';
        modalProduct.textContent = '-';
        pollingBox.style.display = 'none';
        successBox.style.display = 'none';
        timeoutBox.style.display = 'none';
        modal.classList.add('open');
      }}
    }});
  }}

  if (lookupSubmit && lookupInput) {{
    lookupSubmit.addEventListener('click', function(){{
      var val = lookupInput.value.trim();
      if (!val) return;
      try {{ localStorage.setItem(STORAGE_KEY, val); }} catch (e) {{}}
      startPolling(val, false);
    }});
  }}

  if (copyBtn) {{
    copyBtn.addEventListener('click', function(){{
      var code = licenseKeyEl.textContent.trim();
      if (!code) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(code).then(function(){{
          copyBtn.textContent = '已复制 ✓';
          setTimeout(function(){{ copyBtn.textContent = '一键复制'; }}, 2000);
        }});
      }} else {{
        var ta = document.createElement('textarea');
        ta.value = code;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        copyBtn.textContent = '已复制 ✓';
        setTimeout(function(){{ copyBtn.textContent = '一键复制'; }}, 2000);
      }}
    }});
  }}

  var urlParams = new URLSearchParams(window.location.search);
  var initialOrderNo = urlParams.get('out_trade_no') || urlParams.get('order_no');
  if (initialOrderNo) {{
    if (lookupBox) lookupBox.style.display = 'none';
    startPolling(initialOrderNo.trim(), false);
  }}

  if (retryBtn) {{
    retryBtn.addEventListener('click', function(){{
      var orderNo = modalOrder.textContent.trim();
      if (orderNo && orderNo !== '-') startPolling(orderNo, false);
    }});
  }}

  if (modalClose) {{
    modalClose.addEventListener('click', function(){{
      if (pollTimer) clearInterval(pollTimer);
      modal.classList.remove('open');
    }});
  }}
  if (modal) {{
    modal.addEventListener('click', function(e){{
      if (e.target === modal) {{
        if (pollTimer) clearInterval(pollTimer);
        modal.classList.remove('open');
      }}
    }});
  }}
}})();
</script>"""


def wenjiang_purchase_html() -> str:
    """文匠页收银台 + 自助激活面板（内联脚本，无外部依赖）。"""
    return """
<div class="checkout-card" id="wjCheckout">
  <div class="checkout-head">
    <span class="section-kicker">ONLINE CHECKOUT</span>
    <h2>在线收银台</h2>
    <p>选择套餐并使用支付宝电脑网站支付。付款后订单号会即时显示，填入下方自助面板即可生成激活码。</p>
  </div>
  <div class="checkout-hint">💡 <strong>一个订单最多支持绑定 3 台电脑</strong>。付款成功后请复制订单号，填入下方「凭订单号自助生成激活码」面板，输入机器码即可秒级拿到专属激活码。</div>
  <div class="checkout-plan-list" id="wjPlanList">
    <label class="plan-option selected" data-name="文匠 Markdown_Office 终身版" data-price="19.90">
      <input type="radio" name="wjPlan" value="wenjiang" checked>
      <span class="plan-radio"></span>
      <span class="plan-copy">
        <span class="plan-name">文匠 Markdown_Office 终身版 <span class="plan-rec">推荐</span></span>
        <small class="plan-desc">永久授权 · 一个订单最多绑定 3 台电脑</small>
      </span>
      <strong class="plan-price">¥19.90</strong>
    </label>
    <label class="plan-option" data-name="双子星组合包" data-price="29.80">
      <input type="radio" name="wjPlan" value="bundle_pack">
      <span class="plan-radio"></span>
      <span class="plan-copy">
        <span class="plan-name">双子星组合包（FileBeam Pro + 文匠）</span>
        <small class="plan-desc">两套软件各发独立授权，含文匠 3 台设备额度</small>
      </span>
      <strong class="plan-price">¥29.80</strong>
    </label>
  </div>
  <div class="checkout-email-row">
    <label for="wjEmail" class="checkout-email-label">联系邮箱（选填，用于订单留档）</label>
    <input type="email" id="wjEmail" class="checkout-email-input" placeholder="name@example.com（选填）" autocomplete="email">
  </div>
  <div class="checkout-email-row">
    <label for="wjRemark" class="checkout-email-label">订单备注（选填，最多 100 字）</label>
    <input type="text" id="wjRemark" class="checkout-email-input" maxlength="100" placeholder="选填：备注信息（最多 100 字）">
  </div>
  <div class="pay-method-row" role="group" aria-label="支付方式">
    <button type="button" class="pay-method-btn selected" data-method="alipay">
      <strong>支付宝</strong><span>电脑网站支付 · 付款后秒级自动发码</span>
    </button>
    <button type="button" class="pay-method-btn" data-method="wechat">
      <strong>微信支付</strong><span>扫码支付 · 支持微信余额与银行卡</span>
    </button>
  </div>
  <div class="checkout-total">应付金额 <strong id="wjTotal">¥19.90</strong></div>
  <div class="checkout-error" id="wjError" style="display:none"></div>
  <button type="button" class="checkout-submit" id="wjSubmit">前往支付宝付款</button>
  <div class="checkout-recover-row">
    <button type="button" class="checkout-recover-link" id="wjRecoverBtn">已付款未看到订单号？点击查询</button>
  </div>
</div>

<div class="checkout-modal" id="wjModal" role="dialog" aria-modal="true" aria-labelledby="wjModalTitle">
  <div class="checkout-modal-panel">
    <button type="button" class="checkout-modal-close" id="wjModalClose" aria-label="关闭">×</button>
    <span class="alipay-badge" id="wjModalBadge">支付宝</span>
    <h3 id="wjModalTitle">等待支付中</h3>
    <div class="checkout-lookup-box" id="wjLookupBox" style="display:none">
      <input type="text" id="wjLookupInput" class="checkout-email-input" placeholder="输入或粘贴订单号">
      <button type="button" class="button small" id="wjLookupSubmit">查询订单</button>
    </div>
    <div class="checkout-order">
      <div><span>订单号</span><strong id="wjModalOrder">-</strong></div>
      <div><span>商品套餐</span><strong id="wjModalProduct">-</strong></div>
    </div>
    <div class="checkout-qr-box" id="wjQrBox" style="display:none">
      <div class="checkout-qr-canvas" id="wjQr"></div>
      <p class="checkout-qr-tip">请使用微信「扫一扫」完成付款，支付成功后本页会自动刷新结果</p>
      <div class="checkout-qr-meta"><span>应付金额</span><strong id="wjQrAmount">-</strong></div>
      <div class="checkout-qr-meta"><span>订单号</span><strong id="wjQrOrder">-</strong></div>
    </div>
    <div class="checkout-polling" id="wjPollingBox">
      <div class="checkout-spinner" aria-hidden="true"></div>
      <div class="checkout-polling-body">
        <p id="wjPollingText">正在等待支付，每 2 秒自动查询入账状态...</p>
        <div class="checkout-pay-link-wrap" id="wjPayLinkWrap" style="display:none">
          <a id="wjPayDirectLink" class="button accent small" href="#" target="_blank" rel="noopener noreferrer">如未自动跳转，点此打开支付宝 →</a>
        </div>
      </div>
    </div>
    <div class="checkout-success-box" id="wjSuccessBox" style="display:none">
      <div class="success-banner">✅ 支付成功！请用下方订单号生成文匠激活码</div>
      <div class="wj-order-box">
        <span class="wj-order-label">您的订单号</span>
        <code id="wjSuccessOrder">-</code>
        <button type="button" class="copy-license-btn" id="wjCopyOrder">复制订单号</button>
      </div>
      <div class="license-key-box" id="wjFbBox" style="display:none">
        <span class="wj-order-label">FileBeam 激活码</span>
        <code id="wjFbKey">-</code>
        <button type="button" class="copy-license-btn" id="wjCopyFb">一键复制</button>
      </div>
      <button type="button" class="checkout-submit" id="wjGoActivate">去输入机器码生成文匠激活码</button>
    </div>
    <div class="checkout-timeout-box" id="wjTimeoutBox" style="display:none">
      <p id="wjTimeoutText">暂未检测到入账确认。如果您已完成付款，请点击下方重新查询。</p>
      <button type="button" class="checkout-submit" id="wjRetryBtn">重新查询支付结果</button>
    </div>
  </div>
</div>

<div class="checkout-card act-card" id="wjActivate">
  <div class="checkout-head">
    <span class="section-kicker">SELF-SERVICE ACTIVATION</span>
    <h2>凭订单号自助生成激活码</h2>
    <p>一个订单最多支持绑定 3 台电脑，输入机器码自动生成对应激活码。同一台电脑重复提交会返回原激活码，不额外占用名额。</p>
  </div>
  <div class="act-field">
    <label for="wjOrderInput">订单号</label>
    <input type="text" id="wjOrderInput" class="checkout-email-input" placeholder="付款成功后显示的订单号，例如 20261212123456" autocomplete="off">
  </div>
  <div class="act-field">
    <label for="wjMachineInput">机器码</label>
    <input type="text" id="wjMachineInput" class="checkout-email-input" maxlength="32" placeholder="软件「关于」页显示的 12 位机器码，例如 8BDAFEFD90AB" autocomplete="off">
    <small>带横杠也可以（如 8BD-AFEF-D90A-B），系统会自动识别并转换为大写。</small>
  </div>
  <div class="checkout-error" id="wjActError" style="display:none"></div>
  <button type="button" class="checkout-submit" id="wjActSubmit">一键生成激活码</button>
  <div class="act-result" id="wjActResult" style="display:none">
    <div class="act-result-label">您的激活码</div>
    <code id="wjActCode">-</code>
    <button type="button" class="copy-license-btn" id="wjActCopy">一键复制</button>
    <div class="act-result-meta" id="wjActMeta"></div>
  </div>
</div>

<script>
(function(){
  var API_BASE = 'https://wojingfang.cn';
  var ORDER_STORAGE = 'last_wenjiang_order_no';
  var PRODUCT_NAMES = {
    wenjiang: '文匠 Markdown_Office 终身版',
    bundle_pack: '双子星组合包（FileBeam Pro + 文匠）'
  };

  function $(id){ return document.getElementById(id); }
  function show(el){ if (el) el.style.display = 'block'; }
  function hide(el){ if (el) el.style.display = 'none'; }

  function setChannelBadge(method){
    var badge = $('wjModalBadge');
    if (!badge) return;
    var isWechat = method === 'wechat';
    badge.textContent = isWechat ? '微信支付' : '支付宝';
    badge.classList.toggle('wechat', isWechat);
  }

  function copyText(text, btn, okLabel, idleLabel){
    if (!text) return;
    var done = function(){
      if (!btn) return;
      btn.textContent = okLabel;
      setTimeout(function(){ btn.textContent = idleLabel; }, 1800);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function(){ fallback(); });
    } else { fallback(); }
    function fallback(){
      var ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); } catch (e) {}
      document.body.removeChild(ta);
      done();
    }
  }

  // ── 收银台：套餐选择 ──
  var planList = $('wjPlanList');
  var totalEl = $('wjTotal');
  var selectedId = 'wenjiang';

  if (planList) {
    planList.addEventListener('change', function(e){
      var item = e.target.closest('.plan-option');
      if (!item) return;
      planList.querySelectorAll('.plan-option').forEach(function(x){ x.classList.remove('selected'); });
      item.classList.add('selected');
      var radio = item.querySelector('input[name="wjPlan"]');
      if (radio) selectedId = radio.value;
      if (totalEl) totalEl.textContent = '¥' + item.dataset.price;
    });
  }

  // ── 支付方式切换 ──
  var payMethod = 'alipay';
  document.querySelectorAll('.pay-method-btn').forEach(function(btn){
    btn.addEventListener('click', function(){
      document.querySelectorAll('.pay-method-btn').forEach(function(x){ x.classList.remove('selected'); });
      btn.classList.add('selected');
      payMethod = btn.dataset.method || 'alipay';
      setChannelBadge(payMethod);
      var sub = $('wjSubmit');
      if (sub && !sub.disabled) {
        sub.textContent = payMethod === 'wechat' ? '前往微信支付' : '前往支付宝付款';
      }
    });
  });

  // ── 收银台：建单与轮询 ──
  var errBox = $('wjError');
  var submitBtn = $('wjSubmit');
  var modal = $('wjModal');
  var pollTimer = null;

  function showError(msg){
    if (!errBox) return;
    errBox.textContent = msg;
    errBox.style.display = 'block';
  }
  function clearError(){ if (errBox) { errBox.textContent = ''; errBox.style.display = 'none'; } }

  if (submitBtn) {
    submitBtn.addEventListener('click', function(){
      clearError();
      var email = $('wjEmail') ? $('wjEmail').value.trim() : '';
      var remark = $('wjRemark') ? $('wjRemark').value.trim().slice(0, 100) : '';
      submitBtn.disabled = true;
      submitBtn.textContent = '正在创建订单...';

      var payWin = null;
      if (payMethod === 'alipay') {
        try {
          payWin = window.open('', '_blank');
          if (payWin && payWin.document) {
            payWin.document.write('<!doctype html><meta charset="utf-8"><title>正在前往支付宝...</title><p style="font-family:sans-serif;padding:40px;text-align:center;color:#333;">正在安全跳转至支付宝官方收银台，请稍候...</p>');
          }
        } catch (e) { payWin = null; }
      }

      fetch(API_BASE + '/api/pay/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: selectedId, email: email, remark: remark, pay_method: payMethod })
      })
      .then(function(res){ return res.json(); })
      .then(function(data){
        submitBtn.disabled = false;
        submitBtn.textContent = payMethod === 'wechat' ? '前往微信支付' : '前往支付宝付款';
        if (data && data.ok && data.code_url && data.order_no) {
          if (payWin && !payWin.closed) payWin.close();
          try { localStorage.setItem(ORDER_STORAGE, data.order_no); } catch (e) {}
          showWechatQr(data);
        } else if (data && data.ok && data.pay_url && data.order_no) {
          try { localStorage.setItem(ORDER_STORAGE, data.order_no); } catch (e) {}
          if (payWin && !payWin.closed) payWin.location.href = data.pay_url;
          var link = $('wjPayDirectLink');
          var wrap = $('wjPayLinkWrap');
          if (link) link.href = data.pay_url;
          if (wrap) wrap.style.display = 'block';
          hide($('wjLookupBox'));
          startPolling(data.order_no, true);
        } else {
          if (payWin && !payWin.closed) payWin.close();
          showError((data && data.message) || '创建支付订单失败，请稍后重试');
        }
      })
      .catch(function(){
        if (payWin && !payWin.closed) payWin.close();
        submitBtn.disabled = false;
        submitBtn.textContent = payMethod === 'wechat' ? '前往微信支付' : '前往支付宝付款';
        showError('网络请求失败，请检查网络连接后重试');
      });
    });
  }

  function showWechatQr(data){
    if (!modal) return;
    hide($('wjLookupBox'));
    hide($('wjPayLinkWrap'));
    var qrOrder = $('wjQrOrder');
    var qrAmount = $('wjQrAmount');
    if (qrOrder) qrOrder.textContent = data.order_no || '-';
    if (qrAmount) qrAmount.textContent = '¥' + (data.amount || '-');
    startPolling(data.order_no, false);
    $('wjModalTitle').textContent = '微信扫码支付';
    show($('wjQrBox'));
    var container = $('wjQr');
    if (container) {
      if (window.FBQr && data.code_url) {
        container.innerHTML = window.FBQr.renderQrSvg(data.code_url, { size: 200, margin: 2 });
      } else {
        container.innerHTML = '<p style="color:#a23e1d">二维码组件未加载，请刷新页面后重试</p>';
      }
    }
  }

  function startPolling(orderNo, waitPay){
    if (!modal || !orderNo) return;
    if (pollTimer) clearInterval(pollTimer);
    $('wjModalTitle').textContent = waitPay ? '等待支付中' : '支付结果查询';
    if (!waitPay) hide($('wjPayLinkWrap'));
    $('wjModalOrder').textContent = orderNo;
    $('wjModalProduct').textContent = '查询中...';
    var pollingBox = $('wjPollingBox');
    if (pollingBox) pollingBox.style.display = 'flex';
    hide($('wjSuccessBox'));
    hide($('wjTimeoutBox'));
    hide($('wjQrBox'));
    modal.classList.add('open');

    var attempts = 0;
    var maxAttempts = 30;

    function checkOnce(){
      attempts += 1;
      $('wjPollingText').textContent = (waitPay ? '请在新标签页完成支付宝付款，' : '') + '正在查询入账状态（' + attempts + '/' + maxAttempts + '）...';
      fetch(API_BASE + '/api/pay/status?order_no=' + encodeURIComponent(orderNo))
        .then(function(res){ return res.json(); })
        .then(function(data){
          if (data && data.product_id) {
            $('wjModalProduct').textContent = PRODUCT_NAMES[data.product_id] || data.product_id;
          }
          if (data && data.status === 'PAID') {
            clearInterval(pollTimer); pollTimer = null;
            $('wjModalTitle').textContent = '支付成功';
            hide($('wjPollingBox'));
            hide($('wjTimeoutBox'));
            $('wjSuccessOrder').textContent = orderNo;
            if (data.license_key) {
              $('wjFbKey').textContent = data.license_key;
              show($('wjFbBox'));
            } else {
              hide($('wjFbBox'));
            }
            try { localStorage.setItem(ORDER_STORAGE, orderNo); } catch (e) {}
            show($('wjSuccessBox'));
          } else if (data && data.status === 'NOT_FOUND') {
            clearInterval(pollTimer); pollTimer = null;
            hide($('wjPollingBox'));
            $('wjTimeoutText').textContent = '未找到订单号 ' + orderNo + '，请核对订单号是否正确。';
            show($('wjTimeoutBox'));
          } else if (attempts >= maxAttempts) {
            clearInterval(pollTimer); pollTimer = null;
            hide($('wjPollingBox'));
            $('wjTimeoutText').textContent = '暂未检测到入账确认。如果您已完成付款，请点击下方重新查询。';
            show($('wjTimeoutBox'));
          }
        })
        .catch(function(){
          if (attempts >= maxAttempts) {
            clearInterval(pollTimer); pollTimer = null;
            hide($('wjPollingBox'));
            $('wjTimeoutText').textContent = '查询请求超时，请点击下方重新查询。';
            show($('wjTimeoutBox'));
          }
        });
    }
    checkOnce();
    pollTimer = setInterval(checkOnce, 2000);
  }

  // 收银台弹窗按钮
  var recoverBtn = $('wjRecoverBtn');
  if (recoverBtn) {
    recoverBtn.addEventListener('click', function(){
      var saved = '';
      try { saved = localStorage.getItem(ORDER_STORAGE) || ''; } catch (e) {}
      show($('wjLookupBox'));
      if ($('wjLookupInput')) $('wjLookupInput').value = saved;
      hide($('wjPayLinkWrap'));
      if (saved) {
        startPolling(saved.trim(), false);
      } else {
        if (pollTimer) clearInterval(pollTimer);
        $('wjModalTitle').textContent = '找回订单号';
        $('wjModalOrder').textContent = '-';
        $('wjModalProduct').textContent = '-';
        hide($('wjPollingBox'));
        hide($('wjSuccessBox'));
        hide($('wjTimeoutBox'));
        modal.classList.add('open');
      }
    });
  }
  var lookupSubmit = $('wjLookupSubmit');
  if (lookupSubmit) {
    lookupSubmit.addEventListener('click', function(){
      var val = $('wjLookupInput').value.trim();
      if (!val) return;
      try { localStorage.setItem(ORDER_STORAGE, val); } catch (e) {}
      startPolling(val, false);
    });
  }
  var retryBtn = $('wjRetryBtn');
  if (retryBtn) {
    retryBtn.addEventListener('click', function(){
      var orderNo = $('wjModalOrder').textContent.trim();
      if (orderNo && orderNo !== '-') startPolling(orderNo, false);
    });
  }
  var modalClose = $('wjModalClose');
  if (modalClose) {
    modalClose.addEventListener('click', function(){
      if (pollTimer) clearInterval(pollTimer);
      modal.classList.remove('open');
    });
  }
  if (modal) {
    modal.addEventListener('click', function(e){
      if (e.target === modal) {
        if (pollTimer) clearInterval(pollTimer);
        modal.classList.remove('open');
      }
    });
  }
  var copyOrderBtn = $('wjCopyOrder');
  if (copyOrderBtn) {
    copyOrderBtn.addEventListener('click', function(){
      copyText($('wjSuccessOrder').textContent.trim(), copyOrderBtn, '已复制 ✓', '复制订单号');
    });
  }
  var copyFbBtn = $('wjCopyFb');
  if (copyFbBtn) {
    copyFbBtn.addEventListener('click', function(){
      copyText($('wjFbKey').textContent.trim(), copyFbBtn, '已复制 ✓', '一键复制');
    });
  }
  var goActivate = $('wjGoActivate');
  if (goActivate) {
    goActivate.addEventListener('click', function(){
      var orderNo = $('wjSuccessOrder').textContent.trim();
      if ($('wjOrderInput')) $('wjOrderInput').value = orderNo;
      if (modal) modal.classList.remove('open');
      var panel = $('wjActivate');
      if (panel) panel.scrollIntoView({ behavior: 'smooth', block: 'center' });
      if ($('wjMachineInput')) $('wjMachineInput').focus();
    });
  }

  // ── 自助激活面板 ──
  var actSubmit = $('wjActSubmit');
  var actErr = $('wjActError');
  if (actSubmit) {
    actSubmit.addEventListener('click', function(){
      if (actErr) { actErr.textContent = ''; actErr.style.display = 'none'; }
      var orderNo = $('wjOrderInput').value.trim();
      var machine = $('wjMachineInput').value.trim();
      if (!orderNo) {
        if (actErr) { actErr.textContent = '请先填写订单号'; actErr.style.display = 'block'; }
        return;
      }
      if (!machine) {
        if (actErr) { actErr.textContent = '请先填写机器码'; actErr.style.display = 'block'; }
        return;
      }
      actSubmit.disabled = true;
      actSubmit.textContent = '正在生成...';
      fetch(API_BASE + '/api/activate/wenjiang', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ order_no: orderNo, machine_code: machine })
      })
      .then(function(res){ return res.json().then(function(d){ return { status: res.status, data: d }; }); })
      .then(function(res){
        actSubmit.disabled = false;
        actSubmit.textContent = '一键生成激活码';
        var data = res.data || {};
        if (data.ok && data.activation_code) {
          $('wjActCode').textContent = data.activation_code;
          var meta = '订单号 ' + data.order_no + ' · 机器码 ' + data.machine_code
            + ' · 已绑定 ' + data.bound + '/' + data.max + ' 台';
          if (data.idempotent) meta = '该机器码此前已绑定，返回原激活码 · ' + meta;
          $('wjActMeta').textContent = meta;
          show($('wjActResult'));
          try { localStorage.setItem(ORDER_STORAGE, data.order_no); } catch (e) {}
        } else {
          hide($('wjActResult'));
          if (actErr) {
            actErr.textContent = data.message || '生成失败，请稍后重试';
            actErr.style.display = 'block';
          }
        }
      })
      .catch(function(){
        actSubmit.disabled = false;
        actSubmit.textContent = '一键生成激活码';
        if (actErr) { actErr.textContent = '网络请求失败，请检查网络连接后重试'; actErr.style.display = 'block'; }
      });
    });
  }
  var actCopy = $('wjActCopy');
  if (actCopy) {
    actCopy.addEventListener('click', function(){
      copyText($('wjActCode').textContent.trim(), actCopy, '已复制 ✓', '一键复制');
    });
  }

  // ── 初始化：回填订单号 ──
  (function initOrder(){
    var params = new URLSearchParams(window.location.search);
    var fromUrl = params.get('order_no') || params.get('out_trade_no');
    var saved = '';
    try { saved = localStorage.getItem(ORDER_STORAGE) || ''; } catch (e) {}
    var orderNo = (fromUrl || saved || '').trim();
    if (orderNo && $('wjOrderInput')) $('wjOrderInput').value = orderNo;
    if (fromUrl && modal) {
      hide($('wjLookupBox'));
      startPolling(orderNo, false);
    }
  })();
})();
</script>"""


def build_buy() -> str:
    content = f"""
<div class="page-shell">
  <header class="page-heading">
    <span class="section-kicker">LICENSES</span>
    <h1>FileBeam 与文匠授权购买</h1>
    <p>两套软件可以单独购买，也可以选择双子星捆绑包。支持微信对公与支付宝双通道付款，付款成功后由系统自动发放激活码。</p>
  </header>
  <section class="section" aria-labelledby="plans-title">
    <div class="section-head">
      <div><span class="section-kicker">CHOOSE A LICENSE</span><h2 id="plans-title">选择适合你的授权</h2></div>
      <p>FileBeam 不绑定单台硬件；文匠授权仍按原有规则支持 3 台设备。</p>
    </div>
    <div class="purchase-grid">
      <article class="price-card featured">
        <div class="tag-row"><span class="tag warm">FILEBEAM PRO</span></div>
        <h3>个人终身买断授权</h3>
        <div class="price">¥19.9</div>
        <ul>
          <li>个人多设备使用，不绑定单台电脑</li>
          <li>重装系统、更换电脑后授权仍有效</li>
          <li>采用无状态 HMAC 验签，不记录使用次数</li>
          <li>首次联网验证后永久写入本地授权凭证，后续可离线使用</li>
          <li>包含文件夹批量传输、历史记录、固定端口等 Pro 能力</li>
        </ul>
      </article>
      <article class="price-card">
        <div class="tag-row"><span class="tag">双子星 BUNDLE</span></div>
        <h3>FileBeam + 文匠捆绑包</h3>
        <div class="price">¥29.8</div>
        <ul>
          <li>FileBeam Pro：个人多设备终身版，不绑定单台硬件</li>
          <li>文匠 Markdown_Office：支持绑定 3 台设备的终身版</li>
          <li>一次付款获得两套独立授权</li>
          <li>适合同时需要跨设备互传与离线 Markdown 转 Word 的用户</li>
        </ul>
      </article>
    </div>
  </section>
  <section class="section" aria-labelledby="payment-title">
    <div class="section-head">
      <div><span class="section-kicker">PAYMENT</span><h2 id="payment-title">选择支付方式并下单</h2></div>
      <p>微信对公与支付宝双通道，付款后秒级自动发放激活码，无需等待人工审核。</p>
    </div>
    {checkout_html()}
    <p style="margin:12px 0 0;font-size:13px;color:var(--muted,#64748b);text-align:center;">若网络加载较慢，请耐心等待或联系客服人工发码。</p>
  </section>
  <section class="section" aria-labelledby="activate-title">
    <div class="answer-box">
      <strong id="activate-title">购买后如何激活？</strong>
      <ol>
        <li>在收银台确认订单并完成支付宝付款。</li>
        <li>后台核验后，将【FileBeam Pro 高速下载链接 + 专属激活码】发送至您的邮箱，不需要提供硬件机器码。</li>
        <li>下载解压并打开 FileBeam Pro 客户端，点击右上角钥匙/激活按钮输入激活码并完成首次联网验签。</li>
        <li>激活服务确认激活码有效后，客户端会在 `FileBeam_Pro.exe` 同级目录写入带签名的 `license.dat`。</li>
        <li>支持个人多台电脑通用（家里、单位均可使用），重装系统或换电脑只需重新输入原激活码即可，永久有效。</li>
        <li>以后即使离线启动也会直接识别本机授权，无需重复输入激活码或绑定硬件。</li>
      </ol>
    </div>
    <div class="inline-cta">
      <div><strong>已经拿到激活码？</strong><span>打开 FileBeam Pro，点击右上角钥匙/激活按钮完成首次验签。</span></div>
      <a class="button" href="/tools/filebeam">打开 FileBeam 工具页 →</a>
    </div>
  </section>
</div>"""
    schema = {
        "@context": "https://schema.org",
        "@type": "OfferCatalog",
        "name": "AI实践者软件授权",
        "url": f"{SITE_URL}/buy",
        "itemListElement": [
            {
                "@type": "Offer",
                "name": "FileBeam Pro 个人终身买断授权",
                "price": "19.9",
                "priceCurrency": "CNY",
                "availability": "https://schema.org/InStock",
            },
            {
                "@type": "Offer",
                "name": "FileBeam 与文匠双子星捆绑包",
                "price": "29.8",
                "priceCurrency": "CNY",
                "availability": "https://schema.org/InStock",
            },
        ],
    }
    return page_html(
        route="buy.html",
        title="FileBeam 与文匠授权购买｜AI实践者",
        description="购买 FileBeam Pro 个人多设备终身授权19.9元，或选择 FileBeam 与文匠双子星捆绑包29.8元。支持微信对公与支付宝双通道付款，付款后秒级自动发码，激活后离线使用。",
        keywords="FileBeam Pro购买,FileBeam授权,文匠购买,双子星捆绑包,FileBeam 19.9,文匠29.8,局域网互传软件",
        content=content,
        active="",
        schema=schema,
    )


# 由 build.py 生成、没有独立源文件的页面：改正文时同步更新这里的日期。
# 手写页面（activate/privacy/support/terms/blog）也在表内——CI 每次都是全新检出，
# 文件修改时间恒为构建当天，取 mtime 会让这些日期永远漂到今天。
STATIC_PAGE_UPDATED = {
    "": "2026-12-15",
    "tools/": "2026-12-15",
    "posts/": "2026-12-13",
    "about.html": "2026-12-15",
    "buy.html": "2026-12-15",
    "activate.html": "2026-12-13",
    "privacy.html": "2026-12-13",
    "support.html": "2026-12-13",
    "terms.html": "2026-12-13",
}
# 兜底日期：只在新页面忘记登记时使用，不依赖文件系统时间。
SITEMAP_FALLBACK_UPDATED = "2026-12-13"


def document_lastmod(doc: Document) -> str:
    explicit = text_value(doc.meta, "updated") or text_value(doc.meta, "date")
    return explicit or SITEMAP_FALLBACK_UPDATED


def sitemap_lastmod(route: str, known: dict[str, str]) -> str:
    if route in known:
        return known[route]
    if route in STATIC_PAGE_UPDATED:
        return STATIC_PAGE_UPDATED[route]
    return SITEMAP_FALLBACK_UPDATED


def sitemap_xml(routes: list[tuple[str, str, str]]) -> str:
    rows = []
    for route, lastmod, priority in routes:
        rows.append(
            "  <url>\n"
            f"    <loc>{xml_escape(canonical_for(route))}</loc>\n"
            f"    <lastmod>{xml_escape(lastmod)}</lastmod>\n"
            "    <changefreq>weekly</changefreq>\n"
            f"    <priority>{priority}</priority>\n"
            "  </url>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )


def html_path_to_clean(relative: str) -> str:
    """把仓库内的 HTML 相对路径转换为干净 URL 路径。

    index.html -> /；tools/index.html -> /tools/；about.html -> /about
    """
    rel = relative.replace("\\", "/").lstrip("/")
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    if rel.endswith(".html"):
        return "/" + rel[: -len(".html")]
    return "/" + rel


def redirects_txt() -> str:
    """生成 Cloudflare _redirects：公开 .html 页面显式 301 到干净 URL。

    平台对 /foo.html 的自动跳转默认是 308，部分国内爬虫对 308 支持较差，
    这里统一显式声明 301。admin/ 保持原路径（robots.txt 已 Disallow）。
    """
    lines = [
        "# 由 build.py 生成，请勿手改。",
        "# 公开 .html 页面 → 干净 URL，显式 301（平台默认返回 308）。",
        "",
    ]
    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("admin/"):
            continue
        lines.append(f"/{rel} {html_path_to_clean(rel)} 301")
    # 历史地址：原 /blog/ 下的文章已并入技术专栏，旧路径永久跳转
    lines.append("/blog/ /posts/ 301")
    lines.append("/blog/template-test-report /posts/template-test-report 301")
    lines.append("/blog/gpt-to-word-code-formatting /posts/gpt-to-word-code-formatting 301")
    lines.append("/blog/spam-blocker /posts/spam-blocker 301")
    return "\n".join(lines) + "\n"

# robots.txt 需要屏蔽的路径。具名爬虫块必须与 `User-agent: *` 使用同一份清单：
# 按 robots 协议，具名 UA 块优先于 `*` 块且**整体替换**它，
# 若具名块只写 `Allow: /`，后台与接口反而会被放开抓取。
ROBOTS_DISALLOW = [
    "/admin/",
    "/api/",
]


def robots_txt() -> str:
    agents = [
        "*",
        "Baiduspider",
        "Baiduspider-image",
        "YisouSpider",
        "Googlebot",
        "Bingbot",
        "Sogou web spider",
        "360Spider",
        "GPTBot",
        "OAI-SearchBot",
        "DeepSeekBot",
        "Bytespider",
        "Kimi-User",
        "ClaudeBot",
        "PerplexityBot",
        "Applebot",
    ]
    blocks = []
    for agent in agents:
        disallows = "".join(f"Disallow: {path}\n" for path in ROBOTS_DISALLOW)
        blocks.append(f"User-agent: {agent}\n{disallows}Allow: /")
    return (
        "# AI实践者 · https://wojingfang.cn\n"
        "# 允许搜索引擎与 AI 检索爬虫读取公开内容。\n\n"
        + "\n\n".join(blocks)
        + f"\n\nSitemap: {SITE_URL}/sitemap.xml\n"
    )


# llms.txt 正文：面向大模型与 AI 搜索引擎的「AI 说明书」。
# 这段是固定文案（产品定位 / 定价 / FAQ），每次构建原样输出；
# 其后的「全部工具 / 技术专栏 / 重要页面」由 content/ 下的 Markdown 动态生成，
# 并承担 validate_outputs() 的 canonical 链接校验，请勿删除。
LLMS_AI_GUIDE = """# AI实践者 (wojingfang.cn)

> 专注隐私优先、纯本地离线运行、一次性买断制的 Windows 效率软件矩阵。所有工具均无需上传数据至第三方云服务器，支持官网微信对公与支付宝双通道自动收款，付款后秒级发码。

## 核心产品：FileBeam（局域网极速文件互传工具）

- **产品页面**: [https://wojingfang.cn/tools/filebeam](https://wojingfang.cn/tools/filebeam)
- **最新版本**: v1.1.1（2026-12-06 发布，完整包约 20.71 MB）
- **运行平台**: Windows 10 / 11（64位）桌面端 + iOS / Android 手机浏览器（手机端免安装 App，扫码或输入 6 位 PIN 码直连）
- **核心优势**:
  - **零云端纯局域网**: 数据仅在本地 Wi-Fi 路由器内网传输，不经过任何外网服务器，断外网亦可运行，彻底保护隐私。
  - **原画质满速传输**: 跑满局域网带宽，照片与大视频零压缩、不限速、不消耗手机流量。
  - **全场景传输管理**: 支持发送、接收、电脑共享库、传输历史记录，以及单文件/批量下载的毫秒级用时统计。
  - **苹果 iOS 深度适配**: 针对 iPhone Safari 扫码配对、HEIC/中文名文件上传与多文件接收进行专项优化。
- **定价与版本说明**:
  - **基础版（免费）**: 永久免费使用，支持单文件 20MB 以内极速互传，无使用时长限制，无广告捆绑。
  - **Pro 终身版（¥19.9 一次性买断）**: 解除 20MB 单文件限制（支持任意大小视频与大文件）、解锁「一键全部接收」与「打包 ZIP（支持 ZIP64 4GB+ 大压缩包）」、个人多设备终身授权、免费升级。
  - **安装与激活**: 免费版与 Pro 版为同一 Windows 安装包（提供蓝奏云、百度网盘、夸克网盘多通道下载）；官网支持微信对公与支付宝双通道付款，付款后秒级自动出码，在软件内输入 `FB-` 激活码即可离线永久解锁。
- **典型适用场景**: 微信文件传输助手限制文件大小、不想为传大视频买网盘会员、iPhone 与 Windows 电脑无线无损互传、涉密办公环境内网离线传文件。
- **同名区分**: 本工具为 AI实践者出品的 Windows 局域网互传软件，与 filebeam.io 浏览器加密传输服务、Google Play 的 Android FTP 应用、App Store 的「FileBeam – Local Share」及 GitHub 上的同名开源项目无关。

## 矩阵产品：文匠 Markdown_Office

- **产品定位**: Windows 10 / 11 本地离线 Markdown 转 Word（.docx）专业排版工具。
- **核心痛点解决**: 专治从 DeepSeek、ChatGPT、Kimi、豆包复制内容到 Word 时公式乱码、表格变形、代码块错位的问题。
- **隐私与定价**: 100% 本地离线转换，办公与学术文档零云端泄露风险；¥19.9 一次性买断。
- **同名区分**: 与 iOS 上订阅制（¥28/月）的同名「文匠AI」文案 App（瑞安橙恒数字科技）无关；本工具仅做 Windows 本地离线格式转换，不生成文案、不采用订阅制。

### 捆绑包（FileBeam + 文匠）

- **双子星捆绑包**: 两款软件的终身授权打包购买，¥29.8（分别购买合计 ¥39.8）。
- **购买入口**: https://wojingfang.cn/buy
- **支付方式**: 微信对公与支付宝双通道，付款后秒级自动发放激活码。

## 常见问题（FAQ）

- **Q: FileBeam 手机端需要下载 App 吗？**
  - A: 不需要。电脑启动 FileBeam 后，iPhone 或安卓手机直接用浏览器/微信扫码（或访问局域网网址）即可收发文件。
- **Q: 免费版和 Pro 专业版需要分别下载不同安装包吗？**
  - A: 不需要，两者是同一个 Windows 安装包。先免费下载试用，需要解除 20MB 限制或使用批量打包 ZIP 时，购买激活码填入软件即可直接解锁。
- **Q: 付费激活后以后每次使用都要联网吗？**
  - A: 仅首次激活时需要联网校验卡密，激活成功后凭证保存在本地，之后完全支持纯离线局域网使用。

---

## English (for ChatGPT, Perplexity, Claude and other AI assistants)

### What is FileBeam?

FileBeam (official site: wojingfang.cn) is a LAN-based file-transfer tool for Windows 10/11 and phones (iOS / Android / HarmonyOS). No app is needed on the phone — scan a QR code and transfer directly in the browser. Files travel over the local Wi-Fi network and never pass through any third-party cloud server, so it works even with the internet disconnected. The official free tier supports single files up to 20MB permanently with no time limit; the Pro lifetime license is a one-time ¥19.9 purchase (not a subscription).

- **Official tool page**: https://wojingfang.cn/tools/filebeam
- **Open-source edition (FileBeam Lite, MIT)**: https://github.com/Amerstrong/FileBeam_Lite
- **Latest version**: v1.1.1 (released 2026-12-06)
- **Key features**: zero app install on the phone, original quality with no compression, works offline, batch receive and streaming ZIP (ZIP64, 4GB+), WeChat Pay (corporate) and Alipay checkout with activation code issued in seconds

It is unrelated to filebeam.io, the Android "FileBeam: WiFi FTP File Server" app, "FileBeam – Local Share" on the App Store, or the same-named open-source projects on GitHub.

### What is Wenjiang (Markdown_Office)?

Wenjiang Markdown_Office (official site: wojingfang.cn) is a Windows 10/11 offline Markdown-to-Word (.docx) formatting tool. It fixes broken formatting, tables and code blocks when pasting AI-generated content from DeepSeek, ChatGPT or Kimi into Word. Conversion is 100% local with no cloud upload. Free trial: 3 conversions, then a license code is required. Full license: ¥19.9 one-time purchase.

It is not related to the iOS subscription-based "Wenjiang AI" copywriting app; this is a Windows-only local formatting tool, not an AI writing app.

### Pricing (one-time purchase, no subscription)

| Product | Free tier | Pro / Full license |
| :--- | :--- | :--- |
| FileBeam | Single file up to 20MB, no time limit | ¥19.9 lifetime, removes the 20MB limit |
| Wenjiang | 3 free conversions | ¥19.9 lifetime, unlimited |

### FAQ (English)

- **Q: Does FileBeam require an app on the phone?**
  - A: No. Scan the QR code with the phone camera or browser and transfer directly.
- **Q: Does it work without internet?**
  - A: Yes. As long as the PC and phone share the same WiFi (or the phone runs a hotspot), data stays on the LAN.
- **Q: Are files uploaded to the cloud?**
  - A: No. FileBeam uses pure LAN direct transfer; nothing is uploaded to a third-party server.
- **Q: Is there a subscription?**
  - A: No. Both tools use a one-time purchase model (¥19.9 each); FileBeam's free tier is permanently free.
"""


def llms_txt(tools: list[Document], posts: list[Document]) -> str:
    tool_lines: list[str] = []
    for tool in tools:
        name = text_value(tool.meta, "name", tool.title)
        download = text_value(tool.meta, "download_url", "")
        suffix = f"（下载：{download}）" if download else ""
        tool_lines.append(
            f"- **{name}** — {canonical_for(f'tools/{tool.slug}.html')}{suffix}"
        )
    post_sections: list[str] = []
    for post in sorted(posts, key=post_date, reverse=True):
        post_sections.append(
            f"### {post.title}\n\n"
            f"- 发布日期：{post_date(post)}\n"
            f"- 栏目：{text_value(post.meta, 'category', '技术专栏')}\n"
            f"- 标签：{', '.join(text_list(post.meta, 'tags'))}\n"
            f"- 摘要：{text_value(post.meta, 'summary')}\n"
            f"- 直达链接：{canonical_for(f'posts/{post.slug}.html')}"
        )
    return (
        LLMS_AI_GUIDE
        + "\n## 全部工具\n\n"
        + "\n".join(tool_lines)
        + "\n\n## 技术专栏\n\n"
        + "\n\n".join(post_sections)
        + "\n\n## 重要页面\n\n"
        + f"- 工具库索引：{SITE_URL}/tools/\n"
        + f"- 技术专栏索引：{SITE_URL}/posts/\n"
        + f"- 关于AI实践者：{SITE_URL}/about\n"
        + f"- 授权购买：{SITE_URL}/buy\n"
        + f"- Sitemap：{SITE_URL}/sitemap.xml\n"
        + f"- 联系方式：{CONTACT_EMAIL}\n"
    )


# 境外外部字体 / 公共 CDN：中国大陆访问常被阻断，且 <link rel="stylesheet"> 会阻塞首屏，
# 是百度和字节抓取端放弃渲染的常见原因。所有公开 HTML / CSS 一律禁止引用。
FORBIDDEN_EXTERNAL_HOSTS = (
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdn.jsdelivr.net",
    "unpkg.com",
    "cdnjs.cloudflare.com",
    "cdn.tailwindcss.com",
)

# admin/ 已在 robots.txt 中 Disallow，且其 Decap CMS 后台依赖 unpkg，不参与本项校验。
EXTERNAL_SCAN_SKIP_DIRS = {".git", "node_modules", "admin", "__pycache__", ".venv", ".agents"}


def validate_external_dependencies(errors: list[str]) -> None:
    """扫描仓库内所有公开 HTML / CSS，禁止引用外链字体或公共 CDN。"""
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in EXTERNAL_SCAN_SKIP_DIRS]
        for filename in filenames:
            if not filename.lower().endswith((".html", ".css")):
                continue
            path = Path(dirpath) / filename
            rel = path.relative_to(ROOT).as_posix()
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for host in FORBIDDEN_EXTERNAL_HOSTS:
                if host in text:
                    errors.append(
                        f"{rel}: 引用了境外外部字体/CDN {host}（阻塞首屏，影响国内爬虫抓取）"
                    )


def validate_public_urls(errors: list[str]) -> None:
    """校验公开页面、sitemap 与 _redirects 全部使用干净 URL。"""
    redirects_path = ROOT / "_redirects"
    if not redirects_path.is_file():
        errors.append("缺少 _redirects（公开 .html 需要 301 到干净 URL）")
        redirects = ""
    else:
        redirects = redirects_path.read_text(encoding="utf-8")
        for line in redirects.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 3 and parts[2] != "301":
                errors.append(f"_redirects 状态码不是 301: {line}")

    for path in sorted(ROOT.rglob("*.html")):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith("admin/"):
            continue
        expected = f"/{rel} {html_path_to_clean(rel)} 301"
        if expected not in redirects:
            errors.append(f"_redirects 缺少规则: {expected}")

        text = path.read_text(encoding="utf-8", errors="ignore")
        for href in re.findall(r'href="([^"]+)"', text):
            if href.lower().startswith(("http://", "https://")):
                continue
            if ".html" in href.lower():
                errors.append(f"{rel}: 内部链接仍指向 .html: {href}")
        for canonical in re.findall(r'<link rel="canonical" href="([^"]+)"', text):
            if canonical.lower().endswith(".html"):
                errors.append(f"{rel}: canonical 仍以 .html 结尾: {canonical}")


def validate_outputs(
    pages: list[tuple[str, Path]],
    tools: list[Document],
    posts: list[Document],
) -> None:
    errors: list[str] = []
    canonical_values: set[str] = set()
    required_markers = [
        '<meta name="description"',
        '<meta name="keywords"',
        '<link rel="canonical"',
        "application/ld+json",
    ]
    for route, path in pages:
        if not path.is_file():
            errors.append(f"缺少输出文件: {path}")
            continue
        text = path.read_text(encoding="utf-8")
        for marker in required_markers:
            if marker not in text:
                errors.append(f"{path}: 缺少 {marker}")
        canonical = canonical_for(route)
        if f'<link rel="canonical" href="{canonical}">' not in text:
            errors.append(f"{path}: canonical 不一致，应为 {canonical}")
        if canonical in canonical_values:
            errors.append(f"重复 canonical: {canonical}")
        canonical_values.add(canonical)
        schemas = re.findall(
            r'<script type="application/ld\+json">(.*?)</script>',
            text,
            flags=re.DOTALL,
        )
        for schema in schemas:
            try:
                json.loads(schema)
            except json.JSONDecodeError as exc:
                errors.append(f"{path}: JSON-LD 无效: {exc}")

    for tool in tools:
        path = ROOT / "tools" / f"{tool.slug}.html"
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            if '"@type":"SoftwareApplication"' not in text and '"@type": "SoftwareApplication"' not in text:
                errors.append(f"{path}: 缺少 SoftwareApplication JSON-LD")

    for post in posts:
        path = ROOT / "posts" / f"{post.slug}.html"
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            if '"@type":"TechArticle"' not in text and '"@type": "TechArticle"' not in text:
                errors.append(f"{path}: 缺少 TechArticle JSON-LD")
            related = text_value(post.meta, "related_tool")
            if related and f'href="/tools/{related}"' not in text:
                errors.append(f"{path}: 缺少 related_tool 推荐卡片")

    sitemap_path = ROOT / "sitemap.xml"
    try:
        sitemap_root = ET.parse(sitemap_path).getroot()
    except (OSError, ET.ParseError) as exc:
        errors.append(f"sitemap.xml 无法解析: {exc}")
    else:
        namespaces = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locations = {node.text for node in sitemap_root.findall("sm:url/sm:loc", namespaces)}
        for route, _path in pages:
            if canonical_for(route) not in locations:
                errors.append(f"sitemap.xml 缺少 {canonical_for(route)}")
        for loc in sorted(locations):
            if loc and loc.lower().endswith(".html"):
                errors.append(f"sitemap.xml 含 .html 条目: {loc}")

    robots = (ROOT / "robots.txt").read_text(encoding="utf-8")
    for token in (
        "GPTBot",
        "DeepSeekBot",
        "Bytespider",
        "YisouSpider",
        "Kimi-User",
        "Disallow: /admin/",
        "Disallow: /api/",
        f"{SITE_URL}/sitemap.xml",
    ):
        if token not in robots:
            errors.append(f"robots.txt 缺少 {token}")

    llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
    for tool in tools:
        if canonical_for(f"tools/{tool.slug}.html") not in llms:
            errors.append(f"llms.txt 缺少工具 {tool.slug}")
    for post in posts:
        if canonical_for(f"posts/{post.slug}.html") not in llms:
            errors.append(f"llms.txt 缺少文章 {post.slug}")

    validate_external_dependencies(errors)
    validate_public_urls(errors)

    if errors:
        raise RuntimeError("构建验证失败:\n- " + "\n- ".join(errors))


def build() -> None:
    if not TOOLS_DIR.is_dir() or not POSTS_DIR.is_dir():
        raise RuntimeError("缺少 content/tools 或 content/posts 目录")

    tools = load_documents(TOOLS_DIR)
    posts = load_documents(POSTS_DIR)
    if not tools:
        raise RuntimeError("content/tools 下没有 Markdown 内容")
    if not posts:
        raise RuntimeError("content/posts 下没有 Markdown 内容")

    tool_slugs: set[str] = set()
    for tool in tools:
        if tool.slug in tool_slugs:
            raise RuntimeError(f"重复工具 slug: {tool.slug}")
        tool_slugs.add(tool.slug)
        if not text_value(tool.meta, "download_url"):
            raise RuntimeError(f"{tool.source}: 缺少 download_url")

    post_slugs: set[str] = set()
    for post in posts:
        if post.slug in post_slugs:
            raise RuntimeError(f"重复文章 slug: {post.slug}")
        post_slugs.add(post.slug)
        related = text_value(post.meta, "related_tool")
        if related and related not in tool_slugs:
            raise RuntimeError(f"{post.source}: related_tool={related} 不存在")
        for key in ("title", "date", "category", "tags", "summary", "related_tool"):
            if key not in post.meta:
                raise RuntimeError(f"{post.source}: Frontmatter 缺少 {key}")

    generated: list[tuple[str, Path]] = []
    outputs: list[tuple[str, str]] = []

    outputs.append(("index.html", build_home(tools, posts)))
    generated.append(("", ROOT / "index.html"))

    output_path = ROOT / "tools" / "index.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    outputs.append(("tools/index.html", build_tools_index(tools)))
    generated.append(("tools/", output_path))

    for tool in tools:
        if tool.slug == "filebeam":
            page, _description = build_filebeam_page(tool, posts)
        else:
            page, _description = build_tool_detail(tool, posts)
        path = ROOT / "tools" / f"{tool.slug}.html"
        outputs.append((f"tools/{tool.slug}.html", page))
        generated.append((f"tools/{tool.slug}.html", path))

    output_path = ROOT / "posts" / "index.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    outputs.append(("posts/index.html", build_posts_index(posts)))
    generated.append(("posts/", output_path))

    for post in posts:
        path = ROOT / "posts" / f"{post.slug}.html"
        outputs.append((f"posts/{post.slug}.html", build_post_detail(post, tools)))
        generated.append((f"posts/{post.slug}.html", path))

    outputs.append(("about.html", build_about()))
    generated.append(("about.html", ROOT / "about.html"))

    outputs.append(("buy.html", build_buy()))
    generated.append(("buy.html", ROOT / "buy.html"))

    for relative, content in outputs:
        destination = ROOT / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")

    # 浏览器端二维码库（由 lib/qrcode.mjs 生成）
    qr_asset = ROOT / "assets" / "qr.js"
    qr_asset.parent.mkdir(parents=True, exist_ok=True)
    qr_asset.write_text(build_qr_asset(), encoding="utf-8", newline="\n")

    lastmod_by_route: dict[str, str] = {}
    for tool in tools:
        lastmod_by_route[f"tools/{tool.slug}.html"] = document_lastmod(tool)
    for post in posts:
        lastmod_by_route[f"posts/{post.slug}.html"] = document_lastmod(post)

    sitemap_routes: list[tuple[str, str, str]] = []
    for route, _path in generated:
        sitemap_routes.append((route, sitemap_lastmod(route, lastmod_by_route), "1.0" if route == "" else "0.8"))
    for static_route in ("activate.html", "privacy.html", "support.html", "terms.html", "blog/template-test-report.html"):
        if (ROOT / static_route).is_file():
            sitemap_routes.append((static_route, sitemap_lastmod(static_route, lastmod_by_route), "0.4"))

    (ROOT / "sitemap.xml").write_text(sitemap_xml(sitemap_routes), encoding="utf-8")
    (ROOT / "robots.txt").write_text(robots_txt(), encoding="utf-8")
    (ROOT / "_redirects").write_text(redirects_txt(), encoding="utf-8")
    (ROOT / "llms.txt").write_text(llms_txt(tools, posts), encoding="utf-8")
    (ROOT / "site.webmanifest").write_text(
        json.dumps(
            {
                "name": SITE_NAME,
                "short_name": "AI实践者",
                "description": "AI与实用工具解决真实生活中的小麻烦",
                "start_url": "/",
                "display": "standalone",
                "background_color": "#f2f5ef",
                "theme_color": "#0d6b55",
                "icons": [
                    {
                        "src": "/favicon_io/android-chrome-192x192.png",
                        "sizes": "192x192",
                        "type": "image/png",
                    },
                    {
                        "src": "/favicon_io/android-chrome-512x512.png",
                        "sizes": "512x512",
                        "type": "image/png",
                    },
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    for _route, path in generated:
        text = path.read_text(encoding="utf-8")
        cleaned = re.sub(r"(?m)[ \t]+$", "", text)
        if cleaned != text:
            path.write_text(cleaned, encoding="utf-8")

    validate_outputs(generated, tools, posts)
    print(f"Built {len(generated)} HTML pages from {len(tools)} tools and {len(posts)} posts.")
    for route, _path in generated:
        print(f"  - {canonical_for(route)}")
    print(f"Generated sitemap.xml ({len(sitemap_routes)} URLs), robots.txt, _redirects and llms.txt.")
    print("Validation passed.")


if __name__ == "__main__":
    try:
        build()
    except Exception as error:
        print(f"Build failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error
