#!/usr/bin/env python3
"""Render README.md from data/posts.json.

Edit the JSON, then run this, then scripts/validate.py.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "posts.json"
README = ROOT / "README.md"
LINKS = ROOT / "data" / "link-check.json"

CATEGORY_ANCHOR = {
    "官方資料": "cat-official",
    "畫面演示": "cat-demo",
    "同提示詞對比": "cat-compare",
    "編程與推理實測": "cat-code",
    "速度額度與成本": "cat-cost",
}
GALLERY_CATEGORIES = {"畫面演示", "同提示詞對比"}


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def md(value: str) -> str:
    return value.replace("|", "／").replace("\n", " ")


def fmt(n: int) -> str:
    return f"{n:,}"


def prompt_label(item: dict) -> str:
    if item.get("prompt_file"):
        label = "提示詞"
        link = f"[{label}]({item['prompt_file']})"
        if item.get("prompt_partial"):
            return link + "（部分）"
        return link
    if item.get("prompt_flag") == "有公開":
        return "提示詞未收錄（帖文標為公開）"
    return "未公開"


def prompt_label_html(item: dict) -> str:
    if item.get("prompt_file"):
        link = f'<a href="{esc(item["prompt_file"])}">提示詞</a>'
        if item.get("prompt_partial"):
            return link + "（部分）"
        return link
    if item.get("prompt_flag") == "有公開":
        return "提示詞未收錄（帖文標為公開）"
    return "未公開"


def metrics_line(item: dict) -> str:
    m = item["metrics"]
    return (
        f"瀏覽 {fmt(m['views'])}｜讚 {fmt(m['likes'])}｜書籤 {fmt(m['bookmarks'])}"
        f"｜轉發 {fmt(m['retweets'])}｜引用 {fmt(m['quotes'])}｜回覆 {fmt(m['replies'])}"
    )


def sonnet_mark(item: dict) -> str:
    return " · Sonnet 5.6 對比" if item.get("sonnet_compare") else ""


def sorted_posts(posts: list[dict], category: str) -> list[dict]:
    rows = [item for item in posts if item["category"] == category]
    rows.sort(key=lambda item: (-item["metrics"]["views"], item["id"]))
    return rows


def card(item: dict) -> str:
    post = esc(item["post_url"])
    title = esc(item["summary"])
    author = esc(item["author"])
    author_url = esc(item["author_url"])
    bits = [
        esc(item["time_hkt"]),
        esc(item["post_type"]),
        esc(metrics_line(item)),
    ]
    if item.get("sonnet_compare"):
        bits.append("Sonnet 5.6 對比")
    return (
        f'<td width="33%" valign="top">'
        f'<a href="{post}"><b>{title}</b></a><br>'
        f'<a href="{author_url}">@{author}</a> · {prompt_label_html(item)}<br>'
        f"<sub>{' · '.join(bits)}</sub></td>"
    )


def gallery_table(items: list[dict]) -> str:
    rows = []
    for index in range(0, len(items), 3):
        cells = "".join(card(item) for item in items[index : index + 3])
        rows.append(f"<tr>{cells}</tr>")
    return "<table>\n" + "\n".join(rows) + "\n</table>"


def post_table(items: list[dict]) -> str:
    lines = [
        "| 時間 | 作者 | 帖型 | 原帖 | 提示詞 | 互動 | 說明 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in items:
        summary = md(item["summary"])
        if item.get("sonnet_compare"):
            summary = "Sonnet 5.6 對比。" + summary
        lines.append(
            "| {time} | [@{author}]({author_url}) | {kind} | [帖]({url}) | {prompt} | {metrics} | {summary} |".format(
                time=item["time_hkt"].replace(" HKT", ""),
                author=item["author"],
                author_url=item["author_url"],
                kind=item["post_type"],
                url=item["post_url"],
                prompt=prompt_label(item),
                metrics=metrics_line(item),
                summary=summary,
            )
        )
    return "\n".join(lines)


def prompt_list(posts: list[dict]) -> str:
    rows = []
    for item in posts:
        if not item.get("prompt_file"):
            continue
        kind = "部分" if item.get("prompt_partial") else "全文"
        rows.append(
            f"- [{item['handle']} · {item['status_id']}]({item['prompt_file']}) · "
            f"[@{item['author']}]({item['post_url']}) · {kind}"
        )
    return "\n".join(rows)


def excluded_table(excluded: list[dict]) -> str:
    lines = [
        "| 作者 | 原帖 | 來源 | 瀏覽 | 原因 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in excluded:
        lines.append(
            "| [@{author}]({author_url}) | [帖]({url}) | {source} | {views} | {reason} |".format(
                author=item["author"],
                author_url=item["author_url"],
                url=item["post_url"],
                source=md(item["source"]),
                views=fmt(item["views"]),
                reason=md(item["reason"]),
            )
        )
    return "\n".join(lines)


def link_line() -> str:
    if not LINKS.exists():
        return "連結檢查：尚未跑 `python3 scripts/validate.py --links`。"
    payload = json.loads(LINKS.read_text(encoding="utf-8"))
    summary = payload["summary"]
    return (
        f"連結檢查：ok={summary.get('ok', 0)} blocked={summary.get('blocked', 0)} "
        f"dead={summary.get('dead', 0)} error={summary.get('error', 0)}"
        f"（{payload['checked_at']}）。"
        "x.com 對自動請求常回登入牆，標成 blocked 的原帖仍留在清單裡。"
        "標成 dead 的連結要再核對，不從清單裡默默刪掉。"
    )


def render(data: dict) -> str:
    meta = data["meta"]
    posts = data["posts"]
    excluded = data["excluded"]
    counts = meta["category_counts"]
    specs = meta["official_specs"]
    sentinel = (
        f"posts={meta['post_count']} official={counts['官方資料']} "
        f"demo={counts['畫面演示']} compare={counts['同提示詞對比']} "
        f"code={counts['編程與推理實測']} cost={counts['速度額度與成本']} "
        f"prompts={meta['prompt_file_count']} prompts_partial={meta['prompt_partial_count']} "
        f"sonnet={meta['sonnet_compare_count']} excluded={meta['excluded_count']}"
    )
    toc = "\n".join(
        f"- [{name}](#{CATEGORY_ANCHOR[name]})（{counts[name]}）"
        for name in meta["category_order"]
    )
    sections = []
    for name in meta["category_order"]:
        rows = sorted_posts(posts, name)
        anchor = CATEGORY_ANCHOR[name]
        body = gallery_table(rows) if name in GALLERY_CATEGORIES else post_table(rows)
        note = ""
        if name == "同提示詞對比":
            note = (
                "\n\n這一區的勝負是作者自述，不是本庫復現。"
                "和 Sonnet 5.6 的直接對比會標成 **Sonnet 5.6 對比**。\n"
            )
        elif name == "畫面演示":
            note = "\n\n來源快照沒有預覽圖網址，所以這裡不放縮圖。畫面以原帖為準。\n"
        sections.append(
            f'<a id="{anchor}"></a>\n## {name}（{counts[name]}）\n{note}\n{body}'
        )

    sources = "\n".join(f"  - {url}" for url in specs["sources"])
    body = f"""# Awesome Opus 5.6

