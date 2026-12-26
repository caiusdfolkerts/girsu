-- Numeric IDs refer only to this build and its bound lexical index.
CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE occurrence(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL, layer TEXT NOT NULL,
    category TEXT NOT NULL, target INTEGER, line INTEGER, start INTEGER, end INTEGER,
    raw TEXT, spelling TEXT, normalized TEXT, name_key TEXT,
    method TEXT NOT NULL, status TEXT NOT NULL, marked INTEGER NOT NULL,
    CHECK(status IN ('supported','candidate','conflict','unresolved')),
    CHECK(status!='supported' OR normalized IS NOT NULL),
    CHECK(layer IN ('both','canonical','default'))
);
-- An analysis can describe the complete expression or one constituent.
CREATE TABLE reading(
    occurrence INTEGER REFERENCES occurrence, part INTEGER, analysis INTEGER,
    PRIMARY KEY (occurrence,part,analysis)
) WITHOUT ROWID;
CREATE TABLE anchor(
    occurrence INTEGER REFERENCES occurrence, target INTEGER,
    scope TEXT NOT NULL CHECK(scope IN ('mention','equal','contains','inside')),
    PRIMARY KEY (occurrence,target)
) WITHOUT ROWID;
CREATE TABLE accounting(
    source TEXT, layer TEXT, owner TEXT, entry TEXT, kind TEXT, role TEXT,
    pointer TEXT, reference TEXT,
    PRIMARY KEY (source,owner,layer,entry,kind,pointer,reference)
) WITHOUT ROWID;
CREATE TABLE gazetteer(entry_id TEXT PRIMARY KEY, links TEXT NOT NULL);
-- Unmarked one-to-one word alignments in the manual MTAAC subset.
CREATE TABLE comparison(
    analysis INTEGER PRIMARY KEY, manual INTEGER NOT NULL UNIQUE,
    agrees INTEGER NOT NULL CHECK(agrees IN (0,1))
);
-- A spelling can refer to multiple headwords. Never collapse them.
CREATE TABLE alias(
    term TEXT, entry_id TEXT, via TEXT, PRIMARY KEY(term,entry_id,via)
) WITHOUT ROWID;
