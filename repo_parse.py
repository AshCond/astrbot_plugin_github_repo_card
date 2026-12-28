"""纯函数：把用户输入解析成仓库坐标。不依赖 AstrBot，可以单独跑测试。"""

from __future__ import annotations

import re

GITHUB_HOSTS = {"github.com", "www.github.com"}

_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_DIGITS_RE = re.compile(r"^\d+$")
# 仓库名末尾常跟着句号/顿号/引号等标点，不能当成名字的一部分
_TRAILING_PUNCT = ".,;:!?。，；：！？、…"

# 从一段聊天文本里捞 GitHub 仓库链接。
# 兼容：
#   https://github.com/owner/repo
#   http://www.github.com/owner/repo
#   github.com/owner/repo（不带协议头）
#   www.github.com/owner/repo（不带协议头）
#   https://github/owner/repo（漏写 .com 的常见误输入）
#   github/owner/repo
_LINK_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])(?:https?://)?(?:www\.)?github(?:\.com)?/"
    r"([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",
    re.IGNORECASE,
)

# 命令本身的写法（含别名），用于从整条消息里剥掉命令词
COMMAND_WORDS = {"repo", "kantu", "看图", "仓库"}


def _clean_repo(repo: str) -> str:
    """去掉仓库名后缀 .git 以及误粘上的尾部标点。"""
    name = (repo or "").strip()
    if name.lower().endswith(".git"):
        name = name[:-4]
    return name.rstrip(_TRAILING_PUNCT).rstrip(".-")


def _valid_pair(owner: str, repo: str) -> tuple[str, str] | None:
    owner = (owner or "").strip()
    repo = _clean_repo(repo)
    if not owner or not repo:
        return None
    # 纯数字开头基本是「1/2」这类误触，不当仓库处理
    if _DIGITS_RE.match(owner):
        return None
    if not _NAME_RE.match(f"{owner}/{repo}"):
        return None
    return owner, repo


def _link_match(text: str) -> tuple[str, str] | None:
    matched = _LINK_RE.search(text or "")
    if not matched:
        return None
    return _valid_pair(matched.group(1), matched.group(2))


def _bare_match(text: str) -> tuple[str, str] | None:
    """从没有链接的文本里找第一个 owner/repo 写法（给 /kantu 用）。"""
    for token in (text or "").split():
        token = token.strip("()[]{}<>\"'`" + _TRAILING_PUNCT)
        if "://" in token:
            continue
        token = token.split("?")[0].split("#")[0].rstrip("/")
        parts = [p for p in token.split("/") if p]
        if len(parts) < 2:
            continue
        pair = _valid_pair(parts[0], parts[1])
        if pair:
            return pair
    return None


def parse_repo(text: str) -> tuple[str, str] | None:
    """解析出 (owner, repo)，认不出来返回 None。

    接受的写法：
        koishijs/koishi
        github.com/koishijs/koishi
        www.github.com/koishijs/koishi
        https://github.com/koishijs/koishi
        https://github.com/koishijs/koishi/tree/main
        https://github.com/koishijs/koishi.git
        https://github/koishijs/koishi
        koishijs/koishi?tab=readme-ov-file
        看看 https://github.com/koishijs/koishi 怎么样
    """
    if not text or not text.strip():
        return None
    raw = text.strip()
    # 整段文本里先找链接；找不到再按 owner/repo 的裸写法找
    return _link_match(raw) or _bare_match(raw)


def cache_key(owner: str, repo: str) -> str:
    """仓库的缓存键，大小写不敏感。"""
    return f"{owner.lower()}/{repo.lower()}"


def extract_repos(text: str, limit: int = 1) -> list[tuple[str, str]]:
    """从一段聊天文本里捞出 GitHub 仓库链接，去重、按出现顺序返回。

    只认链接形式，不认 owner/repo 这种裸写法——聊天里太容易误判。
    """
    if not text or limit <= 0:
        return []
    found: list[tuple[str, str]] = []
    seen: set[str] = set()
    for matched in _LINK_RE.finditer(text):
        pair = _valid_pair(matched.group(1), matched.group(2))
        if not pair:
            continue
        owner, repo = pair
        key = cache_key(owner, repo)
        if key in seen:
            continue
        seen.add(key)
        found.append((owner, repo))
        if len(found) >= limit:
            break
    return found


def strip_command(text: str) -> str:
    """从整条消息文本里剥掉命令词，返回参数部分。"""
    raw = (text or "").strip()
    if not raw:
        return ""
    chunks = raw.split(None, 1)
    head = chunks[0].lstrip("/!！.").lower()
    if head in COMMAND_WORDS:
        return chunks[1].strip() if len(chunks) > 1 else ""
    return raw
