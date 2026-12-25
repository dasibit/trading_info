-- EdgeGuard 스키마 초안 v0.1 (1단계 검토용)
-- 시각: UTC ISO-8601 고정 형식 'YYYY-MM-DDTHH:MM:SSZ' (문자열 비교 가능)
-- 금액/수량/가격: TEXT에 십진수 저장, 계산은 Python Decimal (부동소수 오차 방지)
-- 연결할 때마다 실행: PRAGMA foreign_keys = ON; PRAGMA recursive_triggers = ON;

-- ───────────── 공통 ─────────────
CREATE TABLE settings (
  key   TEXT PRIMARY KEY,          -- base_currency, rollover_time, briefing_times ...
  value TEXT NOT NULL              -- API 키는 저장하지 않음 (환경변수)
);

CREATE TABLE strategies (
  id                INTEGER PRIMARY KEY,
  name              TEXT NOT NULL UNIQUE,
  description       TEXT,
  baseline_win_rate REAL CHECK (baseline_win_rate BETWEEN 0 AND 1),
  baseline_payoff   REAL CHECK (baseline_payoff > 0),   -- 평균이익 / 평균손실
  baseline_n        INTEGER CHECK (baseline_n > 0),     -- 기준치의 표본 수
  is_active         INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0,1))
);

CREATE TABLE rules (
  id          INTEGER PRIMARY KEY,
  strategy_id INTEGER REFERENCES strategies(id),        -- NULL = 공통 원칙
  text        TEXT NOT NULL,
  retired_at  TEXT                                      -- 삭제 대신 폐기
);

-- 잠긴 기록의 해시 체인 (앱 밖에서 DB를 고친 흔적 탐지)
CREATE TABLE ledger (
  seq          INTEGER PRIMARY KEY,
  table_name   TEXT NOT NULL,
  record_id    INTEGER NOT NULL,
  payload_hash TEXT NOT NULL,
  prev_hash    TEXT NOT NULL,
  created_at   TEXT NOT NULL,
  UNIQUE (table_name, record_id)
);

-- 수정 가능한 데이터의 변경 이력 + 경고 무시, 시계 역행 같은 사건
CREATE TABLE audit_events (
  id          INTEGER PRIMARY KEY,
  kind        TEXT NOT NULL,       -- edit | override | clock_rollback | restore
  table_name  TEXT,
  record_id   INTEGER,
  detail_json TEXT NOT NULL,
  created_at  TEXT NOT NULL
);

-- ───────────── 모듈 1 ─────────────
CREATE TABLE limit_versions (
  id                     INTEGER PRIMARY KEY,
  daily_loss_amount      TEXT NOT NULL CHECK (CAST(daily_loss_amount AS REAL) > 0),
  daily_loss_pct         REAL NOT NULL CHECK (daily_loss_pct > 0 AND daily_loss_pct <= 100),
  max_consecutive_losses INTEGER NOT NULL CHECK (max_consecutive_losses >= 1),
  effective_from         TEXT NOT NULL,
  created_at             TEXT NOT NULL
);

CREATE TABLE preflight_checks (
  id           INTEGER PRIMARY KEY,
  sleep_hours  REAL NOT NULL CHECK (sleep_hours BETWEEN 0 AND 24),
  fatigue      INTEGER NOT NULL CHECK (fatigue BETWEEN 1 AND 5),
  emotion      TEXT NOT NULL CHECK (emotion IN ('calm','rushed','revenge','overconfident')),
  readiness    TEXT NOT NULL CHECK (readiness IN ('go','caution','no_go')),
  reasons_json TEXT NOT NULL,      -- 판정 근거 (어떤 규칙에 걸렸는지)
  created_at   TEXT NOT NULL
);

CREATE TABLE sessions (
  id           INTEGER PRIMARY KEY,
  preflight_id INTEGER NOT NULL REFERENCES preflight_checks(id),
  trading_date TEXT NOT NULL,
  start_equity TEXT NOT NULL,      -- 손실률(%) 한도의 분모
  started_at   TEXT NOT NULL,
  locked_until TEXT NOT NULL,      -- 한도 완화 금지 시각
  ended_at     TEXT,
  end_reason   TEXT CHECK (end_reason IN ('manual','loss_limit','streak_limit','rollover'))
);

