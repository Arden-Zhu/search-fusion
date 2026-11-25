# Requirements Digest

`DSE I2400 PROJECT  OUTLINE.docx` 的原文要求、我们的理解、测试结果，以及打算做的 features。决定见 [decisions.md](decisions.md)。

## Steps 1-5: Database 和 search terms

**原文要求**

1. 创建 database `MY_CUSTOM_BOT`，用 MySQL 或 PostgreSQL。
2. 创建 tables，保存 search terms、script 产生的数据和各步骤的结果。
3. 每个 search term 至少 4-5 个词。原文的 5 个例子：
   - Childhood cancer morbidity rate "ethnicity or race"
   - Childhood cancer early diagnosis methods
   - Childhood cancer immunotherapy success rate
   - Childhood cancer treatment best hospitals USA
   - Childhood cancer treatment best hospitals Europe Asia "Latin countries"
4. Fillers、discourse markers 和类似的词不算词数。AND/OR/NOT 可以用，但也不算词数。
5. 保存 search terms。

**我们的理解**

- 原文没有说明为什么要保存 search terms。我们推断主要是为了让每个结果（URL、AI 回答、summary）能对应到它的 search term。显示历史搜索结果也要用到它。

## Steps 6-7: 搜索和提取结果

**原文要求**

6. 写一个 Python script，以 search term 为输入执行 Google search。原文附了一段 `webbrowser.open` 示例代码。
7. 从搜索结果中获取 "URL data"（Extract）：(a) 自动截图，(b) 用 OCR 处理截图。

**我们的理解**

- Step 6 的代码只是示例。
- Step 7 的 "URL data" 指搜索结果中的 URL 及其相关信息，不只是 URL。讨论主题 3 也写了 "URL data along with displayed info"。
- 教授为什么建议 OCR，原文没有说明。我们推断：`webbrowser.open` 拿不到页面内容，只能截图再识别；教授也可能认为截图不算 scraping search engine（讨论主题 1-3）。
- 在原文中，截图只用作 OCR 的输入，没有其他明确用途。

**测试结果（Google 前 3 页，1 个 term）**

- Playwright 访问 Google 第一次就出现 CAPTCHA，自己的 Chrome 没有出现。
- 复制网页的方法找到 29 条结果，title、完整 URL、snippet 全部都有。广告识别还没测到，因为这几页没有广告。
- 期间会占用屏幕和剪贴板，不能用电脑。

## Steps 8-10: 保存原始结果，去广告和去重

**原文要求**

8. 把 URL list 存入 database，方法不限。
9. 去掉广告，得到无广告的 URL list（Transform）。
10. 去掉重复的 URL。

**我们的理解**

- Step 8 写的 "step 6" 应指 step 7 提取的结果。
- Step 8 在去广告和去重之前，所以存的是原始数据，包括 title、URL、snippet、rank 和 ad 标记。

## Steps 11-13: 保存清洗结果，加入其他 search engines

**原文要求**

11. 把清洗后的 URL list 存入 database。
12. 修改 script，加入 Bing、Yahoo、DuckDuckGo 等。
13. 用新 script 重复 "steps 4 & 5"。

**我们的理解**

- Step 11 写的 "step 9" 应指 steps 9-10 都做完后的结果。
- Step 12 写的 "step 3 的 script" 应指 step 6 的 search script。
- Step 13 的 "steps 4 & 5" 可能指 steps 7-8（提取并保存）。这是推测。实际做法是：用新 engines 搜索，提取结果，再存入 database。

**翻页测试结果（term：Childhood cancer early diagnosis methods）**

- 四家都能取到 50 个不重复的 organic URL：Google 6 页，Bing 6 页，Yahoo 8 页，DuckDuckGo 点 3 次 "More results"。
- 四家各取前 50 条共 200 条，合并去重后是 103 个 URL。人工核对了这 200 条，没有问题。
- 每家改为只取前 50 条原始结果（含广告）：Google 6 页，Bing 4 页，Yahoo 5 页，DuckDuckGo 仍是 3 次 "More results"。去广告、合并去重后是 92 个 URL。
- Bing、Yahoo 和 DuckDuckGo 重复很多，Google 差别较大。
- Bing 识别出 20 条广告，Yahoo 识别出 23 条。Google 和 DuckDuckGo 这次没有广告，还没测到。
- Yahoo 用 Playwright 翻到第 2 页时返回 HTTP 500，用 Chrome 加复制没有问题。

