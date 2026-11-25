-- Tables of DE_WEB_SEARCH (SQL Server 2025).
-- Not stored, worked out when shown: combined rank, agreement class, citation label.

-- ---------- Searches ----------

CREATE TABLE search_term (
    term_id          INT IDENTITY PRIMARY KEY,
    term_text        NVARCHAR(400) COLLATE Latin1_General_100_CI_AS NOT NULL UNIQUE,  -- extra spaces removed
    meaningful_words TINYINT       NOT NULL,            -- without fillers and AND/OR/NOT
    embedding        VECTOR(384)   NULL,                -- for similar past searches
    embedding_model  VARCHAR(100)  NULL,                -- only vectors of the same model are compared
    created_at       DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME()
);

CREATE TABLE source (
    source_id    TINYINT      PRIMARY KEY,
    name         VARCHAR(20)  NOT NULL UNIQUE,
    display_name NVARCHAR(60) NOT NULL,
    kind         VARCHAR(10)  NOT NULL CHECK (kind IN ('engine', 'ai'))
);

-- One search of one term in one mode. The same term can be searched many times.
CREATE TABLE search (
    search_id   INT IDENTITY PRIMARY KEY,
    term_id     INT           NOT NULL REFERENCES search_term,
    mode        VARCHAR(10)   NOT NULL CHECK (mode IN ('internet', 'ai')),
    status      VARCHAR(10)   NOT NULL DEFAULT 'running'
                CHECK (status IN ('running', 'done', 'failed')),
    prompt      NVARCHAR(MAX) NULL,                     -- AI only: the prompt all four AIs got
    process_id  INT           NULL,                     -- to notice a script that died
    error       NVARCHAR(MAX) NULL,
    started_at  DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME(),
    finished_at DATETIME2(0)  NULL
);
CREATE INDEX ix_search_term ON search (term_id, mode, started_at);
CREATE UNIQUE INDEX ux_one_running ON search (status) WHERE status = 'running';  -- one at a time

-- What the user did: a new search, or a look at an old result. Rows are only added.
CREATE TABLE search_history (
    history_id  INT IDENTITY PRIMARY KEY,
    action      VARCHAR(12)  NOT NULL CHECK (action IN ('new_search', 'view_result')),
    search_id   INT          NOT NULL REFERENCES search,
    occurred_at DATETIME2(0) NOT NULL DEFAULT SYSDATETIME()
);
CREATE INDEX ix_history_time ON search_history (occurred_at);

-- One engine or one AI inside a search: progress, and the error if it failed.
CREATE TABLE search_source (
    search_source_id INT IDENTITY PRIMARY KEY,
    search_id        INT           NOT NULL REFERENCES search,
    source_id     TINYINT       NOT NULL REFERENCES source,
    status        VARCHAR(10)   NOT NULL DEFAULT 'waiting'
                  CHECK (status IN ('waiting', 'running', 'done', 'failed')),
    progress      NVARCHAR(200) NULL,
    error         NVARCHAR(MAX) NULL,
    started_at    DATETIME2(0)  NULL,
    finished_at   DATETIME2(0)  NULL,
    UNIQUE (search_id, source_id)
);

-- Every page that was opened. The files are on disk.
CREATE TABLE page_capture (
    page_id         INT IDENTITY PRIMARY KEY,
    search_source_id   INT            NOT NULL REFERENCES search_source,
    page_no         SMALLINT       NOT NULL,
    page_url        NVARCHAR(2048) NOT NULL,
    screenshot_path NVARCHAR(260)  NOT NULL,
    html_path       NVARCHAR(260)  NULL,
    captured_at     DATETIME2(0)   NOT NULL DEFAULT SYSDATETIME(),
    UNIQUE (search_source_id, page_no)
);

-- ---------- Internet search ----------

-- Raw results, never changed. Ads are kept and flagged.
CREATE TABLE raw_result (
    raw_id       INT IDENTITY PRIMARY KEY,
    page_id      INT            NOT NULL REFERENCES page_capture,
    raw_position SMALLINT       NOT NULL,               -- place in this engine's list, ads included
    title        NVARCHAR(500)  NULL,
    url          NVARCHAR(2048) NOT NULL,
    snippet      NVARCHAR(2000) NULL,
    is_ad        BIT            NOT NULL,
    UNIQUE (page_id, raw_position)
);

-- Clean results: no ads, one row per URL per search.
CREATE TABLE clean_url (
    clean_id INT IDENTITY PRIMARY KEY,
    search_id   INT            NOT NULL REFERENCES search,
    url      NVARCHAR(2048) NOT NULL,
    url_key  NVARCHAR(2048) NOT NULL,                   -- without www, last slash, utm_...: finds duplicates
    url_hash AS CAST(HASHBYTES('SHA2_256', url_key) AS BINARY(32)) PERSISTED,
    title    NVARCHAR(500)  NULL,
    snippet  NVARCHAR(2000) NULL,
    UNIQUE (search_id, url_hash)
);

