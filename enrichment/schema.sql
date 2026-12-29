-- One row per registered Girsu P number. There may be several museum
-- components or many impressions. Never treat count(evidence) as count(tablet).
PRAGMA user_version = 2;

CREATE TABLE tablet (
    source_id TEXT PRIMARY KEY,
    partition TEXT NOT NULL,
    atf_state TEXT NOT NULL CHECK(atf_state IN ('numbered','no_numbered_lines','no_atf')),
    numbered_lines INTEGER,
    designation TEXT,
    museum_no TEXT,
    snapshot TEXT
) WITHOUT ROWID;

CREATE TABLE input_file (
    filename TEXT PRIMARY KEY,
    sha256 TEXT NOT NULL,
    records INTEGER,
    metadata TEXT
) WITHOUT ROWID;

CREATE TABLE collection (
    snapshot TEXT NOT NULL,
    collection_id INTEGER NOT NULL,
    name TEXT,
    data TEXT NOT NULL,
    PRIMARY KEY (snapshot,collection_id)
) WITHOUT ROWID;

CREATE TABLE holding (
    source_id TEXT REFERENCES tablet NOT NULL,
    snapshot TEXT NOT NULL,
    collection_id INTEGER NOT NULL,
    PRIMARY KEY (source_id,snapshot,collection_id),
    FOREIGN KEY (snapshot,collection_id) REFERENCES collection
) WITHOUT ROWID;

-- The unchanged source assertion lives in data. Effective statuses below
-- may be weaker because of another source. Positions start at zero.
CREATE TABLE evidence (
    id INTEGER PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES tablet,
    dataset TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    scope TEXT NOT NULL,
    data TEXT NOT NULL
);

CREATE TABLE identifier (
    evidence_id INTEGER NOT NULL REFERENCES evidence,
    position INTEGER NOT NULL,
    scheme TEXT NOT NULL,
    value TEXT NOT NULL,
    status TEXT NOT NULL,
    scope TEXT NOT NULL,
    url TEXT,
    PRIMARY KEY (evidence_id,position)
) WITHOUT ROWID;

CREATE TABLE alias (
    evidence_id INTEGER NOT NULL REFERENCES evidence,
    field TEXT NOT NULL,
    value TEXT NOT NULL,
    term TEXT NOT NULL,
    status TEXT NOT NULL,
    scope TEXT NOT NULL
);

CREATE TABLE resource (
    evidence_id INTEGER NOT NULL REFERENCES evidence,
    position INTEGER NOT NULL,
    kind TEXT NOT NULL,
    status TEXT NOT NULL,
    url TEXT,
    face TEXT,
    credit TEXT,
    rights TEXT,
    access TEXT NOT NULL,
    scope TEXT NOT NULL,
    CHECK ((url IS NULL) = (access='invalid')),
    PRIMARY KEY (evidence_id,position)
) WITHOUT ROWID;

-- A viewer, a rendering and a detail can all point to the same observation.
-- Status and scope always come from the parent, including later downgrades.
CREATE TABLE resource_route (
    url TEXT NOT NULL,
    evidence_id INTEGER NOT NULL,
    position INTEGER NOT NULL,
    role TEXT NOT NULL,
    PRIMARY KEY (url,evidence_id,position,role),
    FOREIGN KEY (evidence_id,position) REFERENCES resource
) WITHOUT ROWID;

CREATE TABLE relation (
    evidence_id INTEGER NOT NULL REFERENCES evidence,
    position INTEGER NOT NULL,
    kind TEXT NOT NULL,
    target TEXT NOT NULL,
    status TEXT NOT NULL,
    PRIMARY KEY (evidence_id,position)
) WITHOUT ROWID;

-- Neighbours have no Girsu admission or original-text fields.
CREATE TABLE outside (
    target TEXT PRIMARY KEY,
    data TEXT NOT NULL
) WITHOUT ROWID;

-- Only unique, authority-confirmed targets. The original literal is immutable.
CREATE TABLE resolved_target (
    target TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES tablet,
    evidence_id INTEGER NOT NULL REFERENCES evidence
) WITHOUT ROWID;

CREATE TABLE issue (
    evidence_id INTEGER NOT NULL REFERENCES evidence,
    kind TEXT NOT NULL,
    data TEXT NOT NULL
);

CREATE TABLE work (key TEXT PRIMARY KEY) WITHOUT ROWID;