## Steps 14-15: 合并结果，自动化 ETL

**原文要求**

14. "Load the data from step 8 to add data from step 6."
15. 写 Python code 自动化以上 ETL 步骤，script 要能循环不同的 search engines。

**我们的理解**

- Step 14 的原句不通。我们理解为把新 engines 的结果合并到已有结果里。所有 engines 共用一张清洗后的 table，去重后写入就完成了合并。
- Step 15 是把 steps 6-14 写成一个 script，输入一个 search term，自动跑完四个 engines。

## Steps 16-20: AI search 和 summary

**原文要求**

16. "Repeat step 7"，对象换成 Google Gemini、Microsoft Copilot、ChatGPT 和 Claude。
17. 把每个 AI 的输出存入 database。
18. 用你选择的 summarization engine 汇总这些输出。
19. Summarization engine 通常要 license，可以考虑 Copilot，因为教授"据其所知" CUNY 有 license。
20. 把 summary 存入 database。

**我们的理解**

- Step 16 是把同一个 search term 交给四个 AI，取得各自的回答，不必照搬截图和 OCR。
- Step 18 是把同一个 term 的四个回答汇总成一份 summary。
- Step 19 只是建议，不是必须用 Copilot。

**测试结果：Claude API（Sonnet 5.5 加 web search，term：Childhood cancer early diagnosis methods）**

- 可以用。11 秒得到 379 个词的回答，带 7 个来源，按公布价格估算约 $0.05。
- Web search 要设 `allowed_callers: ["direct"]`。第一次没设，回答里的引用是空的，还更贵（约 $0.08）。
- 7 个来源中，3 个也在四家 search engines 的 200 条结果里，另外 2 个其实也在，只是网址写法不同（`www.ncbi.nlm.nih.gov/pmc/articles/PMC...` 和 `pmc.ncbi.nlm.nih.gov/articles/PMC...` 是同一篇），剩下 2 个不在。

**测试结果：用 Playwright 打开 AI 网页（不登录，只打开，没有发送）**

- Gemini、ChatGPT：能打开，有输入框，没有出现 CAPTCHA。
- Copilot：要登录才能用。

**测试结果：Gemini 网页版（Playwright，不登录，同一个 term 和 prompt，发送一次）**

- 没有被拦，7 秒得到 335 个词的回答。
- 没有来源 URL，只写了机构和文章的名字，看不出它是否真的搜索了。
- Prompt 加上 `Give the full URL of each source.` 后再发送一次：280 个词，3 个 URL。2 个打得开，也在四家 search engines 的 200 条结果里；1 个（cancer.org）返回 HTTP 406，无法核实。
- 页面上会弹出解释术语的小窗，第二次被 script 误当成拦截。答案已从保存的网页里取全，script 已修。

**测试结果：ChatGPT API（`gpt-6.2-sol` 加 web search，同一个 term 和 prompt）**

- 可以用。16 秒得到 265 个词的回答，带 4 个来源，按公布价格估算约 $0.06。

**测试结果：用最后的 prompt（加上 `Give the full URL of each source.`）重跑 Claude 和 ChatGPT**

- 都正常。Claude：13 秒，343 个词，9 个来源，约 $0.05。ChatGPT：16 秒，283 个词，约 $0.03。
- Claude 正文里列的 9 个 URL 和 API 返回的引用完全一致。
- ChatGPT 正文列了 5 个 URL，API 只标了 3 个引用，另外 2 个它搜索时也打开或看到过。所以取来源时，两处都要取。

**测试结果：Azure OpenAI（Azure for Students，`gpt-5-mini` 加 web search，最后的 prompt）**

