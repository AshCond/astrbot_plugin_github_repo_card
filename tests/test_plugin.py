"""GitHub仓库卡片插件测试。只依赖 Pillow 和标准库，不依赖 AstrBot。"""

from __future__ import annotations

import io
import json
import re
import sys
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import card_render  # noqa: E402
import repo_parse  # noqa: E402

SAMPLE = {
    "full_name": "koishijs/koishi",
    "description": "Cross-platform chatbot framework made with love.",
    "stargazers_count": 12345,
    "forks_count": 678,
    "open_issues_count": 90,
    "subscribers_count": 321,
    "language": "TypeScript",
    "license": {"spdx_id": "MIT"},
    "pushed_at": "2026-12-01T00:00:00Z",
    "archived": False,
    "topics": ["chatbot", "framework"],
}

MIT_TEXT = """MIT License

Copyright (c) 2026 娜莉灵 (naliling)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

## 第三方代码 / Third-party notices
本项目的部分模块改编自下列 MIT 许可项目。
"""

APACHE_TEXT = """Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/

TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION
"""

GPL3_TEXT = """GNU GENERAL PUBLIC LICENSE
Version 3, 29 June 2007
"""


class CardRenderTest(unittest.TestCase):
    def test_all_templates_render_valid_png(self):
        images = {}
        for name in card_render.TEMPLATES:
            png = card_render.render_card(SAMPLE, template=name)
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"), name)
            img = Image.open(io.BytesIO(png))
            self.assertEqual(img.size[0], card_render.W, name)
            self.assertGreaterEqual(img.size[1], card_render.MIN_H, name)
            images[name] = png
        self.assertEqual(len(set(images.values())), len(card_render.TEMPLATES))

    def test_chinese_alias_matches_english_key(self):
        dark = card_render.render_card(SAMPLE, template="dark")
        self.assertEqual(card_render.render_card(SAMPLE, template="深色经典"), dark)
        light = card_render.render_card(SAMPLE, template="light")
        self.assertEqual(card_render.render_card(SAMPLE, template="浅色"), light)

    def test_unknown_template_falls_back_to_dark(self):
        dark = card_render.render_card(SAMPLE, template="dark")
        self.assertEqual(card_render.render_card(SAMPLE, template="not-a-template"), dark)
        self.assertEqual(card_render.render_card(SAMPLE, template=None), dark)

    def test_archived_badge_renders_in_every_template(self):
        data = dict(SAMPLE, archived=True, description=None, language=None, license={}, topics=[])
        for name in card_render.TEMPLATES:
            png = card_render.render_card(data, template=name)
            self.assertTrue(png.startswith(b"\x89PNG"), name)

    def test_long_repo_name_is_ellipsized_not_clipped(self):
        draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        owner = "aaffffffffff123-lang"
        repo = "this_is_a_very_long_repository_name_that_should_not_be_clipped_1234567890"
        max_w = 764
        o_text, o_font, sep, r_text, r_font = card_render._fit_title(
            draw, owner, repo, None, max_w
        )
        total = (
            card_render._text_w(draw, o_text, o_font)
            + card_render._text_w(draw, sep, o_font)
            + card_render._text_w(draw, r_text, r_font)
        )
        self.assertLessEqual(total, max_w)
        self.assertTrue(r_text.endswith("…"))

    def test_long_repo_renders_without_error(self):
        data = dict(
            SAMPLE,
            full_name="aaffffffffff123-lang/" + "x" * 120,
            description="",
            topics=[],
        )
        for name in card_render.TEMPLATES:
            png = card_render.render_card(data, template=name)
            self.assertTrue(png.startswith(b"\x89PNG"), name)

    def test_license_text_renders_for_noassertion(self):
        data = dict(
            SAMPLE,
            license={"spdx_id": "NOASSERTION", "name": "Other", "key": "other"},
        )
        png = card_render.render_card(data, template="dark", license_text=MIT_TEXT)
        self.assertTrue(png.startswith(b"\x89PNG"))


class TemplateArgTest(unittest.TestCase):
    def test_extract_trailing_template(self):
        self.assertEqual(card_render.extract_template_arg("koishijs/koishi 浅色"), ("koishijs/koishi", "light"))

    def test_extract_leading_template(self):
        self.assertEqual(card_render.extract_template_arg("sakura koishijs/koishi"), ("koishijs/koishi", "sakura"))

    def test_extract_style_flag(self):
        self.assertEqual(card_render.extract_template_arg("koishijs/koishi --style ocean"), ("koishijs/koishi", "ocean"))

    def test_extract_template_flag_with_equals(self):
        self.assertEqual(card_render.extract_template_arg("koishijs/koishi --template=terminal"), ("koishijs/koishi", "terminal"))

    def test_no_template_keeps_text(self):
        self.assertEqual(card_render.extract_template_arg("koishijs/koishi"), ("koishijs/koishi", None))

    def test_template_only_returns_empty_repo(self):
        self.assertEqual(card_render.extract_template_arg("浅色"), ("", "light"))

    def test_normalize_alias(self):
        self.assertEqual(card_render.normalize_template("樱花粉"), "sakura")
        self.assertEqual(card_render.normalize_template("OCEAN"), "ocean")
        self.assertEqual(card_render.normalize_template(""), "dark")