**English.** {meta['post_count']} posts, {meta['prompt_file_count']} public prompt files, {meta['excluded_count']} excluded posts. Claude Opus 5.6 was announced on 2026-12-22 03:36 HKT (UTC+8) together with Claude Sonnet 5.6. This list keeps Opus 5.6 posts, including Claude 3D Builds demos made with Opus 5.6. Sonnet 5.6 posts stay only when they directly compare with Opus 5.6, and those rows are labeled. Nothing here was independently reproduced. A prompt file exists only when the collected snapshot contains wording that can be checked; otherwise the prompt is marked 未公開, or 提示詞未收錄 when the source said a prompt was public but did not store the wording. Metrics are a snapshot from {meta['metrics_snapshot_label']}, not live counts.

<!-- {sentinel} -->

這份清單收集 **Claude Opus 5.6** 的公開帖，包括用 Opus 5.6 做的 **Claude 3D Builds** 演示。官方資料、畫面演示、同提示詞對比、編程與推理實測、速度額度與成本，都算進這 {meta['post_count']} 條。轉載、轉述和已排除的帖不計入。

Anthropic 已在 2026-12-22 03:36（香港時間 HKT，UTC+8）宣布這個模型，並同時推出 Claude Sonnet 5.6。本庫沒有重跑任何一條。完整影片不下載、不轉存。來源快照沒有預覽圖網址，所以畫面區不放縮圖；要看畫面請打開原帖。

作者若把提示詞原文貼了出來，而且這份快照裡能逐字核對，就按字收進 [`prompts/`](prompts/)。沒有公開的，標 **未公開**。來源寫了「有公開」、但快照沒有附上可核對原文的，標「提示詞未收錄」，不補寫。

