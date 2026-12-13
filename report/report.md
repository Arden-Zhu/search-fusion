# Search Fusion

**Data Ingestion Engine + Web GUI**

DSE I2400 - Advanced Web Scraping - Project Report

作者：Hao Zhu
日期：2026-12-08
GitHub：`https://github.com/Arden-Zhu/search-fusion`

> 本报告的正文先用中文写成，technical terms 保留 English，最终交付版会整份改写成英文。

---

## Executive summary（内容摘要）

我做了一个 Data Ingestion Engine（ETL）加一个 search-engine 风格的 web GUI，叫 **Search Fusion**。对一个 search term，它从四个 search engines（Google、Bing、Yahoo、DuckDuckGo）和四个 AI assistants（Claude、ChatGPT、Gemini、Copilot）收集结果，清洗、去重、保存进 SQL Server，再在一个网页里展示。

Internet 模式把四个 engine 的结果用 **Reciprocal Rank Fusion (RRF)** 合成一个综合排名。AI 模式把四个 AI 的回答做成一份 summary，并提供两个它们各自做不到的分析：**consensus / disagreement**（把回答拆成 claims，逐条核对每个 AI 支持还是反对，并验证引用的原句真的在回答里）和 **citation check**（打开每个 AI 给出的来源 URL，看它是否存在、是否也出现在本次 Internet 搜索里）。另外两个创意功能是 **similar past searches**（用 embedding 做语义近邻，避免重复搜索）和 **engine contribution analysis**（量化每个 engine 贡献了多少独有结果、广告占比、以及 engine 两两的 Jaccard overlap）。

核心发现有数据支撑：在 search 8 里，Google 贡献了 39 条只有它找到的 URL，而 Bing、Yahoo、DuckDuckGo 高度重叠（Yahoo 与 DuckDuckGo 的 page-level Jaccard 达 0.88，site-level 达 0.92）；Bing 的结果里广告最多（50 条里 11 条，22%）。在 citation check 里，四个 AI 给出的来源大多不在 Internet 搜索结果中，个别来源（search 8 的 Gemini）甚至返回 404/410，说明这个核对是有意义的。

---

## 1. Objective（目标）

本项目要做的是一个 Data Ingestion Engine 加一个 web GUI：对用户输入的一个 search term，自动从多个 search engines 和多个 AI assistants 采集结果，经过 Extract-Transform-Load 的流程清洗并保存到数据库，再用一个仿搜索引擎的网页把结果展示出来。

可度量的目标：

1. 覆盖**四个 search engines**（Google、Bing、Yahoo、DuckDuckGo）和**四个 AI assistants**（Claude、ChatGPT、Gemini、Copilot），由一个脚本自动 loop 跑完。
2. Internet 模式至少展示 **50 条 URL**（实际 87-106 条），去广告、去重，并给出一个综合排名。
3. AI 模式展示一份 **summary with links**：summary 里能点进每个 AI 的完整回答。
4. 数据库记录 search terms、每次 run、raw URLs、cleaned URLs、AI 输出、summaries。
5. 在基本要求之上，加入若干 creative features（见 §6）：综合排名、similar past searches、consensus/disagreement、citation check、engine contribution、历史结果回看。

设计上有一个贯穿全局的取向：**不存储可以算出来的东西**。综合排名、consensus 的分类、citation 的标签都不写进数据库，而是在显示时根据原始数据算出来。好处见 §3。

---

## 2. System overview（系统概览）

这一节从三个互补的角度介绍整个系统，为后面的细节铺底：**数据流**（图 1，数据从哪来、经过哪些处理、存到哪）、**控制流**（图 2，一次搜索按什么顺序发生）、**软件架构**（图 3，代码怎么分层、调用哪些外部服务）。贯穿三张图的是同一个结构：系统分两条数据路径，共用同一个 term 和同一个 GUI：**Internet search** 走 search engines，**AI search** 走 AI assistants；两条路径都把结果写进同一个数据库 `DE_WEB_SEARCH`，GUI 再从数据库读出来展示。

![图 1：系统数据流。一个 term 分别进入 Internet 搜索（四个 engine 的 Extract-Transform-Load）和 AI 搜索（四个 AI 的回答、summary、citation check），都写入 SQL Server；Flask + Vue 的 GUI 只从数据库读。](images/data_flow.png)

**图 1：系统数据流（data flow）。** 图 1 按 **Extract / Transform / Load** 三阶段展示数据的去向。一个 term 进来后分两路：Internet 一路对四个 engine 做 Extract（抓原始结果 + 截图）、Transform（去广告、去重）、Load（存干净 URL 列表）；AI 一路向四个 AI 收集回答，做 summary 和 citation check。两路产出的所有数据都写进 SQL Server 的 `DE_WEB_SEARCH`。最右边，Flask + Vue 的 GUI **只从数据库读**，不参与抓取，这把"采集"和"展示"彻底解耦。

**图 2 换一个角度，从控制流看一次搜索按什么顺序发生。** term 先过两道判断：是否够 5 个 meaningful words（不够就挡下，并回到继续输入）、是否存在语义相近的历史搜索（有就让用户直接看旧结果，避免重复消耗约 10 分钟的抓取）。真正要搜索时，一次只跑一个搜索，Internet 和 AI 两条 pipeline 并行跑，各自每一步都即时把结果存进数据库，最后一起汇入 GUI。图 2 只画编排；两条 pipeline 的完整细节分别画在 **图 2b**（Internet search / ETL）和 **图 2c**（AI search），把每条里的判断与出错恢复展开，而不是塞进一个方框里。

![图 2：主控制流。Enter a search term -> 判断是否够 5 个 meaningful words（不够就回到输入）-> 若有相近的历史搜索，可直接打开旧结果 -> 否则一次只跑一个搜索，分叉成 Internet（ETL）和 AI 两条 pipeline -> 在 GUI 展示结果。](images/software_flowchart.png)

