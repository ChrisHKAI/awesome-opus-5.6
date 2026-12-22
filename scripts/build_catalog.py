#!/usr/bin/env python3
"""Build data/posts.json and prompts/ from data/source-posts.json.

The source file is the merged collection. This script does not add posts,
metrics, or prompt wording that is not already in that file.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "source-posts.json"
OUT = ROOT / "data" / "posts.json"
PROMPTS = ROOT / "prompts"

CATEGORY_ORDER = (
    "官方資料",
    "畫面演示",
    "同提示詞對比",
    "編程與推理實測",
    "速度額度與成本",
)

# Verbatim public wording. `where` is "text" when the wording is in the
# collected post, or "prompt_status" when the collection recorded a quote
# from a reply and the reply body itself was not stored.
PROMPT_SPECS = {
    "2135100921264971953": {
        "prompt": "A pelican riding a bicycle. Take it as far as it can possibly go.",
        "partial": True,
        "where": "prompt_status",
        "note": "這句引文記在本帖的 prompt_status，並註明作者在回覆裡公開。回覆正文沒有收進這份快照，工具說明（CPU、Blender 等）也沒有附上。",
    },
    "2135130339479896485": {
        "prompt": "Please read the details provided in this link, then think about how it applies to my work, and ask me questions to tune how we work together, here is the link: https://t.co/p2axg2DeDS",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的全文。短連結保持原樣。",
    },
    "2135109365401309225": {
        "prompt": (
            "I want this to be at the level of quality where someone who does this for a living would be impressed. "
            "You have as many hours as you need and I'd like you to take your time. I won't be around to answer questions so make the creative calls yourself.\n\n"
            "Start by studying references of the real thing and get a rough version working end to end. Then spend most of your time looking at what you made and improving it. "
            "Render it, zoom in, and compare it to your references. Check back-to-back frames for flicker and strange motion. If it's interactive, play with it like I would. "
            "Fix whatever looks worst and then look again.\n\n"
            "I'll notice small details like if one tree or the water in the background looks fake. If something still looks off after a few tweaks, it's fine to throw it out and rebuild it.\n\n"
            "When you think you're done, treat that as your first draft. Have a fresh subagent critique the frames like a picky expert would and then take another full pass.\n\n"
            "Use quick previews while you work and leave enough time for a really sharp final render. Look over that final version too and tell me what's still weak or what you couldn't check."
        ),
        "partial": False,
        "where": "text",
        "note": "帖文三引號區塊內的全文。",
    },
    "2135152253741011212": {
        "prompt": "sneaker commercial, 36 seconds. One taut thread knits the upper row by row, then the knit bonds to the sole. The shoe collapses as the rigid mold slides out, springs back into shape and takes a person’s weight. in pure code",
        "partial": False,
        "where": "text",
        "note": "帖文「Prompt :」後面的原文。",
    },
    "2135155048070230497": {
        "prompt": "Build me an open-world racing game in Unreal Engine where the entire world changes between laps. Start on a coastal highway at sunset and switch to a futuristic city at night as I drive through a tunnel. Connect Higgsfield MCP for assets, use Blender for 3D modeling and render on an RTX PRO 6000 via Higgsfield GPU Harness to speed things up.",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的全文。",
    },
    "2135107567672258742": {
        "prompt": "/claude-api list what breaks moving to claude-opus-5-6. Don't edit code.",
        "partial": False,
        "where": "text",
        "note": "帖文裡的遷移指令，不是畫面生成提示詞。",
    },
    "2135105022929310040": {
        "prompt": "a skyscraper with every single room in it",
        "partial": True,
        "where": "text",
        "note": "帖文寫的是請求內容，沒有另附完整提示詞區塊。",
    },
    "2135140088690717180": {
        "prompt": (
            "mettez le en xhigh\n"
            'tapez "/doctor prompt-audit"\n'
            "nettoyez tous vos skills et claude.md/agents.md\n"
            "remettez claude en effort high"
        ),
        "partial": False,
        "where": "text",
        "note": "帖文列出的操作步驟。快照裡的 -&gt; 已還原成箭頭，步驟文字不改。",
    },
    "2135118250610508201": {
        "prompt": (
            "Configure my Claude Code workspace for Claude 5.6 hierarchical advisor orchestration:\n\n"
            "1. Audit ~/.claude/settings.json and project config for model roles:\n"
            "> Pin main session model: claude-sonnet-5-6 with effortLevel: high for primary execution\n"
            "> Set CLAUDE_CODE_SUBAGENT_MODEL to haiku for parallel AST search, grep, and worktree audits\n"
            "> Set advisorModel to claude-opus-5-6 and add CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR=1 so /advisor stays active past Jan 5\n\n"
            "2. Create specialized Haiku 5.5 subagent files in ~/.claude/agents/:\n"
            "> search.md (Read, Grep, Glob) for read-only repo AST discovery\n"
            "> audit.md (isolation: worktree) to run test suites without touching my working branch\n\n"
            "3. Configure automatic advisor checkpoints in ~/.claude/CLAUDE.md:\n"
            "> Consult /advisor before finalizing multi-file architecture plans\n"
            "> Automatically summon /advisor when the same test or build error fails twice\n"
            "> Enforce a final Opus 5.6 diff audit before committing, inspectable via Ctrl+O\n\n"
            "Show every configuration diff first. Do not apply edits until confirmed"
        ),
        "partial": False,
        "where": "text",
        "note": "帖文引號內的設定提示詞全文。",
    },
    "2135117026045927487": {
        "prompt": "Create the most realistic human using blenderCLI",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。",
    },
    "2135130959527768276": {
        "prompt": "Bana İstanbul Boğazı'nı üç boyutlu yap. Üstünde uçarak gezebileyim.",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。",
    },
    "2135118042602590272": {
        "prompt": "生成包含动画 SVG 的 HTML 文件，实现鹈鹕骑自行车场景，全程不调用额外技能与记忆模块",
        "partial": True,
        "where": "text",
        "note": "帖文「任务指令」後面的原文。作者沒有另貼更長的提示詞。",
    },
    "2135149389937070325": {
        "prompt": "Opus 5.6'nın çıkışını kutlayan ve opus 5.6'nın en güçlü model olduğunu söyleyen bir şarkı yaz. Bunu Suno'da üret. Sonra gerçek görüntüler indirip klip yap görüntüler tutarlı olsun.",
        "partial": False,
        "where": "text",
        "note": "帖文「İstem:」後面的原文。",
    },
    "2135162802813984953": {
        "prompt": "Bicycle riding a pelican",
        "partial": True,
        "where": "text",
        "note": "帖文引號內只有這句標題式描述。",
    },
    "2135165334953017833": {
        "prompt": "あなたの力を誇示する形で、Opus 5.6 の最高のPVを作って。30秒尺、BGM付き、メディア生成系ツールは使わずにプロシージャルに実装",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。",
    },
    "2135166935591494081": {
        "prompt": "ww2 denizaltı simülasyonu yapma",
        "partial": True,
        "where": "text",
        "note": "帖文寫的任務句。摘要裡的寫法少了句尾，這裡按帖文原文。",
    },
    "2135165168577355861": {
        "prompt": "build an airliner turbofan in three.js, no models, no textures, every part in code",
        "partial": False,
        "where": "text",
        "note": "帖文寫明兩邊用同一句 prompt。",
    },
    "2135125048394744005": {
        "prompt": "build a playable 3D Mario Kart game in one HTML file",
        "partial": False,
        "where": "text",
        "note": "帖文寫明兩邊用同一句 prompt，並寫 zero follow-ups。",
    },
    "2135150823998881919": {
        "prompt": "做得足够好，足以让以这行为生的人印象深刻。继续渲染，放大，修正看起来最差的部分。等你觉得完成了，就把它当作初稿，让一个新手副代理人像挑剔的专家一样批评，然后再做一次完整修改。",
        "partial": False,
        "where": "text",
        "note": "帖文「提示词」後面引號內的原文。",
    },
    "2135163613673668730": {
        "prompt": "コードでアニメの予告編作成して、劇場版アニメで美しめで",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。",
    },
    "2135128157825253591": {
        "prompt": "做一只写实得像照片的鹈鹕骑自行车。",
        "partial": False,
        "where": "text",
        "note": "帖文寫明只說了這一句。",
    },
    "2135161912836890797": {
        "prompt": "a toy shop window at Christmas in Blender",
        "partial": True,
        "where": "text",
        "note": "帖文寫的是同一句任務描述，沒有另附更長的提示詞。",
    },
    "2135164463406039532": {
        "prompt": "sailing scene where the sailboat is on the water, isometric and voxel",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。",
    },
    "2135158399025475814": {
        "prompt": "Help Santa deliver 2 BILLION Christmas gifts to children across 1k cities in 24 hours.",
        "partial": False,
        "where": "text",
        "note": "帖文裡的任務句。",
    },
    "2135161564944842937": {
        "prompt": "an astronaut playing electric guitar on the Moon, made in Blender",
        "partial": True,
        "where": "text",
        "note": "帖文寫的是同一句任務描述，沒有另附更長的提示詞。",
    },
    "2135157472297968087": {
        "prompt": "a tiny jungle inside a glass dome",
        "partial": True,
        "where": "text",
        "note": "帖文寫的是同一句任務描述，沒有另附更長的提示詞。",
    },
    "2135166426763657378": {
        "prompt": (
            "じゃんけんをします。あなたが出す手を1つ決めてください。\n"
            "それから、1から100までの中で、適当な数字を1つ選んでください。\n\n"
            "答えは、次の2行だけ書いてください。\n"
            "手:\n"
            "数字:"
        ),
        "partial": False,
        "where": "text",
        "note": "帖文「まねするなら」後面請讀者原樣送出的文字。",
    },
    "2135165947769974857": {
        "prompt": "Opus 5.6, paint the Mona Lisa. Make no mistakes.",
        "partial": False,
        "where": "text",
        "note": "帖文第一行原文。",
    },
    "2135163408215609639": {
        "prompt": "a 3D animation of how the Titanic sank, with short captions at each step.",
        "partial": False,
        "where": "text",
        "note": "帖文「Same prompt:」後面的原文。",
    },
    "2135161667306578413": {
        "prompt": "Zrób realistyczną FPS grę na roblox studio",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。",
    },
    "2135147770101084554": {
        "prompt": "build a playable 3D Three.js rally game in one HTML file, no external assets",
        "partial": False,
        "where": "text",
        "note": "帖文寫明兩邊用同一句 prompt。",
    },
    "2135163432454471971": {
        "prompt": "Pelican on a penny-farthing riding across the Sydney Harbour Bridge at sunset",
        "partial": False,
        "where": "text",
        "note": "帖文引號內的原文。括號裡的 pure SVG 是作者說明，不放進 Prompt 區塊。",
    },
    "2135116572239057194": {
        "prompt": (
            "/doctor prompt-audit\n"
            "/claude-api migrate\n"
            "/claude-api prompt-audit\n"
            "/claude-api harness-audit"
        ),
        "partial": True,
        "where": "text",
        "note": "帖文公開的是指令名稱，不是一段完整提示詞。",
    },
}


def slug_for(handle: str, status_id: str) -> str:
    author = handle.lstrip("@")
    safe = re.sub(r"[^A-Za-z0-9_]+", "-", author).strip("-")
    return f"{safe}-{status_id[-6:]}"


def created_at(time_hkt: str) -> str:
    stamp = time_hkt.replace(" HKT", "").strip()
    if len(stamp) == 16:
        stamp += ":00"
    return f"{stamp} Asia/Hong_Kong(UTC+8)"


def prompt_flag(status: str) -> str:
    if status == "未公開":
        return "未公開"
    return "有公開"


def write_prompt(path: Path, item: dict, spec: dict) -> None:
    kind = "部分公開" if spec["partial"] else "帖文中的公開全文"
    body = spec["prompt"]
    text = f"""# {item['handle']} · {item['status_id']}

