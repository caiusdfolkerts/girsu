PRAGMA foreign_keys = ON;

CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE document(
    source_id TEXT PRIMARY KEY, current INTEGER NOT NULL,
    version_hash TEXT NOT NULL, default_hash TEXT NOT NULL, original_hash TEXT NOT NULL,
    calendar_preference TEXT
) WITHOUT ROWID;

-- One row per default object. A held kind or component remains null in raw.
CREATE TABLE temporal(
    source_id TEXT REFERENCES document, date_id TEXT, pointer TEXT NOT NULL,
    kind TEXT, raw TEXT NOT NULL, issues TEXT NOT NULL,
    year_formula TEXT, month_name TEXT, year_number INTEGER, month_number INTEGER, day INTEGER,
    start_ref TEXT, end_ref TEXT, base_ref TEXT, relation TEXT, measurement_pointer TEXT,
    evidence_kind TEXT, evidence_formula TEXT, evidence_day INTEGER,
    PRIMARY KEY(source_id,date_id), UNIQUE(source_id,pointer)
) WITHOUT ROWID;
CREATE TABLE attachment(
    source_id TEXT REFERENCES document, link_id TEXT, entry_id TEXT NOT NULL,
    pointer TEXT NOT NULL, date_id TEXT, role TEXT, raw TEXT NOT NULL, issues TEXT NOT NULL,
    PRIMARY KEY(source_id,link_id),
    FOREIGN KEY(source_id,date_id) REFERENCES temporal
) WITHOUT ROWID;

-- Candidates share the temporal key. A month interpretation can depend on the year.
CREATE TABLE reading(
    source_id TEXT, date_id TEXT, candidate INTEGER,
    ruler TEXT, year INTEGER, position INTEGER, standard_formula TEXT,
    year_status TEXT, year_rule TEXT, year_source TEXT, year_basis TEXT,
    calendar TEXT, standard_month TEXT, month INTEGER, intercalary INTEGER,
    month_status TEXT, month_rule TEXT, month_source TEXT,
    precision TEXT NOT NULL, certainty TEXT NOT NULL,
    PRIMARY KEY(source_id,date_id,candidate),
    FOREIGN KEY(source_id,date_id) REFERENCES temporal
) WITHOUT ROWID;
CREATE TABLE ordering(
    source_id TEXT, earlier TEXT, later TEXT, comparison TEXT, unit TEXT, gap TEXT,
    rule TEXT, proof TEXT, qualified INTEGER NOT NULL,
    PRIMARY KEY(source_id,earlier,later,rule,proof),
    FOREIGN KEY(source_id,earlier) REFERENCES temporal,
    FOREIGN KEY(source_id,later) REFERENCES temporal
) WITHOUT ROWID;

-- Catalogues have no entry or date_id foreign key. Multiple IDs can cite one tablet.
CREATE TABLE catalogue(
    source_id TEXT REFERENCES document, authority TEXT, locator TEXT,
    original_id TEXT NOT NULL, match_by TEXT NOT NULL, link_ref TEXT,
    date TEXT, provenience TEXT, external_id TEXT, dates_referenced TEXT, date_remarks TEXT,
    alternative_years TEXT, accounting_period TEXT, date_updated TEXT,
    designation TEXT, is_provenience_uncertain INTEGER, is_period_uncertain INTEGER,
    is_artifact_fake INTEGER, provenience_comments TEXT, period_comments TEXT, is_school_text INTEGER,
    PRIMARY KEY(source_id,authority,locator)
) WITHOUT ROWID;
CREATE TABLE attribution(
    source_id TEXT, authority TEXT, locator TEXT, candidate INTEGER,
    scope TEXT NOT NULL, raw TEXT NOT NULL, ruler TEXT, year INTEGER, position INTEGER,
    month INTEGER, intercalary INTEGER, day INTEGER, flags TEXT NOT NULL,
    PRIMARY KEY(source_id,authority,locator,candidate),
    FOREIGN KEY(source_id,authority,locator) REFERENCES catalogue
) WITHOUT ROWID;

CREATE INDEX by_formula ON temporal(year_formula);
CREATE INDEX by_name ON temporal(month_name);
CREATE INDEX by_day ON temporal(day);
CREATE INDEX by_role ON attachment(role,source_id,date_id);
CREATE INDEX by_date ON attachment(source_id,date_id,role);
CREATE INDEX by_entry ON attachment(source_id,entry_id);
CREATE INDEX by_year ON reading(ruler,year);
CREATE INDEX by_position ON reading(position);
CREATE INDEX by_standard ON reading(standard_formula);
CREATE INDEX by_month ON reading(month,calendar);
CREATE INDEX by_month_name ON reading(standard_month);
CREATE INDEX by_external_year ON attribution(ruler,year,scope);
CREATE INDEX by_external_position ON attribution(position,scope);
