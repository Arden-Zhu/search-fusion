# Decisions

到 2026-11-25 为止的决定，只记在这里。原文要求、我们的理解、测试结果和打算做的 features 见 [requirements-digest.md](requirements-digest.md)。日期都是 2026 年。

## Database 和 search terms

| 决定 | 理由 | 日期 |
|---|---|---|
| 用 SQL Server 2025 | 本机已安装；教授说任何 database 都可以；原生支持 vector，适合做相似历史搜索 | 11-25 |
| Database 的名字是 `DE_WEB_SEARCH`，开始写代码时再建 | 我的要求。原文 step 1 写的是 `MY_CUSTOM_BOT` | 11-25 |
| Table 设计定下来：16 张 tables，见 [database-design.md](database-design.md) | 已和两份文件逐条对照，并用真实数据测试 | 11-25 |
| 记录用户的每次动作：新搜索，或查看旧结果。不记录用户，没有用户表 | 我的要求；本机一个人用 | 11-25 |
| Term 保存和显示时是用户输入的样子，只去掉多余空格，弯引号改成直引号。交给 engines 和 AI 时去掉引号和其他标点：词里的连字符和撇号、数字里的小数点和千分位、`& # % @` 保留，`U.S.` 变成 `US`。判断同一个 term、已搜过和相似搜索时都忽略标点 | 我的要求。带引号时 DuckDuckGo 一条结果都没有；显示时要保留原文的写法 | 11-25 |
| 不算词数的 fillers 是一张表，放在 `config.toml`，可以改 | 原文只说 fillers 和 discourse markers，没有列出 | 11-25 |
| Search term 至少 5 个词，GUI 里用户输入的也一样，不够就提示 | 原文要求 4-5 个词 | 11-24 |

## 搜索和提取

| 决定 | 理由 | 日期 |
|---|---|---|
| 用四个 engines：Google、Bing、Yahoo、DuckDuckGo | 原文要求 Google，并举例了另外三个 | 11-24 |
| Google：用 `webbrowser.open` 在自己的 Chrome 里打开，截图，再用 `Ctrl+A`、`Ctrl+C` 复制，解析剪贴板的 HTML | Playwright 第一次访问就出现 CAPTCHA；复制的 HTML 里有完整 URL | 11-25 |
| Yahoo：用和 Google 一样的方法 | Playwright 翻到第 2 页返回 HTTP 500 | 11-25 |
| Bing、DuckDuckGo：用 Playwright 打开，解析 DOM。以后如果被拦，可以改用 Google 的方法 | 不占用鼠标、键盘和剪贴板，可以在后台运行 | 11-25 |
| Google 翻页用网址的 `start` 参数，不点击 | 不用找按钮的位置 | 11-25 |
| 每家取 50 个 URL，翻页直到够数；不足 50 个时有多少取多少。按去掉广告和去重之前的原始结果算 | 这样比较简单 | 11-25 |
| 其他 engines 的 pipeline 基本和 Google 一样：搜索、提取、存原始数据、去广告、去重、存清洗后的数据 | 我的要求 | 11-24 |
| 提取 title、URL、snippet、rank、ad 标记 | "URL data" 指 URL 及其相关信息 | 11-24 |
| 每页都截图保存 | Step 7a 要求截图 | 11-24 |
| 完全不用 OCR | OCR 效果不好，理由由我向教授说明 | 11-25 |
| 某个 engine 失败时记录错误，其他继续跑 | 之后根据错误改进 script | 11-24 |

## 保存和清洗

| 决定 | 理由 | 日期 |
|---|---|---|
| 原始数据和清洗后的数据分两张 table，四个 engines 共用，记录结果来自哪个 engine | 原始数据不修改，清洗规则错了可以重新算，不用再搜索 | 11-24 |
| 广告只放原始 table，并加标记 | 清洗后的 table 不要广告 | 11-24 |
| 只在同一个 search term 内去重 | 同一个网页可能对多个 terms 都有用 | 11-24 |
| 同一个 URL 在清洗后只存一条，记下哪些 engines 找到它和各自的 rank | 方便合并结果，也用于综合排名 | 11-24 |
| 去重不为 PMC 文章的两种网址加规则 | 我的要求 | 11-25 |
| 只循环 engines，不循环保存的 terms | 原文只要求循环 engines | 11-24 |