CREATE TABLE cooldowns (
  id             INTEGER PRIMARY KEY,
  session_id     INTEGER REFERENCES sessions(id),
  trigger_kind   TEXT NOT NULL CHECK (trigger_kind IN ('sleep','fatigue','emotion','streak','loss_limit')),
  started_at     TEXT NOT NULL,
  ends_at        TEXT NOT NULL,    -- 서버 시각 기준, 새로고침으로 우회 불가
  checklist_json TEXT,
  completed_at   TEXT
);

-- ───────────── 모듈 4 (모듈 2가 참조) ─────────────
CREATE TABLE hypotheses (
  id             INTEGER PRIMARY KEY,
  strategy_id    INTEGER REFERENCES strategies(id),
  symbol         TEXT NOT NULL,
  thesis         TEXT NOT NULL CHECK (length(trim(thesis)) > 0),
  fail_reason_1  TEXT NOT NULL CHECK (length(trim(fail_reason_1)) > 0),
  fail_reason_2  TEXT NOT NULL CHECK (length(trim(fail_reason_2)) > 0),
  invalidation   TEXT NOT NULL CHECK (length(trim(invalidation)) > 0),
  created_at     TEXT NOT NULL,
  CHECK (trim(fail_reason_1) <> trim(fail_reason_2))
);

CREATE TABLE hypothesis_comments (
  id            INTEGER PRIMARY KEY,
  hypothesis_id INTEGER NOT NULL REFERENCES hypotheses(id),
  body          TEXT NOT NULL,
  created_at    TEXT NOT NULL
);

CREATE TABLE devil_reviews (
  id            INTEGER PRIMARY KEY,
  hypothesis_id INTEGER NOT NULL REFERENCES hypotheses(id),
  provider      TEXT NOT NULL,     -- mock | 외부/로컬 LLM 이름
  attacks_json  TEXT NOT NULL,     -- [{category, attack, question}]
  created_at    TEXT NOT NULL
);

-- ───────────── 모듈 2 ─────────────
CREATE TABLE import_profiles (
  id           INTEGER PRIMARY KEY,
  name         TEXT NOT NULL UNIQUE,
  mapping_json TEXT NOT NULL       -- 컬럼 매핑, 인코딩, 시간대
);

CREATE TABLE import_batches (
  id         INTEGER PRIMARY KEY,
  profile_id INTEGER REFERENCES import_profiles(id),
  file_hash  TEXT NOT NULL UNIQUE, -- 같은 파일 중복 업로드 차단
  created_at TEXT NOT NULL
);

CREATE TABLE trades (
  id             INTEGER PRIMARY KEY,
  session_id     INTEGER REFERENCES sessions(id),   -- NULL = 점검 없이 한 매매
  hypothesis_id  INTEGER REFERENCES hypotheses(id),
  strategy_id    INTEGER REFERENCES strategies(id),
  symbol         TEXT NOT NULL,
  side           TEXT NOT NULL CHECK (side IN ('long','short')),
  regime         TEXT CHECK (regime IN ('trend','range','high_vol')),
  planned_entry  TEXT,             -- 이론 진입가
  planned_exit   TEXT,             -- 이론 청산가
  currency       TEXT NOT NULL,
  fx_rate        TEXT NOT NULL DEFAULT '1',         -- 기준통화 환산율
  gross_pnl      TEXT,             -- fills에서 계산 후 저장
  fees           TEXT,
  slippage_cost  TEXT,
  net_pnl        TEXT,             -- gross - fees (슬리피지는 체결가에 이미 반영)
  opened_at      TEXT NOT NULL,
  closed_at      TEXT              -- NULL = 미청산
);

CREATE TABLE fills (
  id              INTEGER PRIMARY KEY,
  trade_id        INTEGER REFERENCES trades(id),    -- NULL = 아직 매매로 묶이지 않음
  import_batch_id INTEGER REFERENCES import_batches(id),
  external_id     TEXT,
  symbol          TEXT NOT NULL,
  action          TEXT NOT NULL CHECK (action IN ('buy','sell')),
  qty             TEXT NOT NULL,
  price           TEXT NOT NULL,
  fee             TEXT NOT NULL DEFAULT '0',
  executed_at     TEXT NOT NULL
);

