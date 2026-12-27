-- Integer keys are local to a build. Cite the source, version and pointer,
-- or the ORACC project, archive hash, text and node.
CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE document(
    source TEXT PRIMARY KEY, version TEXT NOT NULL, original TEXT NOT NULL,
    default_hash TEXT NOT NULL, witness TEXT NOT NULL, catalogue TEXT, oracc TEXT);
CREATE TABLE alignment(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES document,
    line INTEGER, start INTEGER, end INTEGER, external INTEGER, first INTEGER, stop INTEGER,
    basis TEXT, match TEXT, marked INTEGER, local_text TEXT);
CREATE TABLE word(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES document,
    ref TEXT NOT NULL, line_ref TEXT, label TEXT, line_no INTEGER, position INTEGER,
    form TEXT, frag TEXT, alignment INTEGER REFERENCES alignment);
CREATE TABLE analysis(
    id INTEGER PRIMARY KEY, source TEXT REFERENCES document, word INTEGER REFERENCES word,
    kind TEXT NOT NULL, node TEXT, inst TEXT, sig TEXT, lang TEXT,
    cf TEXT, gw TEXT, pos TEXT, sense TEXT, epos TEXT, norm TEXT, base TEXT, morph TEXT, cont TEXT,
    entry_id TEXT REFERENCES lex_entry, sense_id TEXT REFERENCES lex_sense,
    form_id TEXT REFERENCES lex_form, aform TEXT, ftype TEXT, exoprj TEXT, exolng TEXT);
CREATE TABLE constituent(
    compound INTEGER REFERENCES analysis, position INTEGER, member INTEGER REFERENCES analysis,
    PRIMARY KEY(compound,position)) WITHOUT ROWID;
CREATE TABLE target(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES document,
    layer TEXT NOT NULL CHECK(layer IN ('both','default','canonical')),
    pointer TEXT NOT NULL, owner TEXT NOT NULL, kind TEXT NOT NULL, code TEXT,
    value TEXT, expression TEXT, technical TEXT, key TEXT, refs TEXT, location TEXT,
    resolution TEXT, marked INTEGER NOT NULL, search_form TEXT, state TEXT, value_code TEXT);
CREATE TABLE piece(
    target INTEGER REFERENCES target, position INTEGER, line INTEGER, token INTEGER,
    start INTEGER, end INTEGER, spelling TEXT, alignment INTEGER REFERENCES alignment,
    PRIMARY KEY(target,position)) WITHOUT ROWID;
-- A hit is an analysis of all or part of a field. In a passage the word
-- is merely in the object's evidence, never necessarily its designation.
CREATE TABLE hit(
    target INTEGER REFERENCES target, analysis INTEGER REFERENCES analysis,
    route TEXT NOT NULL, scope TEXT NOT NULL, first INTEGER, stop INTEGER,
    marked INTEGER NOT NULL, PRIMARY KEY(target,analysis,first,stop)) WITHOUT ROWID;
CREATE TABLE passage(
    target INTEGER REFERENCES target, alignment INTEGER REFERENCES alignment,
    PRIMARY KEY(target,alignment)) WITHOUT ROWID;
CREATE TABLE variant(
    analysis INTEGER PRIMARY KEY REFERENCES analysis, basis TEXT NOT NULL, signs TEXT NOT NULL,
    convention TEXT);
-- Source-native morphology is intentionally outside the ePSD2 dictionary.
CREATE TABLE mtaac(
    analysis INTEGER PRIMARY KEY REFERENCES analysis, path TEXT, header TEXT, row_text TEXT,
    written TEXT, segm TEXT, xpos TEXT, basis TEXT, match TEXT, line INTEGER,
    start INTEGER, end INTEGER, marked INTEGER);

-- Supplementary comparisons never replace the original conflicting group.
CREATE TABLE comparison(
    analysis INTEGER PRIMARY KEY REFERENCES analysis,
    rule TEXT NOT NULL CHECK(rule IN ('prefix','saga','group')), proof TEXT NOT NULL);
CREATE TABLE attestation(
    analysis INTEGER REFERENCES analysis, sense TEXT, local_form TEXT, external_form TEXT,
    PRIMARY KEY (analysis,sense,local_form,external_form),
    FOREIGN KEY (sense,local_form) REFERENCES lex_sense_form,
    FOREIGN KEY (sense,external_form) REFERENCES lex_sense_form) WITHOUT ROWID;
CREATE TABLE completion(
    target INTEGER PRIMARY KEY REFERENCES target, basis TEXT NOT NULL);