**图 2：主控制流（main control flow）。** 两道判断（meaningful words、相近历史搜索）决定要不要真的发起搜索；真正的搜索一次只跑一个，分叉成两条 pipeline，最后在 GUI 汇合。每一步完成就把结果写进数据库，GUI 只从数据库读。图 1 关注"数据存成什么"，图 2 关注"按什么次序做"；两条 pipeline 在图 2b、图 2c 展开。

![图 2b：Internet search（ETL）细节。对四个 engine 逐个处理：先选抓取方式（Google/Yahoo 走用户自己的 Chrome，Bing/DuckDuckGo 走 Playwright），逐页翻直到抓够 50 条或没有新结果（翻页间等待），保存截图/HTML 和 raw_result；若某页加载失败就记录错误、跳过该 engine；四个 engine 都完成后去广告、规范化 url_key、去重，存入 clean 列表，RRF 排名在显示时计算。](images/software_flowchart_internet.png)

**图 2b：Internet search（ETL）细节。** 这里把 Internet 一路展开：每个 engine 的抓取方式分支、逐页循环加 10-20 秒等待、单个 engine 的失败路径（记录错误、跳过该 engine、其余照跑），然后是 Transform（去广告、canonical `url_key`、去重）、Load（`clean_url` + `clean_url_source`），以及在显示时计算的 RRF 排名（§3.2、§4、§6.1）。

![图 2c：AI search 细节。对每个 AI，按 API（Claude、ChatGPT、Copilot/Azure）或 web（Gemini）取答，取不到时可手工粘贴兜底；保存每个回答；把四个回答汇成带各 AI 立场和引用句的 claims；校验每句引用是否真的出现在回答里（找不到就标记且不计分）；再逐条打开 AI 给的来源 URL，分类为 in_results / not_in_results / not_found / unverified。](images/software_flowchart_ai.png)

**图 2c：AI search 细节。** 这里把 AI 一路展开：每个 AI 的 api / web / manual 分支、把四个回答汇成 claims 并记录各 AI 立场与引用句的 summary、引用句校验门（找不到的引用句被标记且不计分，§6.3），以及逐条打开来源 URL 并归入四个标签的 citation check（§6.4）。和别处一样，summary、共识和引用标签都在显示时计算、不落库（§3.2）。

技术栈与分层如图 3：

- **Python** 写 ingestion 脚本（ETL），**Playwright** 驱动浏览器抓取。
- **SQL Server 2025** 存数据，**pyodbc** + 纯 SQL 访问。
- **Flask** 提供一组 JSON API，**Vue 3 + Bootstrap 5** 写前端页面。
- 一个关键约束：**web 和 script 只通过数据库通信**。脚本跑搜索、写数据库；网页读数据库、展示。两者不直接调用对方，所以搜索可以在命令行跑，也可以从网页触发，互不影响。

![图 3：软件架构。左列四层：Web page（Vue 3.5 + Bootstrap 5.3）、Web server（Flask JSON API）、Data Ingestion Engine（Python 3.13）、Database（SQL Server 2025, VECTOR(384)）；右列是引擎调用的外部服务：Search engines、AIs、Other tools。](images/software_architecture.png)

**图 3：软件框架（software architecture）。** 左侧是 web page / web server / Data Ingestion Engine / database 四层，右侧是引擎调用的外部服务：四个 search engines（Google/Yahoo 用自己的 Chrome，Bing/DuckDuckGo 用 Playwright）、四个 AIs、以及 summary / similar searches / citation check 用到的工具。web 与 script 只通过 database 通信。

---

## 3. Database design 和 data processing

数据库是本项目的核心之一。这一节讲 `DE_WEB_SEARCH` 的 16 张表怎么组织，以及一条贯穿设计的原则：不存储能算出来的东西。

![图 4：DE_WEB_SEARCH 的 ER model，16 张表。左侧是搜索的骨架（search_term、search、search_source、page_capture），中间是 Internet 搜索（raw_result、clean_url、clean_url_source），右侧是 AI 搜索（ai_answer、cited_url、summary、claim 等）。](images/er_model.png)

**图 4：数据库 ER model（16 张表）。**

### 3.1 表的组织

16 张表分成四组：

- **搜索骨架**：`search_term`（去空格后的 term、meaningful_words 计数、embedding）、`search`（一次搜索，同一个 term 可搜多次）、`search_source`（一次搜索里的一个 engine 或一个 AI，带进度和错误）、`search_history`（用户动作日志）、`page_capture`（每一页的截图和 HTML 路径）、`source`（固定的 8 行：4 engine + 4 AI）。
- **Internet 搜索**：`raw_result`（原始结果，含广告，`is_ad` 标记）、`clean_url`（去重后一个 URL 一行，带 `url_key`）、`clean_url_source`（哪个 engine 以第几名找到这个 URL）。
- **AI 搜索**：`ai_answer`（每个 AI 的完整回答、method、model、cost）、`cited_url`（AI 给出的每个来源 URL，打开后的 http_status 和 check_result）、`answer_citation`（哪个 AI 引了哪个 URL）。
- **Summary**：`summary`（整体 summary）、`answer_summary`（每个回答的单条 summary）、`claim`（拆出的 claims）、`claim_position`（每个 AI 对每条 claim 的 stance、引用原句、以及这句是否真在回答里）。

### 3.2 "不存储、显示时算"

**综合排名、consensus 的分类、citation 的标签，都不写进数据库，而是查询时算出来。** 举例：

- 综合排名用 RRF，根据 `clean_url_source` 里每个 engine 的 rank 当场算（§6.1）。
- 一条 claim 是 agreement 还是 disagreement，根据 `claim_position` 里各 AI 的 stance 当场判定（§6.3）。
- 一个 citation 的标签（在结果里 / 不在结果里 / 打不开 / 无法核实），根据 `cited_url` 的 http_status 和与 `clean_url` 的比对当场算（§6.4）。

这样做的理由：公式会改。RRF 的参数、claim 的判定规则、citation 的标签口径，开发中都调过。如果把结果存进库，每次改公式都要回填历史数据；现在只改显示层的一个 pure function，所有历史搜索立刻跟着更新，原始数据一行都不用动。

数据库层面也有几个有意思的设计：