整合結論：Claude Opus 5.6（2026-12-22 03:36 HKT 與 Sonnet 5.6 同步發布）官方定價確認為每百萬 token $4／$20、上下文 1M；X 上實測一面倒集中在純程式碼生成的 3D 場景、遊戲、動畫與 Claude 3D Builds，Artificial Analysis 給 max 檔 65 分、登上 Intelligence Index 第 1，多數同 prompt 對比認為細節勝過 Opus 5.5，與 GPT-6.3 Astra 則互有勝負且 Opus 常較慢、較貴，亦有作者認為 Astra 仍較好。

- 收錄：{meta['post_count']}（以 status id 去重）
- 官方資料：{counts['官方資料']}
- 畫面演示：{counts['畫面演示']}
- 同提示詞對比：{counts['同提示詞對比']}
- 編程與推理實測：{counts['編程與推理實測']}
- 速度額度與成本：{counts['速度額度與成本']}
- 提示詞檔：{meta['prompt_file_count']}（部分提示詞：{meta['prompt_partial_count']}；來源標為有公開：{meta['public_prompt_flag_count']}）
- 與 Sonnet 5.6 直接對比：{meta['sonnet_compare_count']}
- 已排除：{meta['excluded_count']}
- 資料整理時間：{meta['generated_at']}
- 互動數據快照：{meta['metrics_snapshot']}。數字不是即時
- {link_line()}

官方定價與核心規格（來源快照已核實，核實時間 {specs['verified_at']}）：

- 定價：{specs['pricing']}
- {specs['fast_mode']}
- {specs['cache_read']}
- {specs['context']}
- {specs['other']}
- {specs['three_d_builds']}
- {specs['holiday']}
- 官方來源：
{sources}

Sonnet 5.6 的帖只在和 Opus 5.6 直接對比時留下，並標成 Sonnet 5.6 對比。

## 目錄

{toc}
- [提示詞怎麼用](#how-to-use)
- [已排除](#excluded)
- [授權與出處](#credits)

{chr(10).join(sections)}

<a id="how-to-use"></a>
## 提示詞怎麼用

這份快照裡能逐字核對的公開原文有 {meta['prompt_file_count']} 份：

{prompt_list(posts)}

1. 打開提示詞檔，複製 **Prompt** 區塊。沒有檔的條目不要把標題、摘要或本庫的說明當成提示詞。
2. 標成「未公開」的，就是來源沒有公開提示詞。標成「提示詞未收錄」的，是來源說有公開，但這份快照沒有附上可核對的原文。
3. 標成部分的提示詞不要預期相同畫面。有的只是一句任務描述，或只是指令名稱。
4. 貼到你自己的 Claude 會話或程式代理。額度、檔位和預設 effort 不一定和原帖相同。
5. 做出類似的畫面，不能證明路線、檔位或價格和原帖一樣。本庫沒有重跑。

<a id="excluded"></a>
## 已排除

下面 {meta['excluded_count']} 則有原帖連結，但**不計入這 {meta['post_count']} 條**。原因包括轉載、轉述、第三方回覆、新聞或觀點帖，以及一則主要講 Sonnet 5.6、沒有和 Opus 5.6 直接對比的帖。

{excluded_table(excluded)}

<a id="credits"></a>
## 授權與出處

畫面、提示詞和帖文歸原作者。MIT 只涵蓋這份清單自己的整理、結構和 [`scripts/validate.py`](scripts/validate.py)。完整說明在 [LICENSE](LICENSE)。

分區方式（原帖連結、提示詞檔、使用步驟、排除與授權）沿用同作者的 [awesome-fable-5.2-videos](https://github.com/ChrisHKAI/awesome-fable-5.2-videos)、[awesome-6.2-sol-videos](https://github.com/ChrisHKAI/awesome-6.2-sol-videos) 與 [awesome-astra-6.3](https://github.com/ChrisHKAI/awesome-astra-6.3)，並參考 [yihui-dev/awesome-opus5-5-videos](https://github.com/yihui-dev/awesome-opus5-5-videos)。本庫沒有重製網站，也不托管別人的影片。

要改一條或撤下自己的作品，請看 [CONTRIBUTING.md](CONTRIBUTING.md) 並開 issue。

核對方式：{meta['post_count']} 條收錄帖和 {meta['excluded_count']} 條排除帖都留了原帖連結。沒有下載完整影片。互動數字是 {meta['metrics_snapshot_label']} 的快照。
"""
    return body


def main() -> None:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    README.write_text(render(data), encoding="utf-8")
    print(f"wrote {README}")


if __name__ == "__main__":
    main()
