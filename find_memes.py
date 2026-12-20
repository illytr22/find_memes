#!/usr/bin/env python3
"""Collect trending memes across categories and push them as a GitHub Issue."""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CONFIG_PATH = BASE_DIR / "config.json"
DEFAULT_HISTORY_PATH = BASE_DIR / "history.json"
DEFAULT_ENV_PATH = BASE_DIR / ".env"
MEME_API_BASE = "https://meme-api.com/gimme"
GITHUB_API_BASE = "https://api.github.com"
USER_AGENT = "find-memes-bot/1.0"
MAX_HISTORY_ITEMS = 2000


def configure_stdio() -> None:
    """Ensure UTF-8 output on Windows consoles."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a .env file without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_json(path: Path, default: Any) -> Any:
    """Read JSON from disk, returning default if missing or invalid."""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def save_json(path: Path, data: Any) -> None:
    """Write JSON to disk with UTF-8 encoding."""
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def http_json(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 15,
) -> Any:
    """Perform an HTTP request and parse the JSON response."""
    req_headers = {"User-Agent": USER_AGENT}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json; charset=utf-8")

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_subreddit_memes(subreddit: str, count: int) -> list[dict[str, Any]]:
    """Fetch meme posts from meme-api.com for a given subreddit."""
    url = f"{MEME_API_BASE}/{subreddit}/{count}"
    try:
        data = http_json(url)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"[WARN] 拉取 r/{subreddit} 失败: {exc}", file=sys.stderr)
        return []

    memes = data.get("memes")
    if isinstance(memes, list):
        return memes
    return []


def is_valid_meme(
    meme: dict[str, Any],
    seen_ids: set[str],
    min_upvotes: int,
    filter_nsfw: bool,
    filter_spoiler: bool,
) -> bool:
    """Filter out duplicates, NSFW/spoiler posts, and low-score items."""
    url = str(meme.get("url") or "").strip()
    post_link = str(meme.get("postLink") or "").strip()
    if not url or not post_link:
        return False
    if post_link in seen_ids or url in seen_ids:
        return False
    if filter_nsfw and meme.get("nsfw"):
        return False
    if filter_spoiler and meme.get("spoiler"):
        return False
    ups = int(meme.get("ups") or 0)
    return ups >= min_upvotes


def collect_memes(
    config: dict[str, Any],
    history_ids: set[str],
    selected_categories: list[str] | None = None,
    limit_override: int | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Collect deduplicated top memes grouped by category."""
    categories: dict[str, list[str]] = config.get("categories", {})
    per_category_limit = limit_override or int(config.get("per_category_limit", 3))
    fetch_count = int(config.get("fetch_per_source", 8))
    min_upvotes = int(config.get("min_upvotes", 20))
    filter_nsfw = bool(config.get("filter_nsfw", True))
    filter_spoiler = bool(config.get("filter_spoiler", True))

    seen_ids = set(history_ids)
    results: dict[str, list[dict[str, Any]]] = {}

    for category, subreddits in categories.items():
        if selected_categories and category not in selected_categories:
            continue

        candidates: list[dict[str, Any]] = []
        for sub in subreddits:
            for meme in fetch_subreddit_memes(sub, fetch_count):
                if is_valid_meme(meme, seen_ids, min_upvotes, filter_nsfw, filter_spoiler):
                    candidates.append(meme)

        candidates.sort(key=lambda item: int(item.get("ups") or 0), reverse=True)
        chosen: list[dict[str, Any]] = []
        for meme in candidates:
            post_link = str(meme["postLink"]).strip()
            img_url = str(meme["url"]).strip()
            if post_link in seen_ids or img_url in seen_ids:
                continue
            seen_ids.add(post_link)
            seen_ids.add(img_url)
            chosen.append(meme)
            if len(chosen) >= per_category_limit:
                break

        if chosen:
            results[category] = chosen

    return results


def sanitize_md_text(text: str) -> str:
    """Unescape HTML entities and neutralize Markdown link brackets."""
    cleaned = html.unescape(text).replace("\r", " ").replace("\n", " ").strip()
    return cleaned.replace("[", "\\[").replace("]", "\\]")