- `clean_url.url_hash` 是对 `url_key` 做 SHA2_256 的 **computed persisted column**，配合 `UNIQUE (search_id, url_hash)` 在数据库层保证同一次搜索内 URL 不重复。
- `search_term.embedding` 用 SQL Server 2025 的 **VECTOR(384)** 类型存 term 的向量，用于 similar past searches（§6.2）；`embedding_model` 记下模型名，只比较同一模型的向量。
- `search` 上有一个 filtered unique index `ux_one_running`，保证**同时只有一个搜索在跑**（一次 run 占用 Chrome，不能并发）。

---

## 4. Internet search: Data Ingestion Engine (ETL)

**这是两种搜索模式里的 Internet search，走 Extract-Transform-Load（ETL）流程。** 这一节讲 ingestion 引擎怎么把一个 term 变成数据库里干净、去重、带来源的 URL 列表，对应 §2 图 2b 里的 Internet pipeline 那条路。

### 4.1 Extract（搜索与抓取）

**我用两种抓取方式，按 engine 的反爬特性分配。** Google 和 Yahoo 对自动化浏览器敏感（Playwright 常遇到 CAPTCHA 或 HTTP 500），所以这两个用用户自己的 Chrome 打开结果页、复制整页 HTML 再解析；Bing 和 DuckDuckGo 用 Playwright 在后台窗口抓取，不占用键盘、鼠标、剪贴板。两种方式都会对每一页都**截图保存**，截图和 HTML 的路径记在 `page_capture` 表，文件本身在磁盘上。

每个 engine 翻页抓够 50 条原始结果（含广告），四个 engine 合计 200 条 raw results（见 §4.4 的表，三次搜索的 raw 都是 200）。

**关于 OCR：我没有用 OCR，而是直接从页面的 HTML 提取完整 URL。** The project instruction 建议对截图做 OCR，但搜索结果页上显示的并不是完整 URL，而是被截断、省略的面包屑式地址（breadcrumb）。如图 5，Google 把链接显示成 `https://my.clevelandclinic.org › health › diseases › 249…`、`https://www.nature.com › … › articles` 这种形式，真正的长 URL 被 `…` 截断。对截图做 OCR 只能读到这些残缺的地址，拿不到可以打开、可以去重的真实链接。直接解析页面的 HTML 才能拿到准确、完整的 URL，这是更可靠的工程选择。截图仍然照常保存，作为抓取的凭证。

![图 5：Google 搜索结果页。每条结果显示的是截断的面包屑式地址（my.clevelandclinic.org › health › diseases › 249…、nature.com › … › articles、healthcare.utah.edu › conditions › cancer-care › d…），真正的完整 URL 并不显示，所以对截图做 OCR 读不到可用的链接。](images/google_truncated_urls.png)

**图 5：搜索结果页只显示截断的 URL（以 Google 为例）。** 结果里的地址是省略过的面包屑（`… › 249…`、`… › d…`），OCR 读到的也只是这些残缺地址；完整链接要从页面 HTML 解析。

**那完整 URL 到底从哪拿？页面上显示的是截断面包屑，但每条结果的真实地址完整地藏在它的 `<a href="...">` 属性里。** 所以无论用哪种方式拿到页面，最后都汇到同一步：解析 HTML、读出每条结果链接的 `href`。**整个抓取过程都由脚本自动完成，没有任何人工点击、复制或读屏**；下面两种方式只是脚本采集 HTML 的手段不同，按 §4.1 开头说的分到不同的 engine：

- **Google、Yahoo**（用用户自己的 Chrome）：脚本**自动驱动** Chrome 打开结果页，再用程序模拟 `Ctrl+A` 全选、`Ctrl+C` 把**整页 HTML** 复制到剪贴板（键盘和剪贴板都是程序发出的指令，不用人动手），然后解析这段 HTML 取 `href`。
- **Bing、DuckDuckGo**（用 Playwright）：脚本用后台 Playwright 窗口**自动**加载结果页，直接取到页面 HTML 再解析取 `href`。

拿到 `href` 还有最后一步：有的 engine 不给直链，而是套一层自己的跳转。Bing 是 `bing.com/ck/a?u=a1<base64>`、Yahoo 是 `r.search.yahoo.com/…/RU=<编码>`、DuckDuckGo 是 `duckduckgo.com/l/?uddg=<编码>`；`unwrap()` 把这层跳转解开、还原成真实目标 URL（Google 的 anchor 一般就是直链）。这样四个 engine 最终都得到可以打开、可以 canonical 去重的完整 URL，全程不经过 OCR。

### 4.2 Transform（清洗）

**清洗分三步：去广告、URL 规范化、去重。**

- **去广告**：抓取时就标出广告结果（`raw_result.is_ad`），清洗时排除。广告的识别靠每个 engine 自己的页面标记：搜索引擎会把 sponsored 结果放进专门的广告容器、或打上专门的 class，解析 HTML 时据此判定（Google 看广告跳转链接 `/aclk` 或 `tads`/`bottomads` 容器、Bing 看 `.sb_adTA`、DuckDuckGo 看 `data-testid="ad"`、Yahoo 看 `div.ads`）。广告仍然留在 raw 表里，不删，只是不进入 clean 列表。
- **URL 规范化（清洗 URL 本身）**：同一个页面常常带着不同的"包装"出现：有的多了 `utm_`、`gclid` 等跟踪参数，有的带 `www.`、末尾斜杠或大小写差异。我对每个 URL 算一个 **canonical url_key**：去掉 scheme、去掉 `www.`、去掉末尾斜杠、去掉 `utm_` 等 tracking 参数、再把剩下的参数排序。这一步既把跟踪噪声清掉，也为去重提供统一的比较口径。（注意：存进 `clean_url` 的 `url` 字段仍是**完整真实**的 URL，供展示和打开；`url_key` 只作去重比较用，不替换展示的链接。）
- **去重**：`url_key` 相同就算同一个页面。同一个 URL 在不同 engine、甚至同一个 engine 里会多次出现，按 `url_key` 合并成一行。去重在同一次 search 内进行。

去重时记录每个 URL **被哪些 engine、以第几名找到**（`clean_url_source.engine_rank`），这为后面的综合排名和 engine contribution 提供了原料。