## AI search

| 决定 | 理由 | 日期 |
|---|---|---|
| 优先用 API，不可用时人工提问再导入 | 我的要求 | 11-24 |
| 逐个试 API，顺序是 Claude、Gemini、ChatGPT、Copilot。Keys 放在 `.env`，不进 git | 我的要求 | 11-25 |
| Claude：用 Max plan 每月 $100 的 API credits | 已链接到 Console organization | 11-24 |
| Gemini：用 Playwright 操作网页版，不登录 | 我的决定；API 没有余额 | 11-25 |
| 四个 AI 用同一个 prompt：search term，加上 `Search the web and answer in at most 400 words. Cite your sources. Give the full URL of each source.` | 方便比较；加最后一句是因为 Gemini 网页版不给 URL | 11-25 |
| ChatGPT：用 API，model 是 `gpt-6.2-sol` | 已有 key，测试成功；单价和 Sonnet 5.5 一样 | 11-25 |
| Copilot：用 Azure OpenAI（Azure for Students）的 `gpt-5-mini` 代替，GUI 标注为 "Copilot (Azure OpenAI gpt-5-mini)" | 教授建议，因为 CCNY 的 Copilot 不含 API；测试成功，能联网搜索 | 11-25 |
| AI search 的 prompt 定下来，不再改。400 是参数 | 四个 AI 都遵守 | 11-25 |
| Summary 用 Claude API 生成 | 有 API credits | 11-24 |
| Claude API 用 Sonnet 5.5（`claude-sonnet-5-5`） | 我的要求 | 11-25 |
| 每个 AI 的回答各有一份 summary，四个回答再合起来有一份 | 原文 step 18 没有说是哪一种，两种都做 | 11-25 |
| Summary 的 prompt 按 table 设计重写，见 [ai_summary.py](../experiments/ai_summary.py)：一次调用返回每个回答的 summary、观点、合起来的 summary | 用真实回答测试通过 | 11-25 |
| 每个回答的 summary 最多 60 词，合起来的最多 250 词，观点 8-12 条，都是参数 | 测试中都够用，没有超过 | 11-25 |
| Prompt 里每个 AI 对每条观点都要表态；程序不存没提到的 | 不要求的话会漏掉 AI，有一次还漏了矛盾 | 11-25 |
| 每个回答对每条观点填两个原句：支持的和反对的。程序判定立场：回答里有支持的原句就是支持，否则有反对的原句才是反对 | 只让模型选一个立场时，ChatGPT 同时写了两种来源，被判成反对 | 11-25 |
| 观点写明年龄和时间范围，一条观点只说一件事。范围不同的说法不算矛盾；怀疑、保留、"没核实"也不算 | Search 9、8 里出现过这几种误判 | 11-25 |
| 保留 "Disagreement" 这个词，不改成 "Answers differ" | 两种说法不能同时成立，就是分歧；这是项目的亮点 | 11-25 |
| 有矛盾的观点，合起来的 summary 只中立地写一句有分歧 | 让它跳过这些观点，两次里有一次没遵守，等于站队 | 11-25 |
| 补了新回答，要重做 summary | 否则新回答不在 summary 里 | 11-25 |
| Summary 调用失败时记录错误，修改程序后再调用一次 | 我的要求 | 11-25 |

## GUI