- 教授建议用它代替 Copilot API，因为 CCNY 的 Copilot 不含 API。它是 Azure 上的 GPT model，不是 Copilot 本身。
- 可以用。19 秒得到 294 个词的回答，带 5 个来源，正文列的 URL 和引用完全一致。
- 5 个来源中，3 个也在四家 search engines 的 200 条结果里，另外 2 个只有同一网站的其他页面。

**测试结果：用 Claude API（Sonnet 5.5）做 summary，同时做共识与分歧（旧 prompt）**

- 可以用。四个回答匿名后一次完成，16 秒，124 个词的 summary 加 11 条观点，约 $0.04。
- 37 处引用的原文全部能在原回答里找到。
- 第一次的 summary 和表格有矛盾。改成先列观点、每条只讲一件事、再按观点写 summary 后，两者一致。
- 局限：原文找得到，不等于原文支持整条观点。例如 "persistent localized pain" 被算作支持 bone pain。这个 term 没有出现互相矛盾的观点。
- 矛盾的识别：人为把 ChatGPT 回答里的两句改成相反的意思再跑一次（只用于测试），两处都被识别出来，没有误报。38 处原文都找得到。
- 有分歧时，summary 只标出支持的 AI，没有写有人反对。

**测试结果：按 table 设计重写的 summary prompt（同样的四个回答）**

- 可以用。一次调用返回每个回答的 summary、观点、合起来的 summary，21 秒，约 $0.04。
- 最后的 prompt 跑了 9 次：真实的四个回答 3 次，三个回答 1 次，两个回答 1 次，人为放入两处矛盾 4 次。没有误报矛盾，每次两处矛盾都被识别出来，307 处原文全部找得到。
- 每个回答的 summary 37-58 词，合起来的 104-146 词，没有写出回答的代号和 URL。
- 试过不让 Claude 返回 `not_mentioned`：会漏掉一些 AI，一次漏了一处矛盾，一次把同一个 AI 列了两次。
- 试过让合起来的 summary 跳过有矛盾的观点：两次里有一次没遵守，直接写了其中一方的说法。
- 局限：合起来的 summary 偶尔会写进观点里没有、但回答里有的事实；"支持"仍偏松；每次列出的观点不完全一样。

## GUI

**原文要求**

1. 做一个网页 GUI，让用户输入 search terms。
2. 要美观。教授建议先仿照常见 search engine，再做改进。
3. 两个选项：Internet search 和 AI search。
4. 把用户输入的 term 交给 Data Ingestion Engine。
5. Internet search 至少显示 50 个 URL。
6. AI search 显示 summary，并带有 "embedded file links"，查看各个 AI 的回答。
7. 完成。

**我们的理解**

- 用户可以输入任意 term，不限于原文的 5 个例子，并且要实际跑一遍 pipeline。
- "file links" 指点击后能看到某个 AI 的完整回答，不一定是文件。
- 教授回复（11-25）：搜索结果显示成和 Google 相似，怎么做由我们决定。我们理解为不需要抓网页正文。

**测试结果：在 Edge 的网页里点按钮，由 Flask 启动 script**

- Chrome 在 0.3 秒内自动跳到最前面，不用额外处理。只测了一次，没有测 Chrome 最小化或没开的情况。

## 讨论主题

**原文要求**

1. 什么时候 scrape：最好在去重和去广告之后，这样次数最少。因为 search engine 不允许单个 IP 大量 scraping。
2. 最大的好处：真正的 scraping 不在 search engine 上做，而在原始网站上做。
3. 挑战：需要一个 screen capture tool，收集并保存 URL 和页面显示的信息。

**我们的理解**

- 主题 2、3 里的 "step 1" 指主题 1 的做法，不是创建 database 的 step 1。
- 这里的 scrape 指打开清洗后的 URL，抓取网页正文。Steps 1-20 和 GUI 都没有要求抓正文。
- 主题 3 的 screen capture tool 就是 step 7a 的截图。

## 打算做的 features

### 教授要求的

1. **历史搜索结果：** 教授在课上说过（凭记忆），presentation 时没有时间等在线搜索，所以会展示历史搜索结果。GUI 要能直接显示 database 里保存的结果，不重新搜索。Internet search 和 AI search 都包括。

