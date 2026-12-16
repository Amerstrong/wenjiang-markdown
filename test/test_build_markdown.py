import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build  # noqa: E402


class HeadingTests(unittest.TestCase):
    def test_all_heading_levels(self):
        rendered = build.render_markdown(
            "# 一级\n\n## 二级\n\n### 三级\n\n#### 四级\n\n##### 五级\n\n###### 六级\n"
        )
        self.assertIn('<h2 id="一级">一级</h2>', rendered)
        self.assertIn('<h2 id="二级">二级</h2>', rendered)
        self.assertIn('<h3 id="三级">三级</h3>', rendered)
        self.assertIn('<h4 id="四级">四级</h4>', rendered)
        self.assertIn('<h5 id="五级">五级</h5>', rendered)
        self.assertIn('<h6 id="六级">六级</h6>', rendered)
        self.assertNotIn("####", rendered)
        self.assertNotIn("#####", rendered)

    def test_heading_inline_markdown(self):
        rendered = build.render_markdown("#### 带 **粗体** 与 `code`\n")
        self.assertEqual(
            rendered,
            '<h4 id="带-粗体-与-code">带 <strong>粗体</strong> 与 <code>code</code></h4>',
        )

    def test_heading_closing_hashes_and_literal_hash(self):
        self.assertIn('<h4 id="标题">标题</h4>', build.render_markdown("#### 标题 ####\n"))
        self.assertIn('<h4 id="C#">C#</h4>', build.render_markdown("#### C#\n"))
        self.assertIn('<h2 id="C#">C#</h2>', build.render_markdown("## C#\n"))

    def test_invalid_heading_levels_stay_paragraph(self):
        rendered = build.render_markdown("####### 七级\n")
        self.assertNotIn("<h", rendered)
        self.assertIn("####### 七级", rendered)

    def test_heading_interrupts_paragraph(self):
        rendered = build.render_markdown("上一段\n#### 小标题\n下一段\n")
        self.assertIn("<h4", rendered)
        self.assertIn("<p>上一段</p>", rendered)
        self.assertIn("<p>下一段</p>", rendered)


class InlineMarkdownTests(unittest.TestCase):
    def test_bold_and_italic_variants(self):
        cases = {
            "**加粗**": "<strong>加粗</strong>",
            "__加粗__": "<strong>加粗</strong>",
            "*斜体*": "<em>斜体</em>",
            "_斜体_": "<em>斜体</em>",
            "***粗斜***": "<strong><em>粗斜</em></strong>",
            "___粗斜___": "<strong><em>粗斜</em></strong>",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(build.inline_markdown(source), expected)

    def test_bold_with_inline_code(self):
        self.assertEqual(
            build.inline_markdown("**加粗含 `__init__` 与 `a*b*c`**"),
            "<strong>加粗含 <code>__init__</code> 与 <code>a*b*c</code></strong>",
        )

    def test_code_span_content_not_emphasized(self):
        self.assertEqual(build.inline_markdown("`__init__` 和 `a*b*c`"), "<code>__init__</code> 和 <code>a*b*c</code>")
        self.assertEqual(build.inline_markdown("`<tag>&`"), "<code>&lt;tag&gt;&amp;</code>")

    def test_snake_case_not_emphasized(self):
        for source in ("session_id", "test_template.py", "snake_case_name"):
            with self.subTest(source=source):
                self.assertEqual(build.inline_markdown(source), source)

    def test_backslash_escapes_literal_markers(self):
        self.assertEqual(build.inline_markdown(r"\*不是斜体\*"), "*不是斜体*")
        self.assertEqual(build.inline_markdown(r"\# 不是标题"), "# 不是标题")
        self.assertEqual(build.inline_markdown(r"**加粗里的 \* 号**"), "<strong>加粗里的 * 号</strong>")

    def test_link_query_string_not_double_escaped(self):
        self.assertEqual(
            build.inline_markdown("[文档](https://example.com/?a=1&b=2)"),
            '<a href="https://example.com/?a=1&amp;b=2" target="_blank" rel="noopener noreferrer">文档</a>',
        )

    def test_link_label_bold(self):
        self.assertEqual(
            build.inline_markdown("[**粗体链接**](https://example.com)"),
            '<a href="https://example.com" target="_blank" rel="noopener noreferrer"><strong>粗体链接</strong></a>',
        )

    def test_link_label_with_inline_code(self):
        self.assertEqual(
            build.inline_markdown("[`WenJiangCode.docx`](/templates/WenJiangCode.docx)"),
            '<a href="/templates/WenJiangCode.docx"><code>WenJiangCode.docx</code></a>',
        )

    def test_unmatched_backtick_run_stays_literal(self):
        self.assertEqual(build.inline_markdown("三个反引号 ````` 原样显示"), "三个反引号 ````` 原样显示")
        self.assertEqual(build.inline_markdown("双反引号 ``print()`` 正常"), "双反引号 <code>print()</code> 正常")


class TableTests(unittest.TestCase):
    def test_standard_table(self):
        rendered = build.render_markdown(
            "| 名称 | 说明 |\n| --- | --- |\n| **A** | 普通 |\n"
        )
        self.assertIn("<thead><tr><th>名称</th><th>说明</th></tr></thead>", rendered)
        self.assertIn("<tbody><tr><td><strong>A</strong></td><td>普通</td></tr></tbody>", rendered)

    def test_single_dash_and_alignment_separator(self):
        rendered = build.render_markdown("| A | B | C |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n")
        self.assertIn("<th>A</th><th>B</th><th>C</th>", rendered)
        self.assertIn("<td>1</td><td>2</td><td>3</td>", rendered)

    def test_table_without_outer_pipes(self):
        rendered = build.render_markdown("A | B\n--- | ---\n1 | 2\n")
        self.assertIn("<th>A</th><th>B</th>", rendered)
        self.assertIn("<td>1</td><td>2</td>", rendered)

    def test_pipe_inside_inline_code_or_escaped(self):
        rendered = build.render_markdown(
            "| 语法 | 结果 |\n| --- | --- |\n| `a|b` | 保留 |\n| A \\| B | 转义 |\n"
        )
        self.assertIn("<td><code>a|b</code></td><td>保留</td>", rendered)
        self.assertIn("<td>A | B</td><td>转义</td>", rendered)
        self.assertEqual(rendered.count("<td>"), 4)

    def test_table_row_padding(self):
        rendered = build.render_markdown("| A | B |\n| --- | --- |\n| 1 |\n")
        self.assertIn("<td>1</td><td></td>", rendered)


class AdminConfigTests(unittest.TestCase):
    def test_body_widget_is_locked_to_raw_markdown(self):
        config = (ROOT / "admin" / "config.yml").read_text(encoding="utf-8")
        body_block = config.split('name: "body"', 1)[1]
        self.assertIn("widget: \"markdown\"", body_block)
        self.assertIn("modes: [raw]", body_block)


if __name__ == "__main__":
    unittest.main()
