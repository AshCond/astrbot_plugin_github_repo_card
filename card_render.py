"""把仓库数据画成一张卡片。只用 Pillow，不依赖 AstrBot，可以单独跑测试。

对外入口：render_card(data, avatar_bytes=None, font_path=None, template="dark",
                       license_text=None) -> bytes(PNG)
"""

from __future__ import annotations

import io
import math
import re
from datetime import datetime, timezone
from typing import Any

from PIL import Image, ImageDraw, ImageFont

W = 960
PAD = 40
AVATAR = 84
CARD_RADIUS = 28
TILE_H = 92
CHIP_H = 36
MIN_H = 400

# 内置卡片模板：同一套布局，不同配色。
TEMPLATES: dict[str, dict[str, Any]] = {
    "dark": {
        "name": "深色经典",
        "bg_top": (13, 17, 23),
        "bg_bottom": (24, 29, 36),
        "border": (48, 54, 61),
        "fg": (230, 237, 243),
        "dim": (139, 148, 158),
        "faint": (110, 118, 129),
        "accent": (88, 166, 255),
        "divider": (33, 38, 45),
        "avatar_bg": (33, 38, 45),
        "tile": (22, 27, 34),
        "tile_border": (38, 44, 52),
        "archived_bg": (60, 30, 30),
        "archived_border": (120, 60, 60),
        "archived_fg": (255, 160, 160),
    },
    "light": {
        "name": "浅色清爽",
        "bg_top": (255, 255, 255),
        "bg_bottom": (246, 248, 250),
        "border": (208, 215, 222),
        "fg": (31, 35, 40),
        "dim": (87, 96, 106),
        "faint": (110, 119, 129),
        "accent": (9, 105, 218),
        "divider": (208, 215, 222),
        "avatar_bg": (234, 238, 242),
        "tile": (241, 244, 247),
        "tile_border": (222, 228, 234),
        "archived_bg": (255, 235, 233),
        "archived_border": (207, 34, 46),
        "archived_fg": (207, 34, 46),
        "dot_outline": (208, 215, 222),
    },
    "ocean": {
        "name": "海洋蓝",
        "bg_top": (8, 25, 46),
        "bg_bottom": (12, 61, 86),
        "border": (35, 94, 122),
        "fg": (230, 246, 255),
        "dim": (155, 198, 218),
        "faint": (112, 160, 184),
        "accent": (56, 189, 248),
        "divider": (28, 76, 102),
        "avatar_bg": (20, 66, 94),
        "tile": (14, 52, 74),
        "tile_border": (28, 76, 102),
        "archived_bg": (80, 32, 32),
        "archived_border": (170, 74, 74),
        "archived_fg": (255, 180, 180),
    },
    "sakura": {
        "name": "樱花粉",
        "bg_top": (255, 245, 248),
        "bg_bottom": (252, 231, 238),
        "border": (240, 190, 205),
        "fg": (74, 42, 54),
        "dim": (140, 95, 112),
        "faint": (176, 128, 146),
        "accent": (219, 70, 120),
        "divider": (238, 200, 212),
        "avatar_bg": (250, 220, 230),
        "tile": (255, 238, 243),
        "tile_border": (240, 190, 205),
        "archived_bg": (255, 228, 228),
        "archived_border": (214, 92, 92),
        "archived_fg": (190, 60, 60),
        "dot_outline": (240, 190, 205),
    },
    "terminal": {
        "name": "终端绿",
        "bg_top": (3, 10, 5),
        "bg_bottom": (10, 24, 14),
        "border": (35, 92, 55),
        "fg": (196, 255, 208),
        "dim": (120, 190, 135),
        "faint": (80, 140, 95),
        "accent": (57, 255, 136),
        "divider": (26, 62, 38),
        "avatar_bg": (16, 48, 28),
        "tile": (12, 32, 18),
        "tile_border": (26, 62, 38),
        "archived_bg": (70, 30, 30),
        "archived_border": (150, 70, 70),
        "archived_fg": (255, 150, 150),
    },
}
DEFAULT_TEMPLATE = "dark"

