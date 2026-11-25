# Database Design

`DE_WEB_SEARCH`，SQL Server 2025。建表的 SQL 在 [schema.sql](../sql/schema.sql)。

![ER diagram](er-diagram.png)

## 16 张 tables

| Table | 一行是什么 |
|---|---|
| `search_term` | 一个 search term，带 embedding |
| `source` | 一个 engine 或一个 AI（固定 8 行） |
| `search` | 一个 term 的一次搜索，可以同时做 Internet 和 AI。可以搜很多次 |
| `search_history` | 用户的一次动作：新搜索，或查看旧结果。只增加，不修改 |
| `search_source` | 一次搜索里的一个 engine 或 AI：状态、进度、错误 |
| `page_capture` | 打开过的一页：截图和 HTML 文件的路径 |
| `raw_result` | 一条原始结果，包括广告，不修改 |
| `clean_url` | 清洗后的一个 URL（每次搜索内去重） |
| `clean_url_source` | 这个 URL 被哪个 engine 找到，排第几 |
| `ai_answer` | 一个 AI 的回答 |
| `cited_url` | AI 给的一个 URL，和打开的结果 |
| `answer_citation` | 哪个 AI 引用了哪个 URL |
| `summary` | 一次 AI search 的 summary |
| `answer_summary` | 一个回答自己的 summary |
| `claim` | Summary 里的一条观点 |
| `claim_position` | 一个 AI 支持或反对一条观点，和它的原句。没有这一行表示没提到 |

## 和两份文件对照

| 内容 | 来源 | Tables |
|---|---|---|
| Database（原文叫 `MY_CUSTOM_BOT`，我们用 `DE_WEB_SEARCH`） | step 1 | 开始写代码时建 |
| 保存 search terms | steps 2-5 | `search_term` |
| 至少 5 个词，不算 fillers 和 AND/OR/NOT | steps 3-4 | `search_term.meaningful_words` |
| Script 运行产生的数据 | step 2 | `search`、`search_source` |
| 每页截图 | step 7 | `page_capture` |
| 原始数据：title、URL、snippet、rank、ad 标记 | steps 7-8 | `raw_result` |
| 去广告、去重后的 URL | steps 9-11 | `clean_url` |
| 哪些 engines 找到，各自的 rank | steps 12-14 | `clean_url_source` |
| 某个 engine 失败时记录错误，其他继续 | 决定 | `search_source.error` |
| AI 的回答，API、网页或人工导入 | steps 16-17 | `ai_answer` |
| 同一个 prompt | 决定 | `search.prompt` |
| 四个回答合起来的 summary | steps 18-20 | `summary` |
| 每个回答各自的 summary | steps 18-20 | `answer_summary` |
| Summary 链接到各 AI 的完整回答 | GUI | `answer_summary` 到 `ai_answer` |
| Internet search 至少显示 50 个 URL | GUI | `clean_url` |
| 结果显示成和 Google 相似：title、URL、snippet | 教授回复 | `clean_url` |
| 显示进度 | GUI | `search_source.status`、`progress` |
| 一次只跑一个 | 决定 | `search` 的 unique index，由 database 保证 |
| 历史搜索结果，可选更早的日期 | 教授要求 | `search` |
| 记录每次新搜索和查看旧结果 | 决定 | `search_history` |
| 完全相同的 term | 决定 | `search_term.term_text`（unique，不区分大小写，保存前去掉多余的空格） |
| 相似历史搜索 | 创意 1 | `search_term.embedding` |
| 综合排名，只看某一个 engine | 创意 2 | `clean_url_source` |
| 共识与分歧、原句、找不到的标黄 | 创意 3 | `claim`、`claim_position` |
| 分歧列在 summary 下面 | 创意 3 | `claim`、`claim_position` |
| 引用核对的两张表 | 创意 4 | `cited_url`、`answer_citation` |

## 不存的内容

- **显示时再算：** 综合排名的总分，共识、分歧、部分提到的分类，引用核对的标签。改规则后不用重新搜索。
- **放在配置文件里：** 50 个 URL、0.80、5 个、60、250 词、超时秒数等参数。
- **放在硬盘上：** 截图和 HTML 文件，database 只存路径。
- **不需要：** 网页正文（教授已回复）。
- **以后多人用时：** 再加用户的 table，连到 `search`。

## 测试

用之前保存的真实结果，在 `tempdb` 里建了这 16 张 tables，跑了每个功能的查询，然后全部撤销（[db_design_test.py](../experiments/db_design_test.py)）。

- 装入 400 条原始结果、184 个清洗后的 URL、4 个 AI 回答、19 个引用的 URL、11 条观点。
- 历史、相似 terms、综合排名（92 个 URL）、错误记录、共识与分歧、引用核对的两张表都查得出来。
- 同时运行两个搜索被 database 拒绝。