-- Which engines found a clean URL, and at which rank.
CREATE TABLE clean_url_source (
    clean_id    INT      NOT NULL REFERENCES clean_url,
    source_id   TINYINT  NOT NULL REFERENCES source,
    engine_rank SMALLINT NOT NULL,                      -- after ads and repeats are removed
    raw_id      INT      NOT NULL REFERENCES raw_result,
    PRIMARY KEY (clean_id, source_id)
);

-- ---------- AI search ----------

CREATE TABLE ai_answer (
    answer_id     INT IDENTITY PRIMARY KEY,
    search_source_id INT           NOT NULL UNIQUE REFERENCES search_source,
    method        VARCHAR(10)   NOT NULL CHECK (method IN ('api', 'web', 'manual')),
    model         NVARCHAR(100) NULL,                   -- unknown for the Gemini web page
    answer_text   NVARCHAR(MAX) NOT NULL,
    raw_json      NVARCHAR(MAX) NULL,
    cost_usd      DECIMAL(9, 4) NULL,
    created_at    DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME()
);

-- Every URL the AIs gave in a search, opened once.
CREATE TABLE cited_url (
    cited_id     INT IDENTITY PRIMARY KEY,
    search_id       INT            NOT NULL REFERENCES search,
    url          NVARCHAR(2048) NOT NULL,
    url_key      NVARCHAR(2048) NOT NULL,
    url_hash     AS CAST(HASHBYTES('SHA2_256', url_key) AS BINARY(32)) PERSISTED,
    title        NVARCHAR(500)  NULL,
    final_url    NVARCHAR(2048) NULL,                   -- after redirects
    final_key    NVARCHAR(2048) NULL,                   -- compared with clean_url.url_key
    final_hash   AS CAST(HASHBYTES('SHA2_256', final_key) AS BINARY(32)) PERSISTED,
    http_status  SMALLINT       NULL,                   -- NULL: no answer
    check_result VARCHAR(12)    NULL CHECK (check_result IN ('opens', 'not_found', 'unverified')),
    check_error  NVARCHAR(200)  NULL,
    checked_at   DATETIME2(0)   NULL,
    UNIQUE (search_id, url_hash)
);

-- Which AI cited which URL.
CREATE TABLE answer_citation (
    answer_id       INT NOT NULL REFERENCES ai_answer,
    cited_id        INT NOT NULL REFERENCES cited_url,
    is_api_citation BIT NOT NULL,                       -- 1: marked by the API, 0: only in the text of the answer
    PRIMARY KEY (answer_id, cited_id)
);

-- ---------- Summary ----------

-- One summary of all the answers of a search.
CREATE TABLE summary (
    summary_id      INT IDENTITY  PRIMARY KEY,
    search_id       INT           NOT NULL UNIQUE REFERENCES search,
    model           NVARCHAR(100) NOT NULL,
    overall_summary NVARCHAR(MAX) NOT NULL,
    raw_json        NVARCHAR(MAX) NULL,
    cost_usd        DECIMAL(9, 4) NULL,
    created_at      DATETIME2(0)  NOT NULL DEFAULT SYSDATETIME()
);

-- A readable summary of each single answer. Also tells which answers the summary used.
CREATE TABLE answer_summary (
    summary_id     INT           NOT NULL REFERENCES summary,
    answer_id      INT           NOT NULL REFERENCES ai_answer,
    single_summary NVARCHAR(MAX) NOT NULL,
    PRIMARY KEY (summary_id, answer_id)
);

CREATE TABLE claim (
    claim_id   INT IDENTITY PRIMARY KEY,
    summary_id INT            NOT NULL REFERENCES summary,
    claim_no   TINYINT        NOT NULL,                 -- order in the list
    claim_text NVARCHAR(1000) NOT NULL,
    UNIQUE (summary_id, claim_no)
);

-- What an AI says about a claim. No row: the answer does not mention it.
CREATE TABLE claim_position (
    claim_id    INT           NOT NULL REFERENCES claim,
    answer_id   INT           NOT NULL REFERENCES ai_answer,
    stance      VARCHAR(15)   NOT NULL CHECK (stance IN ('support', 'contradict')),
    quote       NVARCHAR(MAX) NOT NULL,
    quote_found BIT           NOT NULL,                 -- 0: not in the answer, so not counted
    PRIMARY KEY (claim_id, answer_id)
);

-- ---------- Fixed rows ----------

INSERT INTO source (source_id, name, display_name, kind) VALUES
    (1, 'google', N'Google', 'engine'),
    (2, 'bing', N'Bing', 'engine'),
    (3, 'yahoo', N'Yahoo', 'engine'),
    (4, 'duckduckgo', N'DuckDuckGo', 'engine'),
    (11, 'claude', N'Claude', 'ai'),
    (12, 'chatgpt', N'ChatGPT', 'ai'),
    (13, 'gemini', N'Gemini', 'ai'),
    (14, 'copilot', N'Copilot (Azure OpenAI gpt-5-mini)', 'ai');