class RepoParseTest(unittest.TestCase):
    def test_parse_repo(self):
        self.assertEqual(repo_parse.parse_repo("koishijs/koishi"), ("koishijs", "koishi"))
        self.assertEqual(repo_parse.parse_repo("https://github.com/koishijs/koishi/tree/main"), ("koishijs", "koishi"))
        self.assertIsNone(repo_parse.parse_repo("1/2"))

    def test_extract_repos(self):
        repos = repo_parse.extract_repos("看看 https://github.com/a/b 和 https://github.com/c/d", 1)
        self.assertEqual(repos, [("a", "b")])

    def test_extract_without_scheme(self):
        self.assertEqual(
            repo_parse.extract_repos("看看 github.com/AshCond/demo 怎么样", 3),
            [("AshCond", "demo")],
        )
        self.assertEqual(
            repo_parse.extract_repos("www.github.com/AshCond/demo", 3),
            [("AshCond", "demo")],
        )

    def test_extract_missing_dot_com(self):
        # 真实聊天里出现过 https://github/owner/repo 这种漏写 .com 的链接
        self.assertEqual(
            repo_parse.extract_repos("https://github/AshCond/astrbot_plugin_humanoid_life_pro", 3),
            [("AshCond", "astrbot_plugin_humanoid_life_pro")],
        )
        self.assertEqual(
            repo_parse.parse_repo("https://github/AshCond/astrbot_plugin_humanoid_life_pro"),
            ("AshCond", "astrbot_plugin_humanoid_life_pro"),
        )

    def test_trailing_punctuation_trimmed(self):
        self.assertEqual(
            repo_parse.extract_repos("https://github.com/a/b. 这个仓库", 3),
            [("a", "b")],
        )
        self.assertEqual(repo_parse.parse_repo("https://github.com/a/b。"), ("a", "b"))

    def test_parse_repo_with_surrounding_text(self):
        self.assertEqual(
            repo_parse.parse_repo("看看 https://github.com/a/b 怎么样"),
            ("a", "b"),
        )
        self.assertEqual(
            repo_parse.parse_repo(repo_parse.strip_command("/kantu 看看 https://github.com/a/b")),
            ("a", "b"),
        )

    def test_markdown_link(self):
        self.assertEqual(
            repo_parse.extract_repos("[仓库](https://github.com/a/b)", 3),
            [("a", "b")],
        )

    def test_not_matching_other_hosts(self):
        self.assertEqual(repo_parse.extract_repos("https://gist.github.com/a/b", 3), [])
        self.assertEqual(repo_parse.extract_repos("https://notgithub.com/a/b", 3), [])
        self.assertEqual(repo_parse.extract_repos("https://github.com/a", 3), [])
        self.assertEqual(repo_parse.extract_repos("https://github.com/a/b/c", 3), [("a", "b")])

    def test_no_scheme_www_parse(self):
        self.assertEqual(
            repo_parse.parse_repo("www.github.com/AshCond/demo"),
            ("AshCond", "demo"),
        )


class LicenseTest(unittest.TestCase):
    def test_detect_mit_with_appendix(self):
        self.assertEqual(card_render.detect_license(MIT_TEXT), "MIT")

    def test_detect_apache_and_gpl(self):
        self.assertEqual(card_render.detect_license(APACHE_TEXT), "Apache-2.0")
        self.assertEqual(card_render.detect_license(GPL3_TEXT), "GPL-3.0")

    def test_detect_modified_apache(self):
        text = "Dify is licensed under a modified version of the Apache License 2.0, with additional conditions."
        self.assertEqual(card_render.detect_license(text), "Apache-2.0 (modified)")

    def test_detect_spdx_identifier_line(self):
        text = "The Linux Kernel is provided under:\nSPDX-License-Identifier: GPL-2.0 WITH Linux-syscall-note\n"
        self.assertEqual(
            card_render.detect_license(text),
            "GPL-2.0 WITH Linux-syscall-note",
        )

    def test_detect_unknown_returns_none(self):
        self.assertIsNone(card_render.detect_license("All rights reserved. Do not copy."))
        self.assertIsNone(card_render.detect_license(""))
        self.assertIsNone(card_render.detect_license(None))

    def test_license_display_prefers_spdx(self):
        self.assertEqual(card_render.license_display({"license": {"spdx_id": "Apache-2.0"}}), "Apache-2.0")
        self.assertEqual(card_render.license_display({"license": {"spdx_id": "MIT"}}), "MIT")

    def test_license_display_falls_back_to_text(self):
        data = {"license": {"spdx_id": "NOASSERTION", "name": "Other", "key": "other"}}
        self.assertEqual(card_render.license_display(data, MIT_TEXT), "MIT")

    def test_license_display_custom_and_none(self):
        self.assertEqual(
            card_render.license_display({"license": {"spdx_id": "NOASSERTION", "name": "Other"}}),
            "自定义许可",
        )
        self.assertEqual(card_render.license_display({"license": None}, ""), "无许可证")
        self.assertEqual(card_render.license_display({"license": None}, None), "无许可证")
        self.assertEqual(
            card_render.license_display({"license": {"spdx_id": "NOASSERTION"}}, "All rights reserved."),
            "自定义许可",
        )


class ConfigAndDocsTest(unittest.TestCase):
    def test_schema_options_match_templates(self):
        schema = json.loads((ROOT / "_conf_schema.json").read_text(encoding="utf-8"))
        item = schema["card_template"]
        self.assertEqual(item["type"], "string")
        self.assertEqual(item["default"], "dark")
        self.assertEqual(item["options"], list(card_render.TEMPLATES.keys()))
        self.assertEqual(len(item["labels"]), len(item["options"]))
        self.assertEqual(len(item["subtitles"]), len(item["options"]))

    def test_version_consistent(self):
        metadata = (ROOT / "metadata.yaml").read_text(encoding="utf-8")
        main_py = (ROOT / "main.py").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        m = re.search(r"^version:\s*(\S+)", metadata, re.M)
        self.assertIsNotNone(m)
        version = m.group(1)
        self.assertIn(f'__version__ = "{version}"', main_py)
        self.assertIn(f"## {version}", changelog)


if __name__ == "__main__":
    unittest.main()
