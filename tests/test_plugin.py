"""GitHub仓库卡片插件测试。只依赖 Pillow 和标准库，不依赖 AstrBot。"""

from __future__ import annotations

import io
import json
import re
import sys
import unittest
from pathlib import Path

from PIL import Image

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
    "language": "TypeScript",
    "license": {"spdx_id": "MIT"},
    "pushed_at": "2026-12-01T00:00:00Z",
    "archived": False,
}


class CardRenderTest(unittest.TestCase):
    def test_all_templates_render_valid_png(self):
        images = {}
        for name in card_render.TEMPLATES:
            png = card_render.render_card(SAMPLE, template=name)
            self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"), name)
            img = Image.open(io.BytesIO(png))
            self.assertEqual(img.size, (card_render.W, card_render.H), name)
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
        data = dict(SAMPLE, archived=True, description=None, language=None, license={})
        for name in card_render.TEMPLATES:
            png = card_render.render_card(data, template=name)
            self.assertTrue(png.startswith(b"\x89PNG"), name)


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