### 4.3 Load（保存）

**raw 和 clean 分两张表，原始数据永不改。** `raw_result` 存每个 engine 原样返回的每一条（含广告、含重复）；`clean_url` 存去广告去重后、一个 URL 一行的干净列表。这样做的好处：清洗规则改了（比如 canonical 规则调整），不用重新搜索，重算 clean 即可。原始证据和派生结果分离。

### 4.4 Automation（自动化）

**一个脚本输入一个 term，自动 loop 四个 engine 跑完整个 ETL**：

```
python -m search_fusion.run "search term"
```

下表是三次完整搜索的 ETL 实测结果，每个数字都来自数据库的查询：

| search | term | raw | ads | duplicates removed | clean URLs | 各 engine distinct (G/B/Y/D) |
|---|---|---|---|---|---|---|
| 8 | Childhood cancer treatment best hospitals Europe Asia "Latin countries" | 200 | 13 | 96 | **91** | 49 / 39 / 48 / 50 |
| 9 | Childhood cancer morbidity rate "ethnicity or race" | 200 | 17 | 77 | **106** | 50 / 39 / 44 / 50 |
| 10 | Childhood cancer early diagnosis methods | 200 | 21 | 92 | **87** | 45 / 30 / 46 / 50 |

三次搜索去重后都给出 87 条以上 URL，稳定超过要求的 50 条下限。广告和重复占了原始结果的一半左右（比如 search 8 的 200 条里，13 条广告加 96 条重复，剩 91 条），说明清洗这一步确实在起作用。

![图 6：三次搜索的 ETL 产出。四个 engine 合计 200 条 raw，去广告后剩 187/183/179，去重后得到 91/106/87 条 clean URLs。](images/etl_funnel.png)

**图 6：ETL 清洗产出（search 8/9/10）。** 三次搜索都从 200 条 raw 出发，去广告、去重后稳定剩下 87-106 条 clean URLs，始终高于要求的 50 条下限；从 raw 到 clean 砍掉的大半是广告和重复，说明清洗这一步实打实在起作用。

---

## 5. AI search

AI 模式对同一个 term 问四个 AI assistants，把回答存库、做 summary，再做两项分析（§6.3、§6.4）。这一节先讲采集和 summary。

**四个 AI，统一一个 prompt。** 四个来源的接入方式（见图 3）是：

- **Claude**：通过 Claude API（Sonnet 5.5，开启 web search）。
- **ChatGPT**：通过 OpenAI Responses API（开启 web search）。
- **Gemini**：通过它的网页版，用 Playwright 抓取，不登录。
- **Copilot**：题目原本指定 Copilot，但它没有稳定的程序接口；按教授的建议，这一位用 **Azure OpenAI（gpt-5-mini）** 代替（`source` 表里记为 `Copilot (Azure OpenAI gpt-5-mini)`）。

四个 AI 拿到的是**同一个 prompt**（限 400 词以内、要求 cite sources、给出完整 URL），这样回答才可比。`ai_answer.method` 记下每个回答是 api、web 还是 manual。API 优先；如果某个 AI 失败，可以人工把回答粘贴进来（method = manual），再重做 summary。

**Summary 用 Claude Sonnet 5.5。** 它把四个回答合成一份 overall summary，并给每个回答一条单独的 summary。

![图 7：AI results 页顶部。四个 AI 的 full-answer 链接，下面是把四个回答合起来的 overall summary。](images/gui_ai_summary.png)

**图 7：AI results 页顶部的 full-answer 链接 + overall summary。** summary 上方四个 tag, 可以点进去看每个 AI 的完整回答。

![图 8：Full answer 页，展示某个 AI 回答的完整原文，顶部可在四个 AI 之间切换。](images/gui_full_answer.png)

**图 8：Full answer 页。** 每个 AI 的完整回答原样存在 `ai_answer.answer_text`，这一页展示原文；从 consensus 表点"原句"进来时，会高亮定位到那句话（§6.3）。

### 5.1 AI search 的成本

**Internet search 不用任何付费 API:它靠爬网页,所以不花钱。AI search 调用两个付费 API,另外两个 AI 槽对本项目是免费的。** Claude 走 Claude API、ChatGPT 走 OpenAI Responses API,两者付费;Gemini 从网页读取,Copilot 槽跑在 Azure credits 上,所以这两个对项目都是 $0。每个回答的真实成本由 API 报告的 token 用量乘以 `config.toml` 里的费率算出,存进 `ai_answer.cost_usd`;summary 的成本同样存在 `summary.cost_usd`。

| model | input($ / 百万 token) | output($ / 百万 token) |
|---|---|---|
| Claude Sonnet 5.5(回答 + summary) | 2.00 | 10.00 |
| ChatGPT / OpenAI(回答) | 2.00 | 10.00 |

web search 约 $0.01 一次,cached input $0.10 / 百万 token;Gemini(网页)和 Copilot(Azure credits)对项目为 $0。

从数据库读回的三次搜索实测成本(USD):

| search | Claude | ChatGPT | Gemini | Copilot | summary | 合计 |
|---|---|---|---|---|---|---|
| 8 | 0.0520 | 0.1144 | 0 | 0 | 0.0460 | **0.21** |
| 9 | 0.0462 | 0.1052 | 0 | 0 | 0.0372 | **0.19** |
| 10 | 0.0519 | 0.0287 | 0 | 0 | 0.0415 | **0.12** |

所以一次完整的 AI search(四个回答加 summary)大约 **$0.12 到 $0.21**,约合 10-20 美分;Internet search 在 API 上不增加任何成本。有四点压住了成本:**看一条已保存的结果只读数据库、不发任何 API 调用**(§3.2、§6.6);共享 prompt 要求每个 AI 在 400 词以内作答,限住了 output token;summary 只按需(重)建,不会自动重复;以及 `ux_one_running` 锁(§3.2)保证不会同时跑两次搜索、也就不会同时出两份账单。

---

## 6. Creative features（创意功能）

这一节是额外做的创意功能，每个都解决一个基础要求没覆盖的问题，并配一张截图。