# 模板别名：配置里写英文 key 或中文名都能认出来
TEMPLATE_ALIASES: dict[str, str] = {
    "dark": "dark", "深色": "dark", "深色经典": "dark", "经典": "dark", "默认": "dark",
    "light": "light", "浅色": "light", "浅色清爽": "light", "清爽": "light", "白色": "light",
    "ocean": "ocean", "海洋": "ocean", "海洋蓝": "ocean", "蓝色": "ocean", "蓝": "ocean",
    "sakura": "sakura", "樱花": "sakura", "樱花粉": "sakura", "粉色": "sakura", "粉": "sakura",
    "terminal": "terminal", "终端": "terminal", "终端绿": "terminal", "极客": "terminal",
    "黑客": "terminal", "绿": "terminal",
}

# 字体候选：先 Windows，再常见 Linux 中文字体，最后兜底
_REGULAR = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhl.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
_BOLD = [
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

# 常见语言配色，画语言圆点用
LANG_COLORS = {
    "python": "#3572A5", "javascript": "#f1e05a", "typescript": "#3178c6",
    "go": "#00ADD8", "rust": "#dea584", "java": "#b07219", "c": "#555555",
    "c++": "#f34b7d", "c#": "#178600", "php": "#4F5D95", "ruby": "#701516",
    "swift": "#F05138", "kotlin": "#A97BFF", "html": "#e34c26", "css": "#563d7c",
    "shell": "#89e051", "vue": "#41b883", "dart": "#00B4AB", "scala": "#c22d40",
    "lua": "#000080", "r": "#198CE7", "perl": "#0298c3", "elixir": "#6e4a7e",
    "haskell": "#5e5086", "julia": "#a270ba", "zig": "#ec915c", "nim": "#ffc200",
    "clojure": "#db5855", "erlang": "#B83998", "objective-c": "#438eff",
    "assembly": "#6E4C13", "powershell": "#012456", "tex": "#3D6117",
    "markdown": "#083fa1", "dockerfile": "#384d54", "makefile": "#427819",
    "vim script": "#199f4b", "svelte": "#ff3e00", "astro": "#ff5a03",
}

_TOKEN_RE = re.compile(r"[A-Za-z0-9_\-'\\.\+#/&:]+|\s+|[^\sA-Za-z0-9]")
_TRAILING_PUNCT = ".,;:!?。，；：！？、…"

_font_cache: dict[tuple[str, int], Any] = {}


def normalize_template(name: Any, default: str = DEFAULT_TEMPLATE) -> str:
    """把模板名（英文 key / 中文别名 / 空值）统一成内置 key，认不出就回退默认。"""
    key = str(name or "").strip().lower()
    if key in TEMPLATE_ALIASES:
        return TEMPLATE_ALIASES[key]
    fallback = str(default or "").strip().lower()
    fallback = TEMPLATE_ALIASES.get(fallback, DEFAULT_TEMPLATE)
    return fallback if fallback in TEMPLATES else DEFAULT_TEMPLATE


def extract_template_arg(text: str) -> tuple[str, str | None]:
    """从 /kantu 参数里拆出可选的模板指定。

    支持：owner/repo 浅色、浅色 owner/repo、owner/repo --style light、
    owner/repo --template=light。返回 (去掉模板后的参数, 模板 key 或 None)。
    """
    raw = (text or "").strip()
    if not raw:
        return "", None
    tokens = raw.split()
    template: str | None = None
    rest: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        low = tok.lower()
        if low in ("--style", "--template", "-s") and i + 1 < len(tokens):
            cand = tokens[i + 1].strip().lower()
            if cand in TEMPLATE_ALIASES:
                template = TEMPLATE_ALIASES[cand]
                i += 2
                continue
        if low.startswith("--style=") or low.startswith("--template="):
            cand = low.split("=", 1)[1]
            if cand in TEMPLATE_ALIASES:
                template = TEMPLATE_ALIASES[cand]
                i += 1
                continue
        if template is None and low in TEMPLATE_ALIASES:
            template = TEMPLATE_ALIASES[low]
            i += 1
            continue
        rest.append(tok)
        i += 1
    return " ".join(rest), template


def _load_font(size: int, bold: bool = False, custom: str | None = None):
    """按候选顺序找字体；找不到就用 Pillow 自带字体兜底。"""
    key = ("custom" if custom else ("b" if bold else "r"), size)
    if key in _font_cache:
        return _font_cache[key]

    candidates: list[str] = []
    if custom:
        candidates.append(custom)
    candidates.extend(_BOLD if bold else _REGULAR)
    for path in candidates:
        try:
            font = ImageFont.truetype(path, size)
            _font_cache[key] = font
            return font
        except Exception:
            continue
    try:
        font = ImageFont.load_default(size=size)
    except TypeError:  # 老版本 Pillow
        font = ImageFont.load_default()
    _font_cache[key] = font
    return font


def _has_glyph(font, ch: str) -> bool:
    if ch.isspace():
        return True
    try:
        return font.getmask(ch).getbbox() is not None
    except Exception:
        return False


def _safe_text(text: str, font) -> str:
    """去掉当前字体画不出来的字，避免整屏豆腐块。"""
    if not text:
        return ""
    return "".join(ch for ch in text if _has_glyph(font, ch))


def _text_w(draw, text: str, font) -> int:
    box = draw.textbbox((0, 0), text, font=font)
    return box[2] - box[0]


def _text_h(draw, text: str, font) -> int:
    box = draw.textbbox((0, 0), text, font=font)
    return box[3] - box[1]


def _ellipsize(draw, text: str, font, max_w: int, ellipsis: str = "…") -> str:
    """把单行文本截断到指定宽度内，末尾加省略号。"""
    if _text_w(draw, text, font) <= max_w:
        return text
    if _text_w(draw, ellipsis, font) > max_w:
        return ellipsis
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _text_w(draw, text[:mid].rstrip() + ellipsis, font) <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + ellipsis


def _draw_text_vcenter(draw, x: float, cy: float, text: str, font, fill) -> None:
    """以 cy 为垂直中心画一行文字，避免不同字体 anchor 行为不一致。"""
    box = draw.textbbox((0, 0), text, font=font)
    h = box[3] - box[1]
    draw.text((x, cy - h / 2 - box[1]), text, font=font, fill=fill)


def _wrap(draw, text: str, font, max_w: int, max_lines: int) -> list[str]:
    """贪心换行，中英文都吃得下；超出行数就截断加省略号。"""
    tokens = _TOKEN_RE.findall(text)
    lines: list[str] = []
    cur = ""
    for token in tokens:
        trial = cur + token
        if _text_w(draw, trial.rstrip(), font) <= max_w:
            cur = trial
            continue
        if cur.strip():
            lines.append(cur.rstrip())
            cur = "" if token.isspace() else token
        else:
            cur = token
        # 单个 token 本身就超宽（超长英文单词），按字符硬切
        while _text_w(draw, cur, font) > max_w and len(cur) > 1:
            cut = len(cur)
            while cut > 1 and _text_w(draw, cur[:cut], font) > max_w:
                cut -= 1
            lines.append(cur[:cut])
            cur = cur[cut:]
            if len(lines) >= max_lines:
                break
        if len(lines) >= max_lines:
            break
    if cur.strip() and len(lines) < max_lines:
        lines.append(cur.rstrip())

    if len(lines) > max_lines:
        lines = lines[:max_lines]

    # 判断是否还有没放下的内容，补省略号
    used = "".join(lines)
    if len(used.replace(" ", "")) < len(text.replace(" ", "")) and lines:
        last = lines[-1]
        while last and _text_w(draw, last + "…", font) > max_w:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return lines


def _hex(color: str) -> tuple[int, int, int]:
    c = (color or "").lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return (139, 148, 158)
    try:
        return tuple(int(c[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (139, 148, 158)


def _gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", (1, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = (
            round(top[0] + (bottom[0] - top[0]) * t),
            round(top[1] + (bottom[1] - top[1]) * t),
            round(top[2] + (bottom[2] - top[2]) * t),
        )
    return img.resize((w, h), Image.BILINEAR)


def _circle_avatar(
    data: bytes | None,
    size: int,
    fallback_letter: str,
    avatar_bg: tuple[int, int, int],
    accent: tuple[int, int, int],
):
    """裁成圆形头像；拿不到图就用首字母占位。"""
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    if data:
        try:
            src = Image.open(io.BytesIO(data)).convert("RGBA")
            src = src.resize((size, size), Image.LANCZOS)
            canvas.paste(src, (0, 0))
        except Exception:
            data = None
    if not data:
        draw = ImageDraw.Draw(canvas)
        draw.ellipse((0, 0, size - 1, size - 1), fill=avatar_bg)
        letter = (fallback_letter or "?")[:1].upper()
        font = _load_font(int(size * 0.5), bold=True)
        box = draw.textbbox((0, 0), letter, font=font)
        draw.text(
            ((size - (box[2] - box[0])) / 2 - box[0], (size - (box[3] - box[1])) / 2 - box[1]),
            letter,
            font=font,
            fill=accent,
        )

    # 4 倍超采样蒙版，边缘更顺
    big = size * 4
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big - 1, big - 1), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(canvas, (0, 0), mask)
    return out


def _human_count(n: Any) -> str:
    try:
        v = int(n)
    except (TypeError, ValueError):
        return "0"
    if v >= 1_000_000:
        return f"{v / 1_000_000:.1f}M".replace(".0M", "M")
    if v >= 10_000:
        return f"{v / 1000:.1f}k".replace(".0k", "k")
    return f"{v:,}"


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _ago(value: str | None, cjk: bool = True) -> str:
    dt = _parse_iso(value)
    if not dt:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    delta = datetime.now(timezone.utc) - dt
    secs = int(delta.total_seconds())
    if secs < 0:
        return "刚刚" if cjk else "just now"
    if secs < 60:
        return "刚刚" if cjk else f"{secs}s ago"
    if secs < 3600:
        return f"{secs // 60} 分钟前" if cjk else f"{secs // 60}m ago"
    if secs < 86400:
        return f"{secs // 3600} 小时前" if cjk else f"{secs // 3600}h ago"
    days = secs // 86400
    if days < 30:
        return f"{days} 天前" if cjk else f"{days}d ago"
    if days < 365:
        return f"{days // 30} 个月前" if cjk else f"{days // 30}mo ago"
    return f"{days // 365} 年前" if cjk else f"{days // 365}y ago"


# ---------------- 许可证识别 ----------------

_SPDX_RE = re.compile(
    r"SPDX-License-Identifier:\s*([A-Za-z0-9.+\-]+(?:\s+WITH\s+[A-Za-z0-9.+\-]+)?)",
    re.IGNORECASE,
)

_LICENSE_RULES: list[tuple[str, Any]] = [
    ("AGPL-3.0", lambda t: "gnu affero general public license" in t and ("version 3" in t or "v3" in t)),
    ("LGPL-3.0", lambda t: "gnu lesser general public license" in t and "version 3" in t),
    ("LGPL-2.1", lambda t: "gnu lesser general public license" in t and "version 2.1" in t),
    ("GPL-3.0", lambda t: "gnu general public license" in t and "version 3" in t and "gnu affero" not in t),
    ("GPL-2.0", lambda t: "gnu general public license" in t and "version 2" in t and "gnu affero" not in t),
    ("Apache-2.0 (modified)", lambda t: "modified version of the apache license" in t),
    ("Apache-2.0", lambda t: ("apache license" in t and ("version 2.0" in t or "2.0" in t[:1200])) or "apache-2.0" in t),
    ("MPL-2.0", lambda t: "mozilla public license" in t and "2.0" in t),
    ("MIT", lambda t: (
        ("permission is hereby granted, free of charge, to any person obtaining a copy" in t
         and "the above copyright notice and this permission notice shall be included" in t)
        or "mit license" in t
    )),
    ("BSD-3-Clause", lambda t: "redistribution and use in source and binary forms" in t and (
        "neither the name of" in t or "may be used to endorse or promote products" in t
    )),
    ("BSD-2-Clause", lambda t: "redistribution and use in source and binary forms" in t),
    ("ISC", lambda t: "permission to use, copy, modify, and/or distribute this software for any purpose with or without fee" in t),
    ("Unlicense", lambda t: "this is free and unencumbered software released into the public domain" in t),
    ("CC0-1.0", lambda t: "cc0 1.0 universal" in t or "creative commons legal code cc0" in t),
    ("CC-BY-SA-4.0", lambda t: "attribution-sharealike 4.0" in t),
    ("CC-BY-NC-4.0", lambda t: "attribution-noncommercial 4.0" in t),
    ("CC-BY-4.0", lambda t: "attribution 4.0 international" in t or "creative commons attribution 4.0" in t),
    ("WTFPL", lambda t: "do what the fuck you want to public license" in t),
    ("Zlib", lambda t: "this software is provided 'as-is'" in t and "altered source versions must be plainly marked" in t),
    ("BSL-1.0", lambda t: "boost software license" in t),
    ("Artistic-2.0", lambda t: "artistic license 2.0" in t),
    ("EPL-2.0", lambda t: "eclipse public license" in t and "2.0" in t),
    ("EUPL-1.2", lambda t: "european union public licence" in t or "european union public license" in t),
    ("OSL-3.0", lambda t: "open software license" in t and "3.0" in t),
    ("Python-2.0", lambda t: "python software foundation license" in t),
]


def detect_license(text: str | None) -> str | None:
    """从 LICENSE 文件文本里识别常见开源协议，认不出返回 None。"""
    if not text:
        return None
    # 先看文件开头有没有标准 SPDX 标识行（如 GPL-2.0 WITH Linux-syscall-note）
    head_raw = text[:4000]
    matched = _SPDX_RE.search(head_raw)
    if matched:
        expr = re.sub(r"\s+", " ", matched.group(1).strip())
        parts = re.split(r"\s+(?i:WITH)\s+", expr, maxsplit=1)
        return parts[0] + (f" WITH {parts[1]}" if len(parts) > 1 else "")

    # 只看开头一段，避免把第三方声明里的协议误当成主协议
    norm = re.sub(r"\s+", " ", text[:8000].lower())
    for name, check in _LICENSE_RULES:
        try:
            if check(norm):
                return name
        except Exception:
            continue
    return None


def license_display(data: dict, license_text: str | None = None, cjk: bool = True) -> str:
    """卡片上显示的许可证名称：优先 SPDX，其次从 LICENSE 文本识别，最后给兜底文案。"""
    lic = data.get("license")
    spdx = ""
    name = ""
    if isinstance(lic, dict):
        spdx = str(lic.get("spdx_id") or "").strip()
        name = str(lic.get("name") or "").strip()
    if spdx and spdx.upper() != "NOASSERTION":
        return spdx
    if license_text:
        detected = detect_license(license_text)
        if detected:
            return detected
    if name and name.lower() not in ("other", "noassertion"):
        return name
    if license_text == "":
        return "无许可证" if cjk else "No license"
    if isinstance(lic, dict) and lic:
        return "自定义许可" if cjk else "Custom"
    return "无许可证" if cjk else "No license"


def _license_name(data: dict) -> str:
    """旧接口保留：只看仓库数据里的 license 字段。"""
    return license_display(data)


# ---------------- 图标 ----------------

def _draw_icon(draw, kind: str, cx: float, cy: float, size: float, color) -> None:
    r = size / 2
    lw = max(2, int(round(size * 0.13)))
    if kind == "star":
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        draw.polygon(pts, fill=color)
    elif kind == "fork":
        rr = size * 0.19
        top = cy - r * 0.55
        bot = cy + r * 0.55
        left = cx - r * 0.62
        right = cx + r * 0.62
        draw.ellipse((left - rr, top - rr, left + rr, top + rr), fill=color)
        draw.ellipse((right - rr, top - rr, right + rr, top + rr), fill=color)
        draw.ellipse((cx - rr, bot - rr, cx + rr, bot + rr), fill=color)
        draw.line((cx, bot - rr, cx, cy), fill=color, width=lw)
        draw.line((cx, cy, left, top + rr), fill=color, width=lw)
        draw.line((cx, cy, right, top + rr), fill=color, width=lw)
    elif kind == "issue":
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=lw)
        dr = r * 0.32
        draw.ellipse((cx - dr, cy - dr, cx + dr, cy + dr), fill=color)
    elif kind == "eye":
        draw.ellipse((cx - r, cy - r * 0.62, cx + r, cy + r * 0.62), outline=color, width=lw)
        dr = r * 0.34
        draw.ellipse((cx - dr, cy - dr, cx + dr, cy + dr), fill=color)
    elif kind == "clock":
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=lw)
        draw.line((cx, cy, cx, cy - r * 0.55), fill=color, width=lw)
        draw.line((cx, cy, cx + r * 0.42, cy + r * 0.2), fill=color, width=lw)
    elif kind == "doc":
        x0, y0, x1, y1 = cx - r * 0.72, cy - r, cx + r * 0.72, cy + r
        draw.rounded_rectangle((x0, y0, x1, y1), radius=size * 0.12, outline=color, width=lw)
        for frac in (0.32, 0.56, 0.8):
            yy = y0 + (y1 - y0) * frac
            draw.line((x0 + size * 0.22, yy, x1 - size * 0.22, yy), fill=color, width=lw)


