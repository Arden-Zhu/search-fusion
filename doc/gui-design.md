# GUI Design

名字叫 **Search Fusion**。版面演示：[gui-layout.html](gui-layout.html)，用 Edge 打开，可以点击。搜索结果的 title、URL、名次是真实的，其他数据部分是假的。

GUI 用英文，Vue 3 加 Bootstrap 5。决定见 [decisions.md](decisions.md)，tables 见 [database-design.md](database-design.md)。

## 1. 页面

| 页面 | 显示什么 | 主要的 tables |
|---|---|---|
| Home | 输入框、两个选项、Search 按钮、相似历史搜索、最近 5 个搜索 | `search_term`、`search` |
| Progress | 每个 engine 和 AI 的状态、进度、错误 | `search`、`search_source` |
| Internet results | 综合排名的 URL 列表 | `clean_url`、`clean_url_source` |
| AI results | Summary、分歧、每个 AI 的 summary、观点表、引用核对 | `summary`、`answer_summary`、`claim`、`claim_position`、`cited_url`、`answer_citation` |
| Full answer | 一个 AI 的完整回答 | `ai_answer` |
| History | 保存过的搜索，和每次动作的记录 | `search`、`search_history` |

除 Home 外，每页顶部都有：名字（点了回 Home）、输入框、History。结果页下面有两个 tabs：Internet 和 AI，是同一次搜索的两种结果。

## 2. 操作说明

### A. 开始搜索

1. 在 Home 输入 term。输入框下面显示现在有几个 meaningful words。搜索时去掉引号和其他标点符号，但保存和显示的是用户输入的样子；判断同一个 term 时忽略标点。
2. 有 2 个 meaningful words 以后，停止输入 0.5 秒，按钮下面列出相似的历史 terms：词少时门槛低一些，词多了只剩更相似的。标出不同的词，写明日期、有 Internet 还是 AI 结果，不显示相似度。点一条看旧结果，不搜索。
3. 两个选项 **Internet search** 和 **AI search** 默认都选上。点 **Search** 或按 Enter。结果页顶部的输入框也一样，两种都做。
4. 程序检查：
   - 不足 5 个 meaningful words：提示现在有几个，不搜索。
   - 两个选项都没选：提示，不搜索。
   - 另一个搜索还在跑：提示，不搜索。
   - 同一个 term 已有结果：问 **View saved results** 还是 **Search again**。
5. 包括 Internet search 时，开始前再确认一次：约 11 分钟（实测），其中前 8 分钟 Google 和 Yahoo 用 Chrome，跑完前不要用 mouse、keyboard、clipboard。只做 AI search 时约 1-2 分钟（估计），不用确认。
6. Flask 启动一个 script，打开 Progress。写入：`search` 一行，`search_source` 每个 engine 和 AI 一行，`search_history` 一行（`new_search`）。

### B. 等待结果

1. Progress 每秒读一次 database，左边是 Internet search，右边是 AI search，每一步显示：等待、进行中、完成、失败。
2. 顺序：
   1. Google，然后 Yahoo，都用 Chrome。同时 Claude、ChatGPT、Copilot 用 API 在后台跑，不开窗口。
   2. Google 和 Yahoo 跑完，提示可以用电脑了。然后 Bing、DuckDuckGo、Gemini 用 Playwright 跑。
   3. 去广告和去重，Summary，Citation check。
3. Playwright 会打开 Edge 窗口，可能抢走 Chrome 的焦点，让 `Ctrl+A`、`Ctrl+C` 复制错窗口，所以等 Chrome 用完再开。
4. AI 在 Internet search 期间跑完，总时间只多 1 分钟左右。Citation check 最后做，可以和这次的 Internet 结果比较。
5. 全部完成后自动打开 Internet results。关掉网页不影响 script；再打开时，Home 上面有 "A search is running"，点了回到 Progress。

### C. 看 Internet results

1. 第一行：多少个 URL，来自几个 engines，原始结果多少条，去掉多少广告和重复。
2. 每条像 Google：title、URL、snippet，再加每个 engine 的名次。点 title 在新 tab 打开原网页。
3. 默认是综合排名。点 Google、Bing 等，只看这个 engine，按它自己的名次。
4. 先显示前 50 个 URL（参数），多于 50 个时，下面有 **Show all** 显示全部。不分页。最下面有 **Back to top**。
5. **Searched** 选日期，看同一个 term 更早的结果。**Search again** 只重做 Internet search，旧结果保留。