def format_issue_markdown(
    grouped_memes: dict[str, list[dict[str, Any]]],
    now_str: str,
) -> str:
    """Build the GitHub Issue body in Markdown."""
    total = sum(len(items) for items in grouped_memes.values())
    lines = [
        f"本次共搜集 **{total}** 张梗图（生成时间：`{now_str}`）。",
        "",
    ]

    for category, memes in grouped_memes.items():
        lines.append(f"## {category}")
        lines.append("")
        for meme in memes:
            title = sanitize_md_text(str(meme.get("title") or "Untitled"))
            subreddit = str(meme.get("subreddit") or "unknown")
            ups = int(meme.get("ups") or 0)
            post_link = str(meme.get("postLink") or "")
            img_url = str(meme.get("url") or "")

            lines.append(f"### {title}")
            lines.append(f"- 来源：`r/{subreddit}` | 👍 `{ups}` | [原帖链接]({post_link})")
            lines.append("")
            lines.append(f"![{title}]({img_url})")
            lines.append("")

    return "\n".join(lines).strip() + "\n"


def create_github_issue(
    repo: str,
    token: str,
    title: str,
    body: str,
    labels: list[str] | None = None,
) -> dict[str, Any]:
    """Create a GitHub Issue via REST API and return the created issue payload."""
    url = f"{GITHUB_API_BASE}/repos/{repo}/issues"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload: dict[str, Any] = {"title": title, "body": body}
    if labels:
        payload["labels"] = labels

    return http_json(url, method="POST", headers=headers, payload=payload, timeout=20)


def update_history(
    history_path: Path,
    existing_history: list[str],
    grouped_memes: dict[str, list[dict[str, Any]]],
) -> None:
    """Append newly pushed meme links to history.json, capped at MAX_HISTORY_ITEMS."""
    new_ids = []
    for memes in grouped_memes.values():
        for meme in memes:
            post_link = str(meme.get("postLink") or "").strip()
            if post_link:
                new_ids.append(post_link)
    merged = (existing_history + new_ids)[-MAX_HISTORY_ITEMS:]
    save_json(history_path, merged)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="搜集全网梗图并推送到 GitHub Issue")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH, help="配置文件路径")
    parser.add_argument("--dry-run", action="store_true", help="仅预览输出，不发送 Issue 且不写入历史记录")
    parser.add_argument("--categories", nargs="+", help="仅抓取指定分类（例如：中文 技术与程序员）")
    parser.add_argument("--limit", type=int, help="覆盖每个分类推送的梗图数量")
    return parser.parse_args()


def main() -> int:
    configure_stdio()
    args = parse_args()
    load_dotenv(DEFAULT_ENV_PATH)

    config = load_json(args.config, {})
    if not config:
        print(f"[ERROR] 无法读取配置文件: {args.config}", file=sys.stderr)
        return 1

    history_list: list[str] = load_json(DEFAULT_HISTORY_PATH, [])
    history_ids = set(history_list)

    grouped_memes = collect_memes(
        config=config,
        history_ids=history_ids,
        selected_categories=args.categories,
        limit_override=args.limit,
    )
    if not grouped_memes:
        print("[INFO] 本次未搜集到符合条件的新梗图。")
        return 0

    now = dt.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")
    prefix = str(config.get("issue_title_prefix") or "每日梗图速递")
    issue_title = f"[{prefix}] {date_str}"
    issue_body = format_issue_markdown(grouped_memes, now_str)

    if args.dry_run:
        print(f"=== DRY RUN: {issue_title} ===\n")
        print(issue_body)
        return 0

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    repo = os.environ.get("GITHUB_REPO", "").strip() or str(config.get("github_repo") or "").strip()
    if not token or token == "your_github_token_here":
        print("[ERROR] 未配置有效的 GITHUB_TOKEN，请在环境变量或 .env 中设置。", file=sys.stderr)
        return 1
    if not repo or "/" not in repo:
        print("[ERROR] 未配置有效的 GITHUB_REPO（格式应为 owner/repo）。", file=sys.stderr)
        return 1

    labels = config.get("issue_labels") or []
    try:
        issue = create_github_issue(repo=repo, token=token, title=issue_title, body=issue_body, labels=labels)
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        print(f"[ERROR] 创建 GitHub Issue 失败 ({exc.code}): {err_body}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"[ERROR] 网络请求失败: {exc}", file=sys.stderr)
        return 1

    update_history(DEFAULT_HISTORY_PATH, history_list, grouped_memes)
    print(f"[OK] Issue 创建成功: {issue.get('html_url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