-- A representative groups authorities only through accepted same-work links.
-- Volumes, chapters, reviews and host journals retain separate identities.
CREATE TABLE work_family (
    key TEXT PRIMARY KEY REFERENCES work,
    canonical_key TEXT NOT NULL REFERENCES work
) WITHOUT ROWID;

CREATE TABLE work_record (
    key TEXT NOT NULL REFERENCES work,
    dataset TEXT NOT NULL,
    source TEXT NOT NULL,
    scope TEXT NOT NULL,
    status TEXT NOT NULL,
    data TEXT NOT NULL
);

CREATE TABLE work_link (
    key TEXT NOT NULL REFERENCES work,
    target TEXT NOT NULL REFERENCES work,
    relation TEXT NOT NULL,
    status TEXT NOT NULL,
    method TEXT NOT NULL,
    basis TEXT NOT NULL,
    PRIMARY KEY (key,target,relation)
) WITHOUT ROWID;

CREATE TABLE work_label (
    key TEXT NOT NULL REFERENCES work,
    field TEXT NOT NULL,
    value TEXT NOT NULL,
    term TEXT NOT NULL,
    status TEXT NOT NULL,
    scope TEXT NOT NULL
);

-- A citation without a safe work assignment still retains its local locator.
-- Synthetic positions are unnecessary. Derived citations have a null position.
CREATE TABLE citation (
    id INTEGER PRIMARY KEY,
    evidence_id INTEGER NOT NULL REFERENCES evidence,
    position INTEGER,
    work_key TEXT REFERENCES work,
    status TEXT NOT NULL,
    key_status TEXT,
    type TEXT,
    designation TEXT,
    reference TEXT,
    url TEXT,
    derived TEXT,
    citation_class TEXT NOT NULL,
    scope TEXT NOT NULL,
    context_only INTEGER NOT NULL CHECK(context_only IN (0,1))
);

CREATE VIEW object AS
    SELECT id AS evidence_id, source_id, source, status, scope,
        json_extract(data,'$.object.museum_no') AS museum_no,
        json_extract(data,'$.object.accession_no') AS accession_no,
        json_extract(data,'$.object.excavation_no') AS excavation_no,
        json_extract(data,'$.object.collection') AS collection,
        json_extract(data,'$.object.department') AS department,
        json_extract(data,'$.object.dimensions') AS dimensions,
        json_extract(data,'$.object.material') AS material,
        json_extract(data,'$.object.preservation') AS preservation,
        json_extract(data,'$.object.provenience') AS provenience,
        json_extract(data,'$.object.acquisition') AS acquisition,
        json_extract(data,'$.object') AS data
    FROM evidence WHERE json_type(data,'$.object') = 'object';

CREATE VIEW publication AS
    SELECT e.source_id, e.source, c.*, f.canonical_key,
        coalesce(c.derived, json_extract(e.data,'$.publications[' || c.position || ']')) AS data
    FROM citation c JOIN evidence e ON c.evidence_id=e.id
        LEFT JOIN work_family f ON c.work_key=f.key;

CREATE VIEW relationship AS
    SELECT e.source_id, e.source,
        CASE WHEN json_extract(e.data,'$.relations[' || r.position || '].scope')
                    IN ('historical', 'historical catalogue entries')
               OR json_extract(e.data,'$.relations[' || r.position || '].target_snapshot') = 'base'
             THEN 'historical' ELSE e.scope END AS scope,
        e.scope AS source_scope, r.*,
        coalesce(t.source_id, k.source_id) AS target_p,
        k.evidence_id AS resolution_evidence_id,
        (t.source_id IS NOT NULL OR k.source_id IS NOT NULL) AS in_corpus,
        json_extract(e.data,'$.relations[' || r.position || ']') AS data
    FROM relation r JOIN evidence e ON r.evidence_id=e.id
        LEFT JOIN tablet t ON r.target=t.source_id
        LEFT JOIN resolved_target k ON r.target=k.target;

-- One row per accepted work and tablet. Use publication for the exact
-- positions, roles, historical scopes and readings behind the count.
CREATE VIEW work_tablet AS
    SELECT f.canonical_key, e.source_id, count(*) AS citations
    FROM work_family f JOIN citation c ON c.work_key=f.key
    JOIN evidence e ON e.id=c.evidence_id
    WHERE c.context_only=0 AND c.status IN ('confirmed','asserted')
        AND c.key_status IN ('confirmed','asserted')
    GROUP BY f.canonical_key, e.source_id;

CREATE VIEW review AS
    SELECT e.source_id, e.source, e.scope, e.dataset, i.*
    FROM issue i JOIN evidence e ON i.evidence_id=e.id;