def _fit_title(
    draw,
    owner: str,
    repo: str,
    custom: str | None,
    max_w: int,
) -> tuple[str, Any, str, str, Any]:
    """让 owner / repo 标题在可用宽度内：先缩 repo 字号，再省略。"""
    owner_font = _load_font(24, custom=custom)
    sep = " / "
    repo_size = 34
    while repo_size >= 22:
        repo_font = _load_font(repo_size, bold=True, custom=custom)
        total = (
            _text_w(draw, owner, owner_font)
            + _text_w(draw, sep, owner_font)
            + _text_w(draw, repo, repo_font)
        )
        if total <= max_w:
            return owner, owner_font, sep, repo, repo_font
        repo_size -= 2

    repo_font = _load_font(22, bold=True, custom=custom)
    owner_w = _text_w(draw, owner, owner_font)
    sep_w = _text_w(draw, sep, owner_font)
    if owner_w + sep_w + 60 > max_w:
        owner = _ellipsize(draw, owner, owner_font, max(40, int(max_w * 0.35)))
        owner_w = _text_w(draw, owner, owner_font)
    avail = max(20, max_w - owner_w - sep_w)
    repo = _ellipsize(draw, repo, repo_font, avail)
    return owner, owner_font, sep, repo, repo_font


def render_card(
    data: dict,
    avatar_bytes: bytes | None = None,
    font_path: str | None = None,
    template: str = DEFAULT_TEMPLATE,
    license_text: str | None = None,
) -> bytes:
    """把仓库数据画成 PNG 卡片，返回图片字节。template 决定配色风格。"""
    key = normalize_template(template)
    palette = TEMPLATES[key]
    fg = palette["fg"]
    dim = palette["dim"]
    faint = palette["faint"]
    accent = palette["accent"]
    tile = palette["tile"]
    tile_border = palette["tile_border"]

    probe = Image.new("RGB", (1, 1))
    mdraw = ImageDraw.Draw(probe)

    label_font = _load_font(14, custom=font_path)
    cjk = _has_glyph(label_font, "星") and _has_glyph(label_font, "更")
    desc_font = _load_font(20, custom=font_path)
    small_font = _load_font(16, custom=font_path)
    value_font = _load_font(30, bold=True, custom=font_path)
    topic_font = _load_font(14, custom=font_path)
    badge_font = _load_font(14, bold=True, custom=font_path)

    full_name = str(data.get("full_name") or "unknown/repo")
    owner, _, repo = full_name.partition("/")
    if not repo:
        owner, repo = full_name, ""
    owner = _safe_text(owner, _load_font(24, custom=font_path))
    repo = _safe_text(repo, _load_font(34, bold=True, custom=font_path))

    # ---- 先算高度 ----
    text_x = PAD + AVATAR + 22
    archived = bool(data.get("archived"))
    # 已归档标记占右上角，标题要给徽章让位
    max_title_w = W - text_x - PAD - (100 if archived else 0)
    title = _fit_title(mdraw, owner, repo, font_path, max_title_w)

    desc = str(data.get("description") or "").strip().replace("\n", " ")
    if not desc:
        desc = "暂无简介" if cjk else "No description provided."
    desc = _safe_text(desc, desc_font)
    if not desc:
        desc = "暂无简介" if cjk else "No description provided."
    desc_lines = _wrap(mdraw, desc, desc_font, W - 2 * PAD, 2)

    desc_y = PAD + AVATAR + 18
    y = desc_y + len(desc_lines) * 28

    topics = [str(t).strip() for t in (data.get("topics") or []) if str(t).strip()]
    topic_chips: list[tuple[int, str, int]] = []
    if topics:
        y += 14
        x = PAD
        right = W - PAD
        for topic in topics:
            if len(topic_chips) >= 5:
                break
            text = _safe_text("#" + topic, topic_font)
            tw = _text_w(mdraw, text, topic_font)
            cw = tw + 24
            if x + cw > right:
                if not topic_chips:
                    text = _ellipsize(mdraw, text, topic_font, right - PAD - 24)
                    cw = right - PAD
                else:
                    break
            topic_chips.append((x, text, cw))
            x += cw + 8
        if topic_chips:
            y += 30

    stats_y = y + 24
    y = stats_y + TILE_H
    footer_y = y + 22
    y = footer_y + CHIP_H
    H = max(MIN_H, y + PAD)

    img = _gradient((W, H), palette["bg_top"], palette["bg_bottom"]).convert("RGB")
    draw = ImageDraw.Draw(img)

    # 外框
    draw.rounded_rectangle(
        (1, 1, W - 2, H - 2), radius=CARD_RADIUS - 1, outline=palette["border"], width=2
    )

    # 头像
    avatar = _circle_avatar(avatar_bytes, AVATAR, owner, palette["avatar_bg"], accent)
    img.paste(avatar, (PAD, PAD), avatar)

    # 标题：owner / repo
    owner_text, owner_font, sep, repo_text, repo_font = title
    center_y = PAD + AVATAR / 2
    _draw_text_vcenter(draw, text_x, center_y - 1, owner_text, owner_font, dim)
    offset = _text_w(draw, owner_text, owner_font)
    _draw_text_vcenter(draw, text_x + offset, center_y - 1, sep, owner_font, dim)
    offset += _text_w(draw, sep, owner_font)
    _draw_text_vcenter(draw, text_x + offset, center_y, repo_text, repo_font, fg)

    # 归档标记
    if archived:
        label = "已归档" if cjk else "ARCHIVED"
        bw = _text_w(draw, label, badge_font) + 24
        bx = W - PAD - bw
        by = PAD + 2
        draw.rounded_rectangle(
            (bx, by, bx + bw, by + 28), radius=14,
            fill=palette["archived_bg"], outline=palette["archived_border"], width=1,
        )
        _draw_text_vcenter(draw, bx + 12, by + 14, label, badge_font, palette["archived_fg"])

    # 描述
    for i, line in enumerate(desc_lines):
        draw.text((PAD, desc_y + i * 28), line, font=desc_font, fill=dim)

    # 话题
    if topic_chips:
        ty = desc_y + len(desc_lines) * 28 + 14
        for tx, text, cw in topic_chips:
            draw.rounded_rectangle(
                (tx, ty, tx + cw, ty + 28), radius=14,
                fill=tile, outline=tile_border, width=1,
            )
            _draw_text_vcenter(draw, tx + 12, ty + 14, text, topic_font, accent)

    # 四个统计块
    gap = 14
    tile_w = (W - 2 * PAD - gap * 3) / 4
    stats = [
        ("star", "星标" if cjk else "STARS", _human_count(data.get("stargazers_count"))),
        ("fork", "分叉" if cjk else "FORKS", _human_count(data.get("forks_count"))),
        ("issue", "议题" if cjk else "ISSUES", _human_count(data.get("open_issues_count"))),
        (
            "eye",
            "关注" if cjk else "WATCHERS",
            _human_count(data.get("subscribers_count", data.get("watchers_count"))),
        ),
    ]
    for i, (icon, label, value) in enumerate(stats):
        tx = PAD + i * (tile_w + gap)
        draw.rounded_rectangle(
            (tx, stats_y, tx + tile_w, stats_y + TILE_H), radius=16,
            fill=tile, outline=tile_border, width=1,
        )
        _draw_icon(draw, icon, tx + 27, stats_y + 25, 18, accent)
        _draw_text_vcenter(draw, tx + 44, stats_y + 25, label, label_font, dim)
        draw.text((tx + 18, stats_y + 46), value, font=value_font, fill=fg)

    # 底部信息胶囊：语言 / 许可 / 更新时间
    lang = str(data.get("language") or "").strip()
    lang_color = _hex(LANG_COLORS.get(lang.lower(), "#8b949e")) if lang else faint
    lic_name = license_display(data, license_text, cjk)
    lic_name = _safe_text(lic_name, small_font) or ("自定义许可" if cjk else "Custom")
    updated = _ago(data.get("pushed_at") or data.get("updated_at"), cjk)
    chips = [
        ("dot", "语言" if cjk else "LANG", lang or ("未知" if cjk else "Unknown"), lang_color),
        ("doc", "许可" if cjk else "LICENSE", lic_name, accent),
        ("clock", "更新" if cjk else "UPDATED", updated, accent),
    ]
    cx = PAD
    right = W - PAD
    icon_size = 16
    for icon, label, value, color in chips:
        label_w = _text_w(mdraw, label, label_font)
        value_w = _text_w(mdraw, value, small_font)
        fixed = 14 + icon_size + 8 + label_w + 8 + 14
        avail_value = right - cx - fixed
        if avail_value < 20:
            break
        if value_w > avail_value:
            value = _ellipsize(mdraw, value, small_font, avail_value)
            value_w = _text_w(mdraw, value, small_font)
        cw = fixed + value_w
        draw.rounded_rectangle(
            (cx, footer_y, cx + cw, footer_y + CHIP_H), radius=CHIP_H // 2,
            fill=tile, outline=tile_border, width=1,
        )
        cy = footer_y + CHIP_H / 2
        if icon == "dot":
            dot_r = 5
            draw.ellipse(
                (cx + 14, cy - dot_r, cx + 14 + dot_r * 2, cy + dot_r),
                fill=color,
            )
        else:
            _draw_icon(draw, icon, cx + 14 + icon_size / 2, cy, icon_size, color)
        _draw_text_vcenter(draw, cx + 14 + icon_size + 8, cy, label, label_font, dim)
        _draw_text_vcenter(
            draw, cx + 14 + icon_size + 8 + label_w + 8, cy, value, small_font, fg
        )
        cx += cw + 10

    # 圆角裁切（透明角）
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, W - 1, H - 1), radius=CARD_RADIUS, fill=255)
    out_img = img.convert("RGBA")
    out_img.putalpha(mask)

    out = io.BytesIO()
    out_img.save(out, format="PNG", optimize=True)
    return out.getvalue()