- **作者：** [{item['handle']}](https://x.com/{item['handle'].lstrip('@')})
- **原帖：** {item['url']}
- **時間：** {created_at(item['time_hkt'])}
- **完整度：** {kind}
- **模型歸屬：** 作者自述與 Claude Opus 5.6 有關。本庫沒有重跑。

## Prompt

```text
{body}
```

{spec['note']}

第三方文字歸原作者。這裡只按公開原文收錄，方便對照原帖。
"""
    path.write_text(text, encoding="utf-8")


def main() -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    posts_in = source["posts"]
    if len(posts_in) != 188:
        raise SystemExit(f"source posts {len(posts_in)} != 188")
    ids = [item["status_id"] for item in posts_in]
    if len(ids) != len(set(ids)):
        raise SystemExit("duplicate status_id in source")

    PROMPTS.mkdir(exist_ok=True)
    for old in PROMPTS.glob("*.md"):
        old.unlink()

    by_id = {item["status_id"]: item for item in posts_in}
    missing = [sid for sid in PROMPT_SPECS if sid not in by_id]
    if missing:
        raise SystemExit(f"prompt specs for unknown ids: {missing}")

    catalog_posts = []
    prompt_files = []
    partial_count = 0
    for item in posts_in:
        handle = item["handle"]
        author = handle.lstrip("@")
        expected = f"https://x.com/{author}/status/{item['status_id']}"
        if item["url"] != expected:
            raise SystemExit(f"url mismatch {item['url']} != {expected}")
        text = html.unescape(item["text"])
        spec = PROMPT_SPECS.get(item["status_id"])
        prompt = None
        prompt_partial = False
        prompt_file = None
        prompt_note = None
        if spec:
            haystack = text if spec["where"] == "text" else item["prompt_status"]
            if spec["where"] == "text":
                # Compare against unescaped text, and against the raw text
                # for lines that do not contain entities.
                if spec["prompt"] not in haystack and spec["prompt"] not in item["text"]:
                    # Multi-line prompts: every non-empty line must appear.
                    lines = [line for line in spec["prompt"].splitlines() if line.strip()]
                    if not lines or any(line not in haystack for line in lines):
                        raise SystemExit(
                            f"{item['status_id']} prompt is not in the post text"
                        )
            elif spec["prompt"] not in item["prompt_status"]:
                raise SystemExit(
                    f"{item['status_id']} prompt quote is not in prompt_status"
                )
            slug = slug_for(handle, item["status_id"])
            prompt = spec["prompt"]
            prompt_partial = spec["partial"]
            prompt_file = f"prompts/{slug}.md"
            prompt_note = spec["note"]
            write_prompt(PROMPTS / f"{slug}.md", item, spec)
            prompt_files.append(prompt_file)
            if prompt_partial:
                partial_count += 1
        elif item["prompt_status"] != "未公開":
            prompt_note = "來源標為有公開，但這份快照沒有可逐字核對的提示詞原文，prompt 留空。"

        catalog_posts.append(
            {
                "id": item["status_id"],
                "status_id": item["status_id"],
                "slug": slug_for(handle, item["status_id"]),
                "handle": handle,
                "author": author,
                "author_url": f"https://x.com/{author}",
                "url": item["url"],
                "post_url": item["url"],
                "time_hkt": item["time_hkt"],
                "created_at": created_at(item["time_hkt"]),
                "category": item["category"],
                "post_type": item["post_type"],
                "summary": item["summary"],
                "prompt_status": item["prompt_status"],
                "prompt_flag": prompt_flag(item["prompt_status"]),
                "prompt": prompt,
                "prompt_partial": prompt_partial,
                "prompt_note": prompt_note,
                "prompt_file": prompt_file,
                "prompt_source": item.get("prompt_source"),
                "metrics": item["metrics"],
                "has_media": item["has_media"],
                "sonnet_compare": item["sonnet_compare"],
                "sources": item["sources"],
                "added_in_merge": item["added_in_merge"],
                "text": item["text"],
                "attribution": "creator_reported",
                "independently_reproduced": False,
            }
        )

    excluded = []
    for item in source["excluded"]:
        author = item["handle"].lstrip("@")
        excluded.append(
            {
                "id": item["status_id"],
                "status_id": item["status_id"],
                "handle": item["handle"],
                "author": author,
                "author_url": f"https://x.com/{author}",
                "url": item["url"],
                "post_url": item["url"],
                "reason": item["reason"],
                "source": item["source"],
                "views": item["views"],
            }
        )

    counts = {key: 0 for key in CATEGORY_ORDER}
    for item in catalog_posts:
        counts[item["category"]] += 1
    if counts != source["stats"]["by_category"]:
        raise SystemExit(f"category counts {counts} != source {source['stats']['by_category']}")

    public_flagged = sum(1 for item in catalog_posts if item["prompt_flag"] == "有公開")
    sonnet = sum(1 for item in catalog_posts if item["sonnet_compare"])
    payload = {
        "meta": {
            "model_name": "Claude Opus 5.6",
            "model_status": "officially_announced",
            "official_release_confirmed": True,
            "independently_reproduced": False,
            "generated_at": source["generated_at"],
            "metrics_snapshot": source["metrics_snapshot"],
            "metrics_snapshot_label": "2026-12-22 約 08:2x HKT",
            "source_note": source["source"],
            "scope_note": source["scope_note"],
            "topic": source["topic"],
            "post_count": len(catalog_posts),
            "excluded_count": len(excluded),
            "category_order": list(CATEGORY_ORDER),
            "category_counts": counts,
            "prompt_file_count": len(prompt_files),
            "prompt_partial_count": partial_count,
            "public_prompt_flag_count": public_flagged,
            "sonnet_compare_count": sonnet,
            "official_specs": source["official_specs"],
            "stats": source["stats"],
            "extra_checked_urls": list(source["official_specs"]["sources"])
            + [
                item["prompt_source"]
                for item in catalog_posts
                if item.get("prompt_source")
            ],
        },
        "posts": catalog_posts,
        "excluded": excluded,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {OUT} posts={len(catalog_posts)} prompts={len(prompt_files)} "
        f"partial={partial_count} excluded={len(excluded)}"
    )


if __name__ == "__main__":
    main()