### 6.1 Combined ranking（RRF 综合排名）

**基础只要求把 URL 列出来，没要求排序；可四个 engine 各给一份排名，到底该信谁的？** 我用 Reciprocal Rank Fusion (RRF) 把四份排名合成一个总排名：一个 URL 在某 engine 排第 r 名，就得 1/(k+r) 分（k=60），四个 engine 的分相加就是综合分。好处是：被多个 engine 都找到、且普遍靠前的 URL 会排到最前，单个 engine 的偶然高位不会主导。

![图 9：Internet results 页。标题行给出 91 URLs、200 raw、13 ads、96 duplicates；chips 可按 engine 过滤；每条结果下方的 tag 显示它被哪些 engine 以第几名找到。](images/gui_internet_results.png)

**图 9：Internet results（综合排名 + 来源 tag + 过滤 chips）。** 以 search 8 为例，排第一的 "World's Best Pediatric Cancer Hospitals in 2026" 被 Bing #1、DuckDuckGo #1、Yahoo #1、Google #15 找到：四个 engine 几乎一致看好，所以综合排第一。每条结果下方的 tag 让排名**可解释**；上方 chips（All 91 / Google 49 / Bing 39 / Yahoo 48 / DuckDuckGo 50）可只看某一个 engine。综合分和 tag 都是显示时算的，不进库。

### 6.2 Similar past searches（相似历史搜索）

**基础要求没管"同一个问题别重复搜"；而一次完整搜索要约 10 分钟，重复搜很浪费。** 所以输入 term 时，系统主动提示语义相近的历史搜索，让用户选择看旧结果还是重新搜索。每个 term 用本地 embedding 模型（fastembed 的 bge-small-en-v1.5，384 维）算向量，存进 `search_term.embedding`（VECTOR(384)）。新输入时实时算向量，和历史 term 做近邻匹配。

![图 10：Home 输入 "Childhood cancer incidence rate by race and ethnicity"，系统提示相似的历史搜索 "Childhood cancer morbidity rate 'ethnicity or race'"，并高亮不同的词。](images/gui_home_similar.png)

**图 10：相似历史搜索建议。** 图 10 里，新输入和历史 term 用词不同（morbidity vs incidence、措辞不同），但语义相近，系统把它找出来并**高亮不同的词**。它只提示、不自动替换：用户仍可选择重新搜索。这避免了对同一个问题反复消耗 10 分钟的搜索。顶部的 "6 meaningful words" 是对 meaningful-word 下限的实时校验（题目要求至少 4-5 个，本项目取 5；fillers 和 AND/OR/NOT 不计）。

### 6.3 Consensus 和 disagreement（共识与分歧）

**基础要求只到"给一份 summary"为止，看不出四个 AI 在哪一致、哪冲突，summary 还可能把分歧抹平。** 所以我把四个 AI 的回答拆成一组匿名 claims，逐条标出每个 AI 是 support、contradict 还是没提到，并验证引用的原句真的在回答里。这正是 summary 本身回答不了的问题：四个 AI 到底在哪里一致、哪里冲突。

![图 11：Disagreements 卡片。一条 claim "American Indian or Alaska Native children had the highest incidence, at 20.2 per 100,000"，ChatGPT 支持、Gemini 反对、Claude 和 Copilot 没提到。](images/gui_ai_disagreement.png)

**图 11：分歧卡片（search 9）。** 分歧排在最前面，因为分歧最有信息量。图 11 这条里 ChatGPT 支持、Gemini 反对。

![图 12：Agreement/disagreement 表。每行一条 claim，标注 Disagreement / Agreement / Partly mentioned；每个 AI 一列，✓ 支持、✗ 反对、- 没提到；点一个标记弹出该 AI 的原句。](images/gui_ai_claims.png)

**图 12：consensus 表 + 原句 popover（search 9）。** 点任一标记会弹出该 AI 说这话的**原句**，并可"Show in the full answer"跳到原文定位。关键的诚实设计：程序会核对这句原句是否真的出现在该 AI 的回答里，**找不到就标黄、不计入**（`claim_position.quote_found = 0`），防止 summary 模型凭空给某个 AI 安一个立场。search 9 的 10 条 claim 分为 1 条 disagreement、2 条 agreement、7 条 partly mentioned。一个必要的 caveat：**共识不等于正确**，四个 AI 可能一起错（这点和做 summary 的 AI 身份，详见 §9）。

![图 13：三次搜索的 claim 共识分解。每次搜索的 claims 按 Agreement / Partly mentioned / Disagreement 分类计数。](images/consensus_breakdown.png)

**图 13：共识分解（search 8/9/10）。** 多数 claim 落在 "partly mentioned"（只有部分 AI 提到），真正的 agreement 和 disagreement 都偏少；search 9 出现 1 条分歧，search 10 一致度最高（6 条 agreement）。这把"四个 AI 到底有多一致"量化了出来。

### 6.4 AI citation check（引用核对）

**基础要求把 AI 的回答当结果存下来就完了，没人核对它引的来源是真是假。** 所以我把每个 AI 给出的来源 URL 都逐个打开一次，看它是否存在，并和本次 Internet 搜索结果比对，以发现 AI 可能编造或失效的来源。

![图 14：Citation check。小结表按 AI 给出 sources 数、在结果里 / 不在结果里 / 打不开 / 无法核实的计数；下面是每个 URL 的明细表。](images/gui_ai_citation.png)

**图 14：Citation check 小结 + 明细（search 9）。** 每个来源 URL 存进 `cited_url`，打开后记录 http_status 和 check_result，再和 `clean_url` 比对，得到四类标签：

- **in results**：页面能打开，且 Internet 搜索也找到了同一页。
- **not in results**：页面能打开，但 Internet 搜索没找到。
- **not found**：HTTP 404/410 或域名不存在，可能是编造或已删除。
- **unverified**：对方拒绝核对（403/406、限流、超时、跳首页），页面可能仍在。