### 创意的

教授说会对额外的创意加分。先完成基本要求，再做这些。

1. **相似历史搜索：** 历史搜索结果的增强。把每个 search term 的 embedding 存入 database。用户输入新 term 时，显示语义相似的历史 terms 和搜索日期，由用户选择看旧结果还是重新搜索，不自动替换。相似度的门槛要实测。
2. **综合排名：** 用各 engine 的 rank 算出总排名，并显示每个 URL 被哪些 engines 找到。
3. **AI 共识与分歧：** Summary 分成四个 AI 都同意的和互相矛盾的。
4. **AI 引用核对：** 检查 AI 引用的 URL 是否打得开，是否也出现在 search engines 的结果里，找出可能编造的来源。

### 相似历史搜索的测试结果

用本地 model（`fastembed` 加 `bge-small-en-v1.5`）和原文的 5 个 terms 测试。每个 term 384 个数字，model 65 MB，计算一个 term 约 5 ms，下载后可以离线运行。

| 新 term（每类 5 个） | 最高相似度 |
|---|---|
| 意思相同，换了说法 | 0.88-0.91，5 个都配对正确 |
| 相近，但问的不同 | 0.78-0.91 |
| 无关 | 0.49-0.57 |

- 无关的 terms 很容易排除。
- "意思相同"和"相近但不同"分不开，例如 USA 和 Canada 的 best hospitals 是 0.91。所以只能提示，不能自动替换。

### 综合排名的测试结果

用之前保存的搜索结果（1 个 term，每家前 50 条原始结果，去广告、合并去重后 92 个 URL）计算。

- 能用。四家都找到的 6 个，三家 18 个，两家 18 个，一家 50 个。
- Bing、Yahoo、DuckDuckGo 重复很多：Bing 的 31 个里有 29 个、Yahoo 的 34 个里有 28 个也在 DuckDuckGo 里。
- 局限：权重相同时，这三家等于重复投票。Google 的前 10 名里有 5 个在综合排名的前 13 名，另外 5 个在第 43-47 名。

### AI 共识与分歧的做法

1. 把四个回答匿名成 A、B、C、D，一起交给 Claude，按固定的 JSON 格式输出。和 summary 一次完成。
2. 拆成观点。每个观点记录各 AI 是支持、矛盾还是没提到，并附上原文句子。"没提到"不等于"矛盾"，也不存。
3. 用程序检查附的句子是否真的出现在原回答里，找不到就标出来。
4. GUI 用表格显示，并写明共识不等于正确。

局限：Claude 既是裁判又是选手，匿名只能减少偏向。

### AI 引用核对的做法

1. 取出 URL：正文里的和 API 标注的都取，合并去重。
2. 每个 URL 只访问一次，只看能否打开，不抓正文。
3. 用跳转后的网址，按去重时的同一套 URL 规则，和 search engines 的结果比较：完全相同、同一网站或都没有。
4. 打标签：

| 情况 | 标签 |
|---|---|
| 能打开，也在搜索结果里 | Also in search results |
| 能打开，但不在搜索结果里 | Exists, not in search results |
| 404 或域名不存在 | Not found（可能是编造的或已删除） |
| 403、406、超时，或跳到了网站首页 | Couldn't verify |

测试结果：

- 四个 AI 的来源和搜索结果比较（完全相同 / 只有同一网站 / 都没有）：Claude 5 / 0 / 4，ChatGPT 3 / 2 / 0，Gemini 2 / 1 / 0，Copilot 2 / 3 / 0。
- Claude 的 4 个"都没有"是 PMC 论文的旧网址。打开了其中两个，都跳转到新网址。按跳转后的网址推算，Claude 变成 7 / 2 / 0（另外两个没有打开，假定也会跳转）。

局限：

- 打不开，或不在搜索结果里，都不能证明是编造的。
- Gemini 网页版（不登录）的 URL 是按 prompt 要求写的，看不出来自搜索还是记忆，GUI 上要注明。
- 只查来源是否存在，不查网页是否支持该观点。