| 决定 | 理由 | 日期 |
|---|---|---|
| 在普通浏览器里打开的本地网页 | 原文要求网页 GUI | 11-24 |
| 搜索结果显示成和 Google 相似：title、URL、snippet | 教授回复 | 11-25 |
| 至少显示 50 个 URL，按四个 engines 合并去重后计算 | 原文没有说明怎么算 | 11-24 |
| 必须能显示历史搜索结果，不重新搜索。Internet search 和 AI search 都包括 | 教授在课上说过（凭记忆），presentation 时没有时间等在线搜索 | 11-25 |
| 只有一个 Search 按钮，同时做 Internet search 和 AI search | 我的要求 | 11-25 |
| 名字叫 Search Fusion，logo 是四条线汇入放大镜 | 综合排名用的 RRF 全名是 Reciprocal Rank Fusion，也表示融合 engines 和 AI 的结果 | 11-25 |
| GUI 的页面和操作见 [gui-design.md](gui-design.md)，版面演示见 [gui-layout.html](gui-layout.html) | 已审阅 | 11-25 |
| Search 按钮旁边保留两个勾选框：Internet search、AI search，默认都选 | 原文要求 "two options" | 11-25 |
| Internet 和 AI 结果页最下面有 Back to top | 我的要求 | 11-26 |
| AI 结果页先显示每个 LLM 完整回答的链接，再显示 summary | 老师邮件：AI output 先显示每个 model 结果的 file handles，再接 summary | 12-04 |
| 结果页的 Search again 只重做当前 tab 的那一种 | 例如只重做 AI search，1-2 分钟 | 11-25 |
| Internet 结果先显示前 50 个（参数），多于 50 个时用 Show all 显示全部；不分页 | 我的要求；一眼看出至少 50 个 | 11-25 |
| 完整回答用单独的页面，按普通文字显示，不解析 Markdown | 链接就是 "file links"；更安全，也方便标出原句 | 11-25 |
| 顺序：Google、Yahoo 先用 Chrome 跑，同时 Claude、ChatGPT、Copilot 调用 API；之后 Bing、DuckDuckGo、Gemini 用 Playwright 跑 | Playwright 的窗口可能抢走 Chrome 的焦点，让复制拿错窗口 | 11-25 |
| History 加 Activity，显示 `search_history` | Presentation 可以展示 transaction table | 11-25 |
| 只在用户点开旧结果时记 `view_result`；刷新网页、新搜索完成后自动打开都不记 | 避免重复的记录 | 11-25 |
| 不做停止搜索的按钮 | 简单 | 11-25 |
| 在线搜索时，先不做"Bing 和 DuckDuckGo 的结果先显示" | Presentation 展示历史结果，不需要 | 11-25 |

## Software framework

| 决定 | 理由 | 日期 |
|---|---|---|
| 网页用 Vue，backend 用 Flask，搜索和 AI 用 Python | 语言少，代码少；检查 5 个词和相似历史搜索可以直接用 Python 代码 | 11-25 |
| Flask 直接启动 Python script，一次只跑一个 | 只要启动一个程序；Chrome 和剪贴板只有一份 | 11-25 |
| 网页和 script 只通过 database 交换数据，连接字符串和 keys 放在 `.env` | 以后要上 cloud 给多人用时，改动小 | 11-25 |
| 现在只在本机用，不用 IIS | IIS 没有桌面，不能操作 Chrome | 11-25 |
| Vue 3 加 Bootstrap 5 | Vue 负责交互，Bootstrap 负责外观 | 11-25 |
| 用 `pyodbc` 直接写 SQL | 容易解释，`VECTOR` 类型也能用 | 11-25 |
| GUI 用英文 | 教授和同学看的是英文 | 11-25 |
| GUI 用 Edge 打开 | Google 和 Yahoo 要占用 Chrome | 11-25 |

## 创意功能（基本要求完成后再做）

教授会对额外的创意加分。决定日期 11-25，做法见 [digest](requirements-digest.md)。

1. 相似历史搜索：历史搜索结果的增强。
   - 只提示，由用户选择，不自动替换。
   - Embedding 用本地 model（`fastembed` 加 `bge-small-en-v1.5`）。理由：免费，不用 key，离线也能用；测试见 digest。
   - 相似度 0.80 以上才提示，最多显示 5 个。这两个值是参数，不写死在代码里，以后可能要调。
   - 输入 2 个 meaningful words 就开始提示：不到 5 个词时门槛是 0.70（参数）。理由：我的要求；短的输入和完整的 term 相似度低，实测两个词时相关的 0.66-0.87，无关的 0.41-0.58。（11-26）
   - 用户停止输入约 0.5 秒后，在输入框下面显示。点一条看旧结果，点 Search 搜新的。不显示相似度。
   - 完全相同的 term（不分大小写和空格）再次搜索时，问一次看旧结果还是重新搜索。
   - 同一个 term 每次搜索的结果都保留，默认显示最新的，可以选更早的日期。
   - 标出两个 terms 不同的词，避免误导。
   - 只提示至少有一次成功结果的 terms，并标明有 Internet、AI 还是两种都有。