search 9 的发现：四个 AI 共给出 16 个来源，但大多**不在** Internet 搜索结果里（Claude 5 个来源里 4 个不在、ChatGPT 2 个里 1 个不在），说明 AI 的信息来源和搜索引擎的 top 结果有明显差异。在 search 8 里，Gemini 的 9 个来源中有 3 个直接返回 not found：这正是核对的价值所在。两个诚实边界各讲一次：**打不开或不在结果里不等于编造**（可能是付费墙、反爬、或页面已迁移）；**Gemini 网页版的 URL 可能来自它的 memory 而非一次真实检索**，表格下方对此做了说明。

![图 15：search 8 的引用核对结果。每个 AI 给出的来源 URL 按 in results / not in results / not found / unverified 分类。](images/citation_outcomes.png)

**图 15：引用核对结果（search 8）。** 四个 AI 给出的来源大多**不在** Internet 搜索结果里（橙色占大头），其中 Claude 命中最多；Gemini 有 3 条直接 **not found**（红色，404/410 或域名不存在）。这正是核对的价值：不逐个打开，这些失效或自成一体的来源不会被发现。

### 6.5 Engine contribution analysis（引擎贡献分析）

**基础要求只说"去广告、去重、给够 50 条 URL"，却没问"这些结果到底靠哪个 engine 撑起来"。** 这个功能对一次 Internet 搜索，量化每个 engine 的贡献：它给出多少 distinct、其中多少是只有它找到的、广告占多大比例，以及四个 engine 两两之间有多重叠。

![图 16：Engine comparison 页。上部 stacked bars 把每个 engine 的 50 条链接拆成 distinct / within-engine duplicates / ads；中间贡献表给出 links、distinct、only-this-engine、share、sites、ad share；下部是 page 和 site 两个 Jaccard overlap 矩阵的热力图。](images/gui_engine_comparison.png)

**图 16：Engine comparison（bars + 贡献表 + 两个 overlap 矩阵，search 8）。** 这一页同时回答三个问题：

1. **每个 engine 的 50 条里有多少是有效的？** bars 把链接拆成 distinct（蓝）、within-engine duplicates（橙）、ads（青）。Bing 的 50 条里有 11 条广告（ad share 22%），是四个 engine 里最高的；Google 和 DuckDuckGo 没有广告。
2. **谁贡献了独有结果？** 贡献表的 "Only this engine" 列：Google 独有 39 条、Yahoo 2 条、Bing 和 DuckDuckGo 为 0。Google 最独特。
3. **engine 之间有多重叠？** 两个 Jaccard 矩阵（同一 page、同一 site）：Google 和其他三家的 page-level Jaccard 只有 0.09-0.11，而 Bing、Yahoo、DuckDuckGo 彼此高度重叠（Yahoo-DuckDuckGo page 0.88、site 0.92）。这说明 Bing/Yahoo/DuckDuckGo 的结果相近，Google 则提供了最多差异化的信息。

这些数字全部在显示时从 `clean_url_source` 和 `raw_result` 算出，不新增任何存储。它也为 §9 的一个 limitation 提供了量化依据：Bing/Yahoo/DuckDuckGo 高度重叠，在综合排名里近似"重复投票"。

![图 17：search 8 的 page-level Jaccard overlap 热力图。四个 engine 两两的重叠度，颜色越深越重叠。](images/engine_overlap.png)

**图 17：引擎重叠热力图（search 8，page-level Jaccard）。** 一眼可见：Google 和其他三家几乎不重叠（0.09-0.11，浅色），而 Bing、Yahoo、DuckDuckGo 彼此高度重叠（深色，Yahoo-DuckDuckGo 达 0.88）。所以 Google 提供了最多差异化结果，另外三家更像在"重复投票"。

### 6.6 历史结果回看 + Run Search Again

**基础要求只管"搜一次、存一次"，没管搜过的结果怎么回看、也没提醒你看的是不是旧数据。** 四个入口可以直接看历史搜索的保存结果，不触发新搜索；看旧结果时明确标出它是什么时候搜的，并提供一键重搜。

![图 18：旧结果的标题行。显示搜索时间 "Nov 25, 2026, 6:38 PM"，一个黄色 "older result" 徽标，一个日期下拉框，一个 "Run Search Again" 按钮。](images/gui_older_result.png)

**图 18：旧结果的时间标注 + Run Search Again（本次改进，功能 B）。** 同一个 term 可能搜过多次。看结果时，标题行加粗显示**该次 search 的时间**；如果看的不是最新一次，显示黄色 "older result" 徽标；日期下拉框可在同一 term 的多次搜索间切换；"Run Search Again" 一键发起新搜索（旧结果保留）。这解决了一个实际困惑：以前看旧结果时不知道数据有多旧。

![图 19：History / Saved searches。每个 term 一行，列出 Internet 和 AI 搜索各自最近一次的时间和结果数，可点进去看。](images/gui_history_saved.png)

**图 19：History / Saved searches。** 所有搜索过的 term 集中在这里，每行给出 Internet / AI 两种搜索的时间和数量，点击进入对应的保存结果。

**History 还有一张只增不改的操作日志。** Saved 看的是"搜过哪些 term"，Activity 看的是"按时间发生过哪些动作"。`search_history` 表记录每一次新搜索、每一次查看旧结果，是一份完整的 transaction log，也是对"数据从哪来、什么时候来"的审计轨迹。

![图 20：History 的 Activity 标签，一张只增不改的动作日志，记录每一次 new search 和 view result。](images/gui_history_activity.png)

**图 20：History / Activity 操作日志（transaction log）。** `search_history` 只追加、不修改，记录每一次动作（新搜索、看旧结果）；配合上方的 Saved 页（图 19），用户能完整回看做过什么。

---

## 7. Web GUI 全览

GUI 叫 Search Fusion，仿常见搜索引擎的样子再做改进，英文界面。这一节把前面没单独展示的页面补齐，让整个界面可一览。

GUI 用 Vue 3 + Bootstrap 5 写，没有 build step。前面各节已经展示了：Internet results（图 9）、Engine comparison（图 16）、AI results 的 summary / disagreement / claims / citation（图 7、10、11、12）、Full answer（图 8）、History 的 Saved 和 Activity（图 19、图 20）。下面是起点和过程两页。

