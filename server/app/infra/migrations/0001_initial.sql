-- Initial schema from docs/05-API-AND-DATA-CONTRACTS.md section 4.
-- Trust is REAL: repeated codes count half, so trust can be fractional.
CREATE TABLE callers   (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, last_seen TEXT);
CREATE TABLE calls     (id TEXT PRIMARY KEY, call_sid TEXT, caller_id TEXT NOT NULL REFERENCES callers(id),
                        scenario_id TEXT NOT NULL, lang TEXT NOT NULL, channel TEXT NOT NULL, -- pstn|browser|text
                        call_number INTEGER NOT NULL, started_at TEXT NOT NULL, ended_at TEXT,
                        outcome TEXT, trust_start REAL, trust_end REAL, duration_s INTEGER);
CREATE TABLE turns     (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL REFERENCES calls(id), idx INTEGER NOT NULL,
                        role TEXT NOT NULL, text TEXT NOT NULL, lang TEXT, latency_ms INTEGER,
                        interrupted INTEGER DEFAULT 0, filler_used INTEGER DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE events    (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL, turn_idx INTEGER NOT NULL,
                        code TEXT NOT NULL, evidence TEXT, delta REAL, confidence REAL);
CREATE TABLE facts_checked (id INTEGER PRIMARY KEY, call_id TEXT NOT NULL, turn_idx INTEGER NOT NULL,
                        fact_id TEXT NOT NULL, stance TEXT NOT NULL, evidence TEXT);
CREATE TABLE promises  (id INTEGER PRIMARY KEY, caller_id TEXT NOT NULL, call_id TEXT NOT NULL,
                        text TEXT NOT NULL, due_hint TEXT, status TEXT NOT NULL DEFAULT 'open', made_at TEXT NOT NULL);
CREATE TABLE traits    (caller_id TEXT NOT NULL, trait TEXT NOT NULL, set_at TEXT NOT NULL, PRIMARY KEY(caller_id, trait));
CREATE TABLE feedback  (call_id TEXT PRIMARY KEY, json TEXT NOT NULL, sms_text TEXT, sms_status TEXT, created_at TEXT NOT NULL);
CREATE TABLE flags     (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL);   -- kill_switch
CREATE TABLE usage     (day TEXT NOT NULL, calls INTEGER DEFAULT 0, seconds INTEGER DEFAULT 0, est_usd REAL DEFAULT 0, PRIMARY KEY(day));
CREATE INDEX idx_turns_call ON turns(call_id, idx);
CREATE INDEX idx_events_call ON events(call_id, turn_idx);