2. 综合排名：
   - 用 RRF：一个 URL 在每个 engine 里得 `1 / (60 + 名次)` 分，加起来排名。60 是参数。
   - 四家 engines 权重相同。
   - 名次是去广告、在该 engine 内去重后的名次。原始名次保留在原始 table 里。
   - 总分不存，显示时再算。改公式后不用重新搜索，旧结果也能用。
   - GUI 默认按综合排名，每个 URL 标出被哪些 engines 找到和各自的名次，并能只看某一个 engine。
3. AI 共识与分歧：
   - 分三类：有任何一个 AI 矛盾是"分歧"，四个都支持是"共识"，其余是"部分提到"。分歧排最前面。
   - 点支持或矛盾的标记，显示 AI 的原句，并能跳到完整回答里那个位置。
   - 在原回答里找不到的原句标黄，不算支持，也不算矛盾。
   - 某个 AI 失败时，至少有 2 个回答就照做，"共识"改成"所有拿到的回答都支持"，并写明缺了谁。只有 1 个时只显示回答，不做 summary。
   - 不做第二次检查，由用户点开原句自己判断。
   - 有分歧的地方，合起来的 summary 只中立地写一句有分歧，不站队。具体的分歧列在 summary 下面，带各 AI 支持或反对的标记。
   - 观点数量、summary 字数、model 都是参数。
   - 表格下注明：共识不等于正确；ChatGPT 和 Copilot 这里都是 OpenAI 的 model。
4. AI 引用核对：
   - 正文里的 URL 和 API 标注的 URL 都取，合并去重。
   - 普通 HTTP 访问，每个 URL 一次，只看能否打开，不抓正文。被拒绝就不再试。超时秒数是参数。
   - 用跳转后的网址和搜索结果比较，所以不用写 PMC 规则。
   - 四个标签：Also in search results；Exists, not in search results（同一网站有其他网页时注明 same site found）；Not found；Couldn't verify（403、406、超时，或跳到了网站首页，附上链接）。
   - AI search 的最后一步自动做，结果和检查日期存进 database，看历史时不再检查。
   - 没做过 Internet search 的 term，只显示能否打开，并提示先做一次 Internet search。
   - 小结表每个 AI 一行：AI、Sources 和四个标签的数量。
   - 明细表每个 URL 一行：Title（下面是 URL）、Cited by、Status、In search engines、Checked。Title 用 API 给的，没有就用搜索结果里的，都没有显示 (no title)。
   - API 没有标成引用、只写在回答文字里的 URL，在 Cited by 里标 (text only)，例如 `ChatGPT (text only)`。

## 实现