-- 원칙 준수 체크: 손익을 보기 전에 작성하고 잠금
CREATE TABLE trade_rule_checks (
  id         INTEGER PRIMARY KEY,
  trade_id   INTEGER NOT NULL REFERENCES trades(id),
  rule_id    INTEGER REFERENCES rules(id),          -- NULL = 시스템 자동 판정
  auto_code  TEXT,                                  -- no_preflight | after_limit | during_cooldown
  passed     INTEGER NOT NULL CHECK (passed IN (0,1)),
  created_at TEXT NOT NULL,
  CHECK ((rule_id IS NULL) <> (auto_code IS NULL))
);
CREATE UNIQUE INDEX ux_check_rule ON trade_rule_checks(trade_id, rule_id)   WHERE rule_id   IS NOT NULL;
CREATE UNIQUE INDEX ux_check_auto ON trade_rule_checks(trade_id, auto_code) WHERE auto_code IS NOT NULL;

CREATE TABLE trade_comments (
  id         INTEGER PRIMARY KEY,
  trade_id   INTEGER NOT NULL REFERENCES trades(id),
  body       TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE passes (
  id             INTEGER PRIMARY KEY,
  strategy_id    INTEGER REFERENCES strategies(id),
  symbol         TEXT NOT NULL,
  side           TEXT NOT NULL DEFAULT 'long' CHECK (side IN ('long','short')),
  price          TEXT NOT NULL,
  notional       TEXT NOT NULL,    -- 샀다면 넣었을 금액 (기본값은 설정에서)
  reason         TEXT NOT NULL,
  evaluate_at    TEXT NOT NULL,    -- 평가 시점을 기록 순간에 고정
  created_at     TEXT NOT NULL
);

CREATE TABLE pass_outcomes (
  id               INTEGER PRIMARY KEY,
  pass_id          INTEGER NOT NULL UNIQUE REFERENCES passes(id),
  price_at_eval    TEXT NOT NULL,
  hypothetical_pnl TEXT NOT NULL,  -- 음수 = 지켜낸 손실, 양수 = 놓친 이익
  created_at       TEXT NOT NULL
);

-- 2x2 분류는 저장하지 않고 항상 계산. 체크가 없으면 'unreviewed'
CREATE VIEW v_trade_quadrant AS
SELECT t.id AS trade_id,
       CASE
         WHEN t.closed_at IS NULL OR t.net_pnl IS NULL THEN 'open'
         WHEN c.n IS NULL                              THEN 'unreviewed'
         WHEN c.ok = 1 AND CAST(t.net_pnl AS REAL) > 0 THEN 'normal_profit'
         WHEN c.ok = 1                                 THEN 'normal_cost'
         WHEN CAST(t.net_pnl AS REAL) > 0              THEN 'lucky_mistake'
         ELSE 'mistake'
       END AS quadrant
FROM trades t
LEFT JOIN (
  SELECT trade_id, COUNT(rule_id) AS n_rules, MIN(passed) AS ok, COUNT(*) AS n
  FROM trade_rule_checks GROUP BY trade_id
  HAVING COUNT(rule_id) > 0 OR MIN(passed) = 0      -- 자동 판정 통과만으로는 복기 완료가 아님
) c ON c.trade_id = t.id;

-- ───────────── 모듈 3 ─────────────
CREATE TABLE info_items (
  id          INTEGER PRIMARY KEY,
  source_url  TEXT,
  raw_text    TEXT NOT NULL,
  provider    TEXT,                -- mock | LLM 이름
  release_at  TEXT NOT NULL,       -- 이 시각 전에는 API가 본문을 내려주지 않음
  created_at  TEXT NOT NULL
);

CREATE TABLE info_facts (
  id          INTEGER PRIMARY KEY,
  item_id     INTEGER NOT NULL REFERENCES info_items(id),
  category    TEXT NOT NULL CHECK (category IN ('number','fact','schedule','speculation')),
  content     TEXT NOT NULL,
  evidence    TEXT,                -- 원문 근거 구절
  is_verified INTEGER NOT NULL CHECK (is_verified IN (0,1))  -- 근거가 원문에 실제로 있는지 코드로 대조
);

-- ───────────── 인덱스 ─────────────
CREATE INDEX ix_trades_closed   ON trades(closed_at);
CREATE INDEX ix_trades_strategy ON trades(strategy_id, closed_at);
CREATE INDEX ix_fills_trade     ON fills(trade_id);
CREATE INDEX ix_info_release    ON info_items(release_at);

-- ───────────── 잠금 트리거 ─────────────
CREATE TRIGGER lock_hypotheses_u BEFORE UPDATE ON hypotheses BEGIN SELECT RAISE(ABORT,'locked: hypotheses'); END;
CREATE TRIGGER lock_hypotheses_d BEFORE DELETE ON hypotheses BEGIN SELECT RAISE(ABORT,'locked: hypotheses'); END;
CREATE TRIGGER lock_hcomments_u BEFORE UPDATE ON hypothesis_comments BEGIN SELECT RAISE(ABORT,'locked: hypothesis_comments'); END;
CREATE TRIGGER lock_hcomments_d BEFORE DELETE ON hypothesis_comments BEGIN SELECT RAISE(ABORT,'locked: hypothesis_comments'); END;
CREATE TRIGGER lock_checks_u BEFORE UPDATE ON trade_rule_checks BEGIN SELECT RAISE(ABORT,'locked: trade_rule_checks'); END;
CREATE TRIGGER lock_checks_d BEFORE DELETE ON trade_rule_checks BEGIN SELECT RAISE(ABORT,'locked: trade_rule_checks'); END;
CREATE TRIGGER lock_tcomments_u BEFORE UPDATE ON trade_comments BEGIN SELECT RAISE(ABORT,'locked: trade_comments'); END;
CREATE TRIGGER lock_tcomments_d BEFORE DELETE ON trade_comments BEGIN SELECT RAISE(ABORT,'locked: trade_comments'); END;
CREATE TRIGGER lock_preflight_u BEFORE UPDATE ON preflight_checks BEGIN SELECT RAISE(ABORT,'locked: preflight_checks'); END;
CREATE TRIGGER lock_preflight_d BEFORE DELETE ON preflight_checks BEGIN SELECT RAISE(ABORT,'locked: preflight_checks'); END;
CREATE TRIGGER lock_limits_u BEFORE UPDATE ON limit_versions BEGIN SELECT RAISE(ABORT,'locked: limit_versions'); END;
CREATE TRIGGER lock_limits_d BEFORE DELETE ON limit_versions BEGIN SELECT RAISE(ABORT,'locked: limit_versions'); END;
CREATE TRIGGER lock_passes_u BEFORE UPDATE ON passes BEGIN SELECT RAISE(ABORT,'locked: passes'); END;
CREATE TRIGGER lock_passes_d BEFORE DELETE ON passes BEGIN SELECT RAISE(ABORT,'locked: passes'); END;
CREATE TRIGGER lock_outcomes_u BEFORE UPDATE ON pass_outcomes BEGIN SELECT RAISE(ABORT,'locked: pass_outcomes'); END;
CREATE TRIGGER lock_outcomes_d BEFORE DELETE ON pass_outcomes BEGIN SELECT RAISE(ABORT,'locked: pass_outcomes'); END;
CREATE TRIGGER lock_ledger_u BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT,'locked: ledger'); END;
CREATE TRIGGER lock_ledger_d BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT,'locked: ledger'); END;