![图 21：Home 页。logo、搜索框、Internet / AI 两个勾选、Search 按钮，下方是最近的搜索。](images/gui_home.png)

**图 21：Home 页。** 一个仿搜索引擎的入口：输入 term，勾选 Internet 和/或 AI，开始搜索。输入时实时校验 meaningful words（图 10）并提示相似历史搜索。

![图 22：Progress 页。搜索进行时，左栏四个 engine 加"去广告去重"的进度，右栏四个 AI 加 summary、citation check 的进度；顶部提醒 Google/Yahoo 用 Chrome 期间不要碰电脑。](images/gui_progress.png)

**图 22：Progress 页。** 一次完整搜索约 10 分钟，这一页实时显示每个 engine 和 AI 的状态。因为 Google 和 Yahoo 要用用户的 Chrome（占用屏幕、键盘、剪贴板），页面顶部会醒目提醒**这段时间不要碰电脑**；Google/Yahoo 跑完后提示恢复可用。（本图为展示构造的运行中状态。）

GUI 满足三条硬性要求：Internet 模式展示 ≥50 条 URL（实际 87-106，图 9）；两种搜索模式（图 21）；AI 模式给出带链接的 summary（图 7）。

---

## 8. Implementation / 技术细节

这一节讲几个关键的工程取舍。整体分层见 §2 图 3。

**架构：web 和 script 只经数据库通信。** Flask 启动 Python 搜索脚本，一次只跑一个（数据库的 `ux_one_running` index 强制）；脚本写库，网页读库。这样搜索既能从命令行跑，也能从网页触发，两边看到的是同一份数据。

**模块职责**（code 清单见 zip）：

| 模块 | 职责 |
|---|---|
| `engines/` | 四个 engine 的抓取（Chrome-copy 与 Playwright 两种） |
| `clean.py` | Transform：去广告、跨 engine 合并去重 |
| `urls.py` | canonical url_key 归一（pure function） |
| `similar.py` | term 的 embedding 与近邻匹配 |
| `summary.py` | 调 summary 模型，拆 claims，核对原句 |
| `citations.py` | 打开 AI 来源 URL，判定标签 |
| `web/` | Flask JSON API（api.py、queries.py）+ Vue 前端（static/） |

**测试与功能验证。** 项目有 **32 个自动化测试,全部通过**,且完全离线运行:不向任何 search engine 或 AI 发请求,citation check 要打开的页面由一个本地小 HTTP server 代替。下表按验证的行为分组。

| 验证的行为 | 测试检查什么 | 结果 |
|---|---|---|
| meaningful-word 门槛 | 2 词的 term 被拒;outline 的五个 term(6/5/5/6/9 词)通过;filler 和 AND/OR/NOT 不计数 | pass |
| term 规范化 | 一个 term 的 saved 与 searched 两种形式;忽略标点与引号后两个 term 相等 | pass |
| 广告识别 | 每个 engine 自己的广告容器里的 sponsored 结果(Google `tads`/`aclk`、Bing `.b_ad`、Yahoo `div.ads`、DuckDuckGo `data-testid="ad"`)被标 `is_ad` | pass |
| 结果解析 | 从保存的 HTML 解析出每个 engine 的 organic 标题 / URL / snippet | pass |
| redirect 还原 | Bing、Yahoo、DuckDuckGo 的跳转链接还原成真实目标 URL | pass |
| canonical 去重 | 忽略 `www`、scheme、尾斜杠、`utm_*` 和 `gclid`,同一个页面得到同一个 `url_key` | pass |
| 端到端清洗 | 在保存的测试页上,4 x 50 条 raw 收敛为 33 条广告、92 条合并后的 URL | pass |
| RRF 综合排名 | 被两个 engine 找到的 URL 胜过单个 engine 的第一名;分数是各处 `1/(k+rank)` 之和 | pass |
| 共识分类 | agreement / disagreement / partly,且在回答里找不到的引用句不计分 | pass |
| 引用句校验 | 引用句只有真的出现在该 AI 回答里才被采信,编造的引用句被拒 | pass |
| engine contribution | `domain`、`jaccard` 与 overlap matrix(对角线、对称性)三个 helper | pass |
| 引用标签 | 本地 server 返回 200 / 404 / 403 / 301 / 超时,分别映射到 opens / not_found / unverified,以及四个展示标签 | pass |
| 相似历史搜索 | 同义的 term 被建议、无关的不被建议;embedding 有 384 个数 | pass |

相似搜索和保存页这两类测试只在本地有 embedding 模型和保存的结果页时才跑,否则会被跳过;在开发机上 32 个测试全部通过。

几个取舍的理由：

- **Vue 不用 build step**：课程项目在本机跑，vendored 的库 + 原生 ES module 省去 Node 构建链，评审者直接打开就能用。
- **Chrome-copy 抓 Google/Yahoo**：这两家对 headless 自动化敏感，用真实 Chrome 复制 HTML 最稳；代价是占用键鼠，所以 Progress 页要提醒。
- **参数集中**：所有可调参数（engine 顺序、RRF 的 k、每 engine 取 50 条）在 `config.toml`；API keys 和数据库连接串在 `.env`。

---

## 9. Limitations（局限）

这里集中讲 scope 和已知局限，用肯定语气，每个只讲一次。

- **综合排名里 Bing/Yahoo/DuckDuckGo 高度重叠**（§6.5 量化：Yahoo-DuckDuckGo site Jaccard 0.92），相当于近似"重复投票"，会让这三家都找到的 URL 在 RRF 里偏高。Google 的差异化结果反而可能被压低。
- **共识不等于正确，且裁判也是选手**：做比较和 summary 的是 Claude Sonnet 5.5，而它本身也是四个回答 AI 之一，所以它既当裁判又当选手；claims 匿名化只能减轻这个偏向，不能消除。此外 ChatGPT 与 Copilot 都基于 OpenAI 模型，彼此也天然容易一致。四个 AI 还可能一起错。
- **citation 的 not found / not in results 不等于编造**：可能是付费墙、反爬、页面迁移。Gemini 网页版的 URL 可能来自 memory 而非一次真实检索，已在界面注明。
- **一次 Internet 搜索约 10 分钟，其中 Chrome 占约 7-8 分钟**，期间需要用户不碰电脑。这是为了稳定抓取 Google/Yahoo 的代价，也符合"低频、有人值守"的原则（搜索引擎会封高频单 IP 抓取）。
- **单人、课程时间内完成**：抓取规则依赖各 engine 当前的页面结构，页面大改时需要维护。

