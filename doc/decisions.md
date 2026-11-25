# Decisions

到 2026-11-25 为止的决定，只记在这里。原文要求、我们的理解、测试结果和打算做的 features 见 [requirements-digest.md](requirements-digest.md)。日期都是 2026 年。

## Database 和 search terms

| 决定 | 理由 | 日期 |
|---|---|---|
| 用 SQL Server 2025 | 本机已安装；教授说任何 database 都可以；原生支持 vector，适合做相似历史搜索 | 11-25 |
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
| Summary 用 Claude API 生成 | 有 API credits | 11-24 |
| Claude API 用 Sonnet 5.5（`claude-sonnet-5-5`） | 我的要求 | 11-25 |

## GUI

| 决定 | 理由 | 日期 |
|---|---|---|
| 在普通浏览器里打开的本地网页 | 原文要求网页 GUI | 11-24 |
| 至少显示 50 个 URL，按四个 engines 合并去重后计算 | 原文没有说明怎么算 | 11-24 |
| 必须能显示历史搜索结果，不重新搜索。Internet search 和 AI search 都包括 | 教授在课上说过（凭记忆），presentation 时没有时间等在线搜索 | 11-25 |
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
| GUI 用 Edge 打开 | Google 和 Yahoo 要占用 Chrome | 11-25 |

## 创意功能（基本要求完成后再做）

教授会对额外的创意加分。决定日期 11-25，做法见 [digest](requirements-digest.md)。

1. 相似历史搜索：历史搜索结果的增强。只提示，由用户选择，不自动替换。Embedding 用本地 model（`fastembed` 加 `bge-small-en-v1.5`），相似度 0.80 以上才提示，最多显示 3 个。理由：免费，不用 key，离线也能用；测试见 digest。门槛以后可能要调。
2. 综合排名。
3. AI 共识与分歧。
4. AI 引用核对。

## 其他

| 决定 | 理由 | 日期 |
|---|---|---|
| 先不抓网页正文 | 等教授回复 | 11-25 |
| 用 conda 环境，文件为 `environment.yml` 和 `pyproject.toml` | 参照 `eisele_sers_ml` 项目 | 11-25 |
| `REQUIREMENTS.md` 搁置，不再修改 | 太长 | 11-24 |
| Digest 不再放决定，只放原文要求、我们的理解、测试结果和打算做的 features | 避免两处重复 | 11-25 |

## 已改变的决定

| 原来的决定 | 现在 |
|---|---|
| DOM 为主，用 OCR 校正（11-06），后改为只在 DOM 不行时用 OCR（11-24） | 完全不用 OCR |
| Google 和其他 engines 都用 DOM | Google 和 Yahoo 用 Chrome 加复制 |
| Yahoo 用 Playwright | Chrome 加复制 |
| Gemini 用 API 的免费额度，后改为可以付费 | 用 Playwright 操作网页版 |
| ChatGPT 不付费就人工导入 | 用 API |
| Copilot 先试 GitHub Copilot SDK，不行就人工导入 | 用 Azure OpenAI 代替 |

## 待定

- **等教授回复：** 要不要抓网页正文；讨论主题要不要写成书面回答。
- **还没测到：** Google 和 DuckDuckGo 的广告识别。
