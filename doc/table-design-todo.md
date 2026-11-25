# Table Design Todo

讨论 table 设计时的改动先记在这里，不直接改文件。等说"应用"时，一次改 `sql/schema.sql`、`doc/database-design.md`、ER diagram 和 `experiments/db_design_test.py`，再重新测试。

## 要改

（无）

## 先不讨论

- View 需要时再建，不一定展示。

## 不改

- `search.process_id` 保留，用来发现 script 中途死了。
- `search` 不并入 `search_source`，因为 `clean_url`、`cited_url`、`summary` 属于整次搜索。
- `page_capture` 给 Internet search 和 AI search 共用。
- `clean_url` 的 `url_key`、`url_hash`，`cited_url` 的 `url_hash`、`final_hash` 都保留。
- `raw_json` 和 `cost_usd` 在 `ai_answer` 和 `summary` 里都保留。
- `claim_position.quote_found` 和 `claim.claim_no` 保留。

## 已应用（11-25）

- [x] 删掉 `search_term.term_key`，`term_text` 设为 UNIQUE，不区分大小写，保存前去掉多余的空格。
- [x] 再次搜索同一个 term 时，用 `search_term` 原来那一行，每次搜索在 `search` 里加一行。
- [x] 改名：`search_run` 改成 `search`，`source_run` 改成 `search_source`，`run_id` 改成 `search_id`，`source_run_id` 改成 `search_source_id`。
- [x] `search` 删掉 `created_at`，`status` 删掉 `queued`，默认 `running`。
- [x] `ai_answer` 删掉 `search_count`、`input_tokens`、`output_tokens`。
- [x] `summary` 删掉 `input_tokens`、`output_tokens`。
- [x] `answer_citation` 删掉 `in_text`，只留 `in_api`。
- [x] 加 `answer_summary`，存每个回答各自的 summary。
- [x] `answer_citation.in_api` 改名为 `is_api_citation`（1：API 把这个 URL 标成引用；0：只写在回答文字里）。
- [x] `summary.summary_text` 改名为 `overall_summary`，`answer_summary.summary_text` 改名为 `single_summary`。
- [x] `claim_position` 不存 `not_mentioned`：`stance` 只有 `support`、`contradict`，`quote` 不能为空。
- [x] `summary` 删掉 `sentences`。
- [x] 加 `search_history`：每次新搜索或查看旧结果记一行，只增加，不修改。列：`history_id`、`action`、`search_id`、`occurred_at`。不加 `user_id` 和 `typed_text`。
- [x] 标题改成 `DE_WEB_SEARCH: ER diagram`，去掉 "draft for review"。
- [x] `search_history` 移到第 1 列，放在 `search` 下面。
- [x] 从上往下读：`raw_result`、`clean_url`、`clean_url_source`；`ai_answer`、`cited_url`、`answer_citation`。
- [x] 最后一列从上往下：`summary`、`answer_summary`、`claim`、`claim_position`。
- [x] Database 的名字改成 `DE_WEB_SEARCH`（`schema.sql` 和 `database-design.md`），去掉"待审阅的草稿"。
- [x] `search` 删掉 `mode`：一个 Search 按钮可以同时做 Internet search 和 AI search，一次搜索做了哪些，从 `search_source` 看出。`ix_search_term` 改成 `(term_id, started_at)`。（11-25）