### D. 看 AI results

从上到下：

1. **Full answer of each LLM 和 Summary：** 最上面是四个完整回答的链接，下面是四个回答合起来的 summary。
2. **Disagreements：** 有矛盾的观点，每个 AI 的 ✓ 或 ✗。没有就不显示。
3. **Summary of each AI：** 四张卡片，各有 **View full answer**。
4. **Agreement and disagreement：** 所有观点的表格，分歧在最前面。点 ✓ 或 ✗ 弹出原句，再点 **Show in the full answer** 跳到完整回答里的那一句，并标黄。
5. **Citation check：** 每个 AI 一行的小结表，下面解释四个标签。点蓝色的 **Show every URL** 按钮看每个 URL 的明细：Title（下面是 URL）、Cited by、Status、In search engines、Checked。Title 用 API 给的，没有就用搜索结果里的，都没有显示 (no title)。没做过 Internet search 时，只显示能否打开，并提示先做一次。

最下面有 **Back to top**。**Search again** 只重做 AI search，约 1-2 分钟。

**Full answer：** 四个 tabs，一个 AI 一个。显示 model、方式（API、网页、人工）、日期和全文，URL 可以点。全文按普通文字显示，不解析 Markdown。

### E. 看历史结果

有四个入口，都不重新搜索：

1. Home 的 Recent searches。
2. 输入时的相似历史搜索。
3. History 的 **Saved searches**：一个 term 一行，点 Internet 或 AI 那一格。
4. 结果页的日期。

点开旧结果时，`search_history` 加一行（`view_result`）。刷新网页不记，新搜索完成后自动打开也不记。History 的 **Activity** 按时间列出 `search_history`。

### F. 出错时

| 情况 | GUI 显示 | 用户可以做 |
|---|---|---|
| 某个 engine 失败 | 红框：engine 名和错误。其他结果照常显示 | Search again |
| 某个 AI 失败 | 红框：AI 名和错误。"Agreement" 改成 "All answers agree" | **Paste an answer**：复制 prompt，到网页上问，贴回答案，自动重做 summary 和引用核对 |
| 只有 1 个 AI 有回答 | 只显示完整回答，没有 summary | Paste an answer |
| Summary 失败 | 红框：错误。完整回答照常显示 | 修改程序后点 **Run the summary again** |
| 全部失败，或 script 中途死了 | 红框：错误 | Search again |

`search.status`：至少一个 engine 或 AI 成功就是 `done`，否则是 `failed`。Summary 的错误写在 `search.error`。

## 3. 和要求对照

| 要求 | 来源 | 在哪里 |
|---|---|---|
| 网页 GUI，输入 search term | GUI 1 | Home |
| 仿照 search engine，再改进 | GUI 2 | Home、Internet results；改进是四个创意功能 |
| 两个选项：Internet search、AI search | GUI 3 | Home 的两个选项（默认都选）和一个 Search 按钮；结果页的两个 tabs |
| 把 term 交给 Data Ingestion Engine | GUI 4 | A6 |
| 至少显示 50 个 URL | GUI 5 | C1、C4 |
| Summary 带 file links，看各个 AI 的回答 | GUI 6 | D1、D3、Full answer |
| 搜索结果和 Google 相似 | 教授回复 | C2 |
| 历史搜索结果，可选更早的日期 | 教授要求 | E |
| 至少 5 个词 | steps 3-4 | A1、A4 |
| 完全相同的 term 问一次 | 决定 | A4 |
| 一次只跑一个 | 决定 | A4、A6 |
| 失败时记录错误，其他继续 | 决定 | F |
| 人工导入 AI 回答，重做 summary | 决定 | F |
| 记录每次新搜索和查看旧结果 | 决定 | A6、E |
| 相似历史搜索 | 创意 1 | A2 |
| 综合排名，只看某一个 engine | 创意 2 | C2、C3 |
| 共识与分歧，原句，找不到的标黄 | 创意 3 | D2、D4 |
| 引用核对 | 创意 4 | D5 |

Tables 要改一处，已写进 [table-design-todo.md](table-design-todo.md)：`search` 删掉 `mode`，因为一次搜索可以两种都做。Summary 和 Citation check 的进度不用加列，从 `summary` 有没有这一行、`cited_url.checked_at` 有多少个空值就能知道。