| 决定 | 理由 | 日期 |
|---|---|---|
| 代码在 `feature/search-fusion` 分支上写；`docs/requirements` 已合并到 `master` | 我的要求 | 11-25 |
| Python package 叫 `search_fusion`，代码在 `src/`；用 `python -m search_fusion` 启动 | 和 GUI 的名字一致 | 11-25 |
| 参数放在 `config.toml`（进 git）；keys 和 database 连接放在 `.env`（不进 git），`.env.example` 列出要填的项 | 参数不写死在代码里 | 11-25 |
| Vue 和 Bootstrap 不用 build 工具，文件存进 repo；下载前先问 | Presentation 现场没网也能用 | 11-25 |
| 截图和 HTML 存在 `data/search_<id>/`，不进 git，全部保留 | 每次 Internet search 约 20-25 MB | 11-25 |
| 搜索中遇到 CAPTCHA：那个 engine 立刻记成失败，其他照跑；程序不破解，用户可以自己在 Chrome 里验证后再搜 | 简单，也不绕过拦截 | 11-25 |
| Internet search 不提速：实测约 11 分钟，其中 Google 和 Yahoo 占用 Chrome 约 8 分钟 | 我的要求 | 11-25 |
| 引用核对的请求如实标明程序（User-Agent `SearchFusion/0.1 (citation check for a class project)`），不伪装成浏览器；超时 10 秒、同时查 8 个，都是参数 | 不绕过网站的限制；被拒绝的记为 Couldn't verify | 11-25 |
| 引用核对和这次搜索的 Internet 结果比较；这次没做，就和同一个 term 最近一次的比较；都没有就只显示能否打开（标签 Opens） | 标签在显示时算，以后做了 Internet search 也会用上 | 11-25 |
| 相似历史搜索的 model 文件放在 `data/models`（从测试时下载的复制过来），不进 git；服务启动时先在后台载入 | 不再下载；第一次输入时也能马上提示 | 11-25 |
| Engine 说没有结果时记成失败，写明 "The engine found no results for this term"；和网页读不出结果分开 | 方便判断是 term 的问题还是程序的问题 | 11-25 |
| 测试用 pytest：用保存的网页测解析、去重、字数和排名，自动测试不做真实搜索 | 不向 search engines 发请求 | 11-25 |
| Presentation 前用新程序把原文 5 个 terms 各跑一次，两种都做；实验阶段的结果不导入 | 结果来自正式的代码 | 11-25 |

## 其他

| 决定 | 理由 | 日期 |
|---|---|---|
| 不抓网页正文，只保存和显示 title、URL、snippet | 教授回复：搜索结果显示成和 Google 相似，怎么做由我们决定。Google 的结果里没有正文 | 11-25 |
| 用 conda 环境，文件为 `environment.yml` 和 `pyproject.toml` | 参照 `eisele_sers_ml` 项目 | 11-25 |
| 删除 `REQUIREMENTS.md`（原来已搁置） | 太长，已由 digest 和 decisions 代替 | 11-25 |
| Digest 不再放决定，只放原文要求、我们的理解、测试结果和打算做的 features | 避免两处重复 | 11-25 |
| Presentation 按老师邮件的 slide 清单：overall plan、flowchart、ER model、search GUI 和 Internet、AI search 的结果截图；保留 Enhanced extraction 和 Extra features；live demo 放到 backup | 老师评分只看 slides、report 和代码，看不到 GUI | 12-04 |
| Search GUI 只用一张 slide，不为 AI search 重复 | 两种搜索是同一个页面，两个选项都勾上时一次就同时搜索 | 12-06 |
| Agreement/disagreement 和 citation check 放进第二张 AI search output slide；Extra features、Enhanced extraction、Software architecture、Demo 依次放进 backup | 每个 feature 放在它所在的输出页，不重复；Enhanced extraction 同学们大概也做了；省时间 | 12-06 |

## 已改变的决定

| 原来的决定 | 现在 |
|---|---|
| DOM 为主，用 OCR 校正（11-06），后改为只在 DOM 不行时用 OCR（11-24） | 完全不用 OCR |
| Google 和其他 engines 都用 DOM | Google 和 Yahoo 用 Chrome 加复制 |
| Yahoo 用 Playwright | Chrome 加复制 |
| Gemini 用 API 的免费额度，后改为可以付费 | 用 Playwright 操作网页版 |
| ChatGPT 不付费就人工导入 | 用 API |
| Copilot 先试 GitHub Copilot SDK，不行就人工导入 | 用 Azure OpenAI 代替 |
| 存进 database 的 term 是去掉标点后的样子 | 保存用户输入的样子，只在搜索时去掉标点 |
| 所有 URL 在一个长列表里 | 先显示 50 个，Show all 显示全部 |
| 模型直接给每个回答选一个立场（支持、反对、没提到） | 模型给支持和反对的原句，程序判定立场 |
| 相似历史搜索的门槛都是 0.80 | 不到 5 个词时 0.70，输入 2 个词就开始提示 |
| Presentation 保留 Enhanced extraction 和 Extra features slides（12-04） | 移到 backup，两个 AI features 放进 AI search output 的第二页 |

## 待定

- **还没测到：** Google 和 DuckDuckGo 的广告识别。
