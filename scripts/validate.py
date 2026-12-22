#!/usr/bin/env python3
"""Check data/posts.json, prompts/, README.md, and the link snapshot.

Default mode is offline. ``--links`` rechecks URLs and rewrites
data/link-check.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "posts.json"
SOURCE = ROOT / "data" / "source-posts.json"
README = ROOT / "README.md"
LINKS = ROOT / "data" / "link-check.json"
PROMPTS = ROOT / "prompts"

CATEGORIES = (
    "官方資料",
    "畫面演示",
    "同提示詞對比",
    "編程與推理實測",
    "速度額度與成本",
)
STATUS_URL = re.compile(r"^https://x\.com/([^/]+)/status/(\d+)$")
HKT = timezone(timedelta(hours=8))
TZ_SUFFIX = "Asia/Hong_Kong(UTC+8)"
INTERNAL = re.compile(r"\[[^\]]*\]\(([^)]+)\)|href=\"([^\"]+)\"")


def fail(errors: list[str], message: str) -> None:
    errors.append(message)


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def prompt_body(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"```text\n(.*)\n```", text, re.S)
    if not match:
        raise ValueError(f"{path} has no ```text fence")
    return match.group(1)


def check_record_url(errors: list[str], item: dict, where: str) -> None:
    author = item["author"]
    post_id = item["id"]
    expected = f"https://x.com/{author}/status/{post_id}"
    post_url = item.get("post_url")
    match = STATUS_URL.match(post_url or "")
    if not match:
        fail(errors, f"{where} {post_id} post_url is not a well-formed x.com status link")
        return
    if match.group(1) != author or match.group(2) != post_id:
        fail(errors, f"{where} {post_id} post_url handle or id mismatch")
    if post_url != expected:
        fail(errors, f"{where} {post_id} post_url {post_url!r} != {expected}")
    if item.get("author_url") != f"https://x.com/{author}":
        fail(errors, f"{where} {post_id} author_url mismatch")


def internal_targets(readme: str) -> list[str]:
    found = []
    for match in INTERNAL.finditer(readme):
        target = match.group(1) or match.group(2)
        if target.startswith(("http://", "https://", "#", "mailto:")):
            continue
        found.append(target.split("#", 1)[0])
    return found


def check(data: dict) -> list[str]:
    errors: list[str] = []
    meta = data["meta"]
    posts = data["posts"]
    excluded = data["excluded"]
    source = json.loads(SOURCE.read_text(encoding="utf-8"))

    if meta.get("post_count") != 188 or len(posts) != 188:
        fail(errors, f"post count {len(posts)} != 188")
    if len(excluded) != meta.get("excluded_count"):
        fail(errors, "excluded_count mismatch")
    if len(source["posts"]) != 188:
        fail(errors, "source snapshot is not 188 posts")

    ids = [item["id"] for item in posts]
    if len(ids) != len(set(ids)):
        dupes = [i for i, n in Counter(ids).items() if n > 1]
        fail(errors, f"duplicate ids: {dupes}")
    source_ids = [item["status_id"] for item in source["posts"]]
    if set(ids) != set(source_ids):
        fail(errors, "catalog ids do not match the source snapshot")
    excluded_ids = [item["id"] for item in excluded]
    if set(excluded_ids) & set(ids):
        fail(errors, "excluded ids overlap collected posts")
    if len(excluded_ids) != len(set(excluded_ids)):
        fail(errors, "duplicate excluded ids")

    by_cat = Counter(item["category"] for item in posts)
    for key in CATEGORIES:
        if by_cat[key] != meta["category_counts"][key]:
            fail(errors, f"category {key} count mismatch")
    if sum(by_cat.values()) != 188:
        fail(errors, "category counts do not add up to 188")

    source_by_id = {item["status_id"]: item for item in source["posts"]}
    prompt_items = [item for item in posts if item.get("prompt")]
    partial = [item for item in prompt_items if item.get("prompt_partial")]
    if len(prompt_items) != meta["prompt_file_count"]:
        fail(errors, "prompt_file_count mismatch")
    if len(partial) != meta["prompt_partial_count"]:
        fail(errors, "prompt_partial_count mismatch")
    sonnet = [item for item in posts if item.get("sonnet_compare")]
    if len(sonnet) != meta["sonnet_compare_count"]:
        fail(errors, "sonnet_compare_count mismatch")

    files_on_disk = sorted(p.name for p in PROMPTS.glob("*.md"))
    expected_files = sorted(Path(item["prompt_file"]).name for item in prompt_items)
    if files_on_disk != expected_files:
        fail(errors, f"prompt files {files_on_disk} != records {expected_files}")

    for item in posts:
        check_record_url(errors, item, "post")
        if item["category"] not in CATEGORIES:
            fail(errors, f"{item['id']} bad category")
        if not str(item.get("created_at", "")).endswith(TZ_SUFFIX):
            fail(errors, f"{item['id']} timestamp is not {TZ_SUFFIX}")
        if "HKT" not in item.get("time_hkt", ""):
            fail(errors, f"{item['id']} time_hkt missing HKT")
        src = source_by_id[item["id"]]
        for key in ("summary", "metrics", "prompt_status", "text", "category", "sonnet_compare"):
            if item[key] != src[key]:
                fail(errors, f"{item['id']} {key} drifted from source")
        if item.get("prompt") is None:
            if item.get("prompt_file") is not None or item.get("prompt_partial"):
                fail(errors, f"{item['id']} null prompt still has a file or partial flag")
            if item.get("prompt_status") == "未公開" and item.get("prompt_flag") != "未公開":
                fail(errors, f"{item['id']} unpublished prompt is not marked 未公開")
        else:
            if item.get("prompt_file") != f"prompts/{item['slug']}.md":
                fail(errors, f"{item['id']} prompt_file path")
            body = prompt_body(PROMPTS / f"{item['slug']}.md")
            if body != item["prompt"]:
                fail(errors, f"{item['id']} prompt file does not match json")
        if item.get("sonnet_compare") and "Sonnet 5.6" not in item["summary"] and "Sonnet 5.6" not in item["text"]:
            # Label is applied in the README even if the summary wording differs.
            pass

    for item in excluded:
        check_record_url(errors, item, "excluded")

    readme = README.read_text(encoding="utf-8")
    sentinel = (
        f"posts={meta['post_count']} official={meta['category_counts']['官方資料']} "
        f"demo={meta['category_counts']['畫面演示']} compare={meta['category_counts']['同提示詞對比']} "
        f"code={meta['category_counts']['編程與推理實測']} cost={meta['category_counts']['速度額度與成本']} "
        f"prompts={meta['prompt_file_count']} prompts_partial={meta['prompt_partial_count']} "
        f"sonnet={meta['sonnet_compare_count']} excluded={meta['excluded_count']}"
    )
    if sentinel not in readme:
        fail(errors, "README count sentinel missing or stale")
    for phrase in (
        f"收錄：{meta['post_count']}",
        f"官方資料：{meta['category_counts']['官方資料']}",
        f"畫面演示：{meta['category_counts']['畫面演示']}",
        f"同提示詞對比：{meta['category_counts']['同提示詞對比']}",
        f"編程與推理實測：{meta['category_counts']['編程與推理實測']}",
        f"速度額度與成本：{meta['category_counts']['速度額度與成本']}",
        f"{meta['post_count']} posts",
        "未公開",
        meta["metrics_snapshot_label"],
        "HKT",
    ):
        if phrase not in readme:
            fail(errors, f"README missing phrase: {phrase}")
    for key in CATEGORIES:
        heading = f"## {key}（{meta['category_counts'][key]}）"
        if heading not in readme:
            fail(errors, f"README missing heading {heading}")
    for item in posts + excluded:
        if item["post_url"] not in readme:
            fail(errors, f"README missing {item['post_url']}")
    for item in sonnet:
        if item["post_url"] not in readme or "Sonnet 5.6" not in readme:
            fail(errors, f"README missing Sonnet label context for {item['id']}")
    # Each Sonnet comparison row must carry the label near its URL.
    for item in sonnet:
        idx = readme.find(item["post_url"])
        window = readme[max(0, idx - 400) : idx + 800]
        if "Sonnet 5.6" not in window:
            fail(errors, f"README does not label Sonnet comparison {item['id']}")

    for target in internal_targets(readme):
        if not target:
            continue
        path = (ROOT / target).resolve()
        if not str(path).startswith(str(ROOT.resolve())):
            fail(errors, f"internal link escapes repo: {target}")
        elif not path.exists():
            fail(errors, f"broken internal link: {target}")

    if not LINKS.exists():
        fail(errors, "data/link-check.json missing; run python3 scripts/validate.py --links")
    else:
        link_data = json.loads(LINKS.read_text(encoding="utf-8"))
        by_url = {row["url"]: row for row in link_data["results"]}
        for item in posts + excluded:
            row = by_url.get(item["post_url"])
            if not row:
                fail(errors, f"link check missing {item['post_url']}")
            elif row["class"] not in {"ok", "blocked", "dead", "error"}:
                fail(errors, f"unknown link class for {item['post_url']}")
        summary = Counter(row["class"] for row in link_data["results"])
        recorded = Counter(link_data["summary"])
        for key in ("ok", "blocked", "dead", "error"):
            if summary.get(key, 0) != recorded.get(key, 0):
                fail(errors, "link-check summary does not match rows")
                break
        x_rows = [row for row in link_data["results"] if "x.com/" in row["url"]]
        if link_data.get("x_links_checked") != len(x_rows):
            fail(errors, "x_links_checked does not match x.com rows")
    return errors


def classify_http(status: int, body: str, url: str) -> str:
    if status in {404, 410}:
        return "dead"
    if status in {401, 403, 429}:
        return "blocked"
    if status == 200:
        if "x.com/" in url or "twitter.com/" in url:
            status_id = url.rstrip("/").split("/")[-1]
            if status_id and status_id not in body and url not in body:
                return "blocked"
        return "ok"
    if status >= 500 or status == 0:
        return "error"
    return "blocked"


def fetch(url: str) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": "awesome-opus-5.6-validator"})
    try:
        with urlopen(req, timeout=25) as response:
            raw = response.read(180_000)
            return response.status, raw.decode("utf-8", "replace")
    except HTTPError as exc:
        try:
            body = exc.read(80_000).decode("utf-8", "replace") if exc.fp else ""
        except (TimeoutError, OSError) as read_exc:
            body = str(read_exc)
        return exc.code, body
    except (URLError, TimeoutError, OSError) as exc:
        return 0, str(exc)


def check_one(url: str, kind: str) -> dict:
    status, body = fetch(url)
    if status == 0:
        status, body = fetch(url)
    return {
        "url": url,
        "kind": kind,
        "http_status": status,
        "class": classify_http(status, body, url),
    }


def refresh_links(data: dict) -> None:
    urls: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(url: str, kind: str) -> None:
        if url and url not in seen:
            seen.add(url)
            urls.append((url, kind))

    for item in data["posts"]:
        add(item["post_url"], "post")
    for item in data["excluded"]:
        add(item["post_url"], "excluded")
    for url in data["meta"].get("extra_checked_urls", []):
        add(url, "external")

    results = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(check_one, url, kind): url for url, kind in urls}
        for future in as_completed(futures):
            row = future.result()
            results.append(row)
            print(f"{row['class']:7} {row['http_status']:3} {row['kind']:8} {row['url']}", flush=True)
    results.sort(key=lambda row: row["url"])
    summary = dict(Counter(row["class"] for row in results))
    for key in ("ok", "blocked", "dead", "error"):
        summary.setdefault(key, 0)
    x_rows = [row for row in results if "x.com/" in row["url"]]
    payload = {
        "checked_at": datetime.now(HKT).strftime("%Y-%m-%d %H:%M:%S Asia/Hong_Kong(UTC+8)"),
        "method": "GET x.com status pages (HTML must contain the status id, else blocked); official spec pages checked as external URLs",
        "x_links_checked": len(x_rows),
        "summary": summary,
        "results": results,
    }
    LINKS.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", LINKS, summary, "x_links", len(x_rows))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--links", action="store_true", help="recheck URLs and rewrite data/link-check.json")
    args = parser.parse_args()
    data = load()
    if args.links:
        refresh_links(data)
        data = load()
    errors = check(data)
    if errors:
        print(f"{len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    meta = data["meta"]
    print(
        f"ok posts={meta['post_count']} prompts={meta['prompt_file_count']} "
        f"excluded={meta['excluded_count']} sonnet={meta['sonnet_compare_count']}"
    )
    print("x.com status links: well-formed and unique")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