-- 세션 시작 후 잠금 시각은 앞당길 수 없음
CREATE TRIGGER lock_session_until BEFORE UPDATE OF locked_until, started_at, start_equity ON sessions
WHEN NEW.locked_until < OLD.locked_until OR NEW.started_at <> OLD.started_at OR NEW.start_equity <> OLD.start_equity
BEGIN SELECT RAISE(ABORT,'locked: session'); END;
CREATE TRIGGER lock_session_d BEFORE DELETE ON sessions BEGIN SELECT RAISE(ABORT,'locked: session'); END;

-- 시간 잠금: 잠금 중에는 한 항목이라도 완화하는 한도를 잠금 해제 전에 발효시킬 수 없음 (강화는 즉시 허용)
CREATE TRIGGER time_lock_limits BEFORE INSERT ON limit_versions
WHEN EXISTS (SELECT 1 FROM sessions s WHERE s.locked_until > NEW.created_at AND NEW.effective_from < s.locked_until)
 AND EXISTS (
   SELECT 1 FROM (SELECT * FROM limit_versions WHERE effective_from <= NEW.created_at
                  ORDER BY effective_from DESC, id DESC LIMIT 1) cur
   WHERE CAST(NEW.daily_loss_amount AS REAL) > CAST(cur.daily_loss_amount AS REAL)
      OR NEW.daily_loss_pct > cur.daily_loss_pct
      OR NEW.max_consecutive_losses > cur.max_consecutive_losses)
BEGIN SELECT RAISE(ABORT,'time-lock: cannot loosen limits'); END;
