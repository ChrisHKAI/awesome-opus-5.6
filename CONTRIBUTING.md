# 如何補充

這份清單收的是公開帖裡、和 **Claude Opus 5.6** 有關的材料，包括用 Opus 5.6 做的 Claude 3D Builds 演示。模型已由 Anthropic 在 2026-12-22 03:36（香港時間）與 Claude Sonnet 5.6 同時宣布。本庫沒有重跑任何一條。

## 可以收進來的

- 作者自己的原帖、引用，或官方／Anthropic 人員串文裡的回覆。
- 轉貼別人的作品時，請改記原作者，不要把它算成新的一條。
- Sonnet 5.6 的帖只在和 Opus 5.6 直接對比時收錄，並且 `sonnet_compare` 要是 `true`，README 要標成 Sonnet 5.6 對比。
- 提示詞必須是帖文裡能逐字核對的公開文字。只寫了場景、或說「用了同一個 prompt」卻沒貼原文，`prompt` 維持 `null`，不要補寫，也不要依摘要改寫。
- 只看到一半，`prompt_partial` 設為 `true`，並在註記寫明缺了什麼。

## 不要算進這 188 條的

- 轉載、轉述、第三方回覆、新聞整理，以及沒有實測的觀點帖。放到 `excluded`，並寫原因。
- 主要只講 Sonnet 5.6、沒有和 Opus 5.6 直接對比的帖。

## 分區

`data/posts.json` 頂層是 `meta`、`posts`、`excluded`。`posts` 的 `category` 只用這五個：

- 官方資料
- 畫面演示
- 同提示詞對比
- 編程與推理實測
- 速度額度與成本

`data/source-posts.json` 是合併後的來源快照。改條目時先改來源或直接改 `data/posts.json`，再跑腳本，不要手改 README 上的數字。

## 送出前

1. 時間寫香港時間（HKT，Asia/Hong_Kong，UTC+8）。互動數字註明是哪一次快照。
2. 有逐字提示詞才新增 `prompts/<slug>.md`。Prompt 區塊用 `text` 圍欄，內容與 JSON 的 `prompt` 逐字相同。
3. 跑 `python3 scripts/build_catalog.py`（若你改的是來源快照），再跑 `python3 scripts/render_readme.py`，最後跑 `python3 scripts/validate.py`。它會核對 id、網址、去重、條數、提示詞檔，以及 README 上的數字。要重查連結再加 `--links`。

x.com 連結必須是 `https://x.com/{handle}/status/{id}`，handle 和 id 與條目一致，而且整庫不重複。

創作者要求修改或撤下自己的作品時，請開 issue。本庫會改連結或移除條目，不會主張那些作品的著作權。