---

## 10. Future work

- 把系统部署上 cloud，支持多人使用。
- engine 被拦截时自动切换到 Chrome-copy 方式。
- 接更多 AI；对清洗后的 source URL 抓取正文做二次分析（一个合理的下一步：真正的内容抓取应在去广告去重之后、针对原始来源，以降低对搜索引擎的请求量）。
- 把 citation check 的 unverified 项做重试与人工复核。

---

## 11. Conclusion（结论）

本项目做出了一个可用的 Data Ingestion Engine 加 web GUI：对一个 search term，自动从四个 search engines 和四个 AI assistants 采集结果，经 ETL 清洗、存入 SQL Server 的 16 张表，再在仿搜索引擎的网页上展示。它满足全部硬性要求（≥50 条去广告去重的 URL、带链接的 AI summary、完整的数据库记录，见 §13），并在其上加了六个创意功能。

有数据支撑的核心发现有两个。**Internet 侧**：四个 engine 并不等价 - Google 提供了最多独有结果（search 8 独有 39 条），与其他三家几乎不重叠（Jaccard 0.09-0.11，图 17），而 Bing、Yahoo、DuckDuckGo 高度重叠、近似"重复投票"；Bing 的广告也最多（22%）。**AI 侧**：四个 AI 给出的来源大多不在搜索引擎的 top 结果里，个别（Gemini）甚至打不开（图 15），说明"AI 给的链接"需要核对而不能照单全收；而它们的回答多数只是"部分一致"，真正的共识或冲突都不多（图 13）。

这些都建立在一个一贯的工程取向上：原始数据只存不改，排名、共识、引用标签都在显示时从原始数据算出来（§3.2），所以口径一改、所有历史搜索立刻跟着更新，不必回填。

**伦理考量。** 本系统用于学术研究和来源比对。它把对 search engine 的请求保持在低频且有人看守:一次只跑一个搜索(`ux_one_running` 锁),Google 和 Yahoo 在用户自己的 Chrome 里驱动,这正合 outline 的提醒 - 搜索引擎会封禁来自单一 IP 的高频抓取;系统不绕过 CAPTCHA、登录或其他人机校验。将来若做正文抓取(§10),对象是去广告去重之后的原始来源页,而不是搜索引擎。采集到的结果保留其原始来源 URL 和标题。`data/` 和 `output/` 下的截图与页面 HTML 可能带有用户的 IP 和位置,因此不纳入版本库,也从不公开。

**AI 协助披露。** 本项目借助了 AI 编程助手(Claude Code)完成部分实现,以及起草和修订本报告。作者负责系统设计、运行了每一次搜索,并核对了结果与最终文字。系统内部,Claude Sonnet 5.5 负责写 summary 和 claim 分析,同时也是四个作答 AI 之一;这个"裁判也是选手"的重叠在 §9 讨论。

---

## 12. References（参考）

- Cormack, G. V., Clarke, C. L. A., & Büttcher, S. (2009). Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods. SIGIR 2009. 本项目综合排名用的 RRF 算法（§6.1）。
- BAAI `bge-small-en-v1.5` 句向量模型，经 `fastembed` 库调用。similar past searches 的 384 维 embedding（§6.2）。
- Jaccard, P. (1912). The distribution of the flora in the alpine zone. New Phytologist. engine overlap 用的 Jaccard 相似度（§6.5）。
- DSE I2400 "Advanced Web Scraping" 课程 project outline（spec）。任务要求与评分口径。
- 工具与框架：Playwright、Flask、Vue 3、Bootstrap 5、SQL Server 2025、pyodbc。

---

## 13. Mapping to spec steps 1-20

下表证明 ETL 部分（spec step 1-20）完整覆盖。spec 的内部交叉引用有错位，这里按**内容**对应。

| step | spec 要求 | 本项目怎么做 | 在哪 |
|---|---|---|---|
| 1 | 建数据库 | `DE_WEB_SEARCH`（SQL Server，spec 允许的等价替代） | §3 |
| 2 | 建表：terms / runs / raw / clean / AI / summaries | 16 张表 | §3，图 4 |
| 3-4 | term 至少 4-5 个 meaningful words | 输入时实时计数（下限取 5），fillers 和 AND/OR/NOT 不计 | §6.2，图 10 |
| 5 | 持久化 search terms | `search_term` 表 | §3 |
| 6 | Python 搜索脚本，输入 term | `search_fusion.run` | §4 |
| 7 | 截图 + 提取结果 URL | 每页截图存 `page_capture`；直接解析完整 URL（替代 OCR） | §4.1 |
| 8 | 存 raw URL 列表 | `raw_result` | §4.3 |
| 9 | 去广告 | `is_ad` 标记并排除 | §4.2 |
| 10 | 去重 | canonical url_key | §4.2 |
| 11 | 存去广告去重后的列表 | `clean_url` + `clean_url_source` | §4.3 |
| 12-14 | 扩展到 Bing / Yahoo / DuckDuckGo 并追加 | 四个 engine，结果合并进同一张 clean 表 | §4，图 9 |
| 15 | 一个脚本 loop 所有 engine | `run` 自动 loop 四个 engine | §4.4，图 2b |
| 16 | 改用 AI：Gemini / Copilot / ChatGPT / Claude | 四个 AI（Copilot 用 Azure OpenAI 代替） | §5，图 3 |
| 17 | 存每个 AI 输出 | `ai_answer` | §5 |
| 18-19 | 用 summarization engine 做 summary | Claude Sonnet 5.5 做 overall + 每个回答的 summary | §5，图 7 |
| 20 | 存 summaries | `summary` + `answer_summary` | §5 |
