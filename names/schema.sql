-- Numeric IDs refer only to this build and its bound lexical index.
CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL);
-- The text number in the pinned ORACC archive can differ from the current P number.
CREATE TABLE source_text(source TEXT PRIMARY KEY, text_id TEXT NOT NULL UNIQUE) WITHOUT ROWID;
CREATE TABLE occurrence(
    id INTEGER PRIMARY KEY, source TEXT NOT NULL, layer TEXT NOT NULL,
    category TEXT NOT NULL, target INTEGER, line INTEGER, start INTEGER, end INTEGER,
    raw TEXT, spelling TEXT, normalized TEXT, name_key TEXT,
    method TEXT NOT NULL, status TEXT NOT NULL, marked INTEGER NOT NULL,
    reported TEXT, level TEXT CHECK(level IN ('name','lexical','sequence')),
    CHECK(reported IS NULL OR (status='candidate' AND marked AND target IS NOT NULL)),
    CHECK(status IN ('supported','candidate','conflict','unresolved')),
    CHECK((status='supported')=(normalized IS NOT NULL)),
    CHECK((normalized IS NOT NULL OR reported IS NOT NULL)=(name_key IS NOT NULL)),
    CHECK(layer IN ('both','canonical','default'))
);
-- An analysis can describe the complete expression or one constituent.
CREATE TABLE reading(
    occurrence INTEGER REFERENCES occurrence, part INTEGER, analysis INTEGER,
    PRIMARY KEY (occurrence,part,analysis)
) WITHOUT ROWID;
-- Direct component spellings remain searchable even for an unglossed X.
CREATE TABLE component_form(
    term TEXT, occurrence INTEGER REFERENCES occurrence, analysis INTEGER,
    PRIMARY KEY(term,occurrence,analysis)
) WITHOUT ROWID;
CREATE TABLE anchor(
    occurrence INTEGER REFERENCES occurrence, target INTEGER,
    scope TEXT NOT NULL CHECK(scope IN ('mention','equal','contains','inside','piece')),
    PRIMARY KEY (occurrence,target)
) WITHOUT ROWID;
CREATE TABLE accounting(
    source TEXT, layer TEXT, owner TEXT, entry TEXT, kind TEXT, role TEXT,
    pointer TEXT, reference TEXT,
    PRIMARY KEY (source,owner,layer,entry,kind,pointer,reference)
) WITHOUT ROWID;
-- Exact token span of a single citation for an entry's place role.
CREATE TABLE place_span(
    source TEXT, layer TEXT, owner TEXT, pointer TEXT, evidence TEXT,
    line INTEGER, start INTEGER, end INTEGER,
    PRIMARY KEY (source,owner,pointer,layer)
) WITHOUT ROWID;
CREATE TABLE gazetteer(entry_id TEXT PRIMARY KEY, links TEXT NOT NULL);
-- Unmarked one-to-one word alignments in the manual MTAAC subset.
CREATE TABLE tag_comparison(
    analysis INTEGER PRIMARY KEY, manual INTEGER NOT NULL UNIQUE,
    agrees INTEGER NOT NULL CHECK(agrees IN (0,1))
);
-- Editorial signs preserved by the GDL nodes but absent from the printed fragment.
CREATE TABLE sign_flag(
    analysis INTEGER, sign TEXT, flag TEXT,
    PRIMARY KEY (analysis,sign,flag)
) WITHOUT ROWID;
-- A spelling can refer to multiple headwords. Never collapse them.
CREATE TABLE alias(
    term TEXT, entry_id TEXT, via TEXT, PRIMARY KEY(term,entry_id,via)
) WITHOUT ROWID;

-- An independent uninflected writing of the same ORACC base.
CREATE TABLE base_witness(analysis INTEGER PRIMARY KEY, witness INTEGER NOT NULL);
-- The complete local spelling also occurs in the same sense and
-- inflection on a different document. Keep both word references.
CREATE TABLE form_witness(
    occurrence INTEGER PRIMARY KEY REFERENCES occurrence, analysis INTEGER NOT NULL,
    example INTEGER NOT NULL REFERENCES occurrence, witness INTEGER NOT NULL
);
-- Position within a complete external sequence. Local offsets in reading.part
-- can repeat or skip a number when the two editions divide words differently.
CREATE TABLE sequence_word(
    occurrence INTEGER REFERENCES occurrence, ordinal INTEGER, size INTEGER, entry_id TEXT NOT NULL,
    PRIMARY KEY (occurrence,ordinal)
) WITHOUT ROWID;

-- Match the Ur III and master dictionaries only on the complete headword
-- AND a shared writing. An actual instance at the same word is stronger.
CREATE TABLE master_link(entry_id TEXT PRIMARY KEY, peer TEXT NOT NULL, shared TEXT NOT NULL);
CREATE TABLE master_word(analysis INTEGER PRIMARY KEY, form_id TEXT NOT NULL);

-- A P number can have several BDTNS references, even in one catalogue.
CREATE TABLE bdtns(
    source TEXT, authority TEXT, number TEXT CHECK(length(number)=6), raw TEXT, locator INTEGER,
    assessment TEXT, note TEXT,
    PRIMARY KEY (source,authority,number,locator)
) WITHOUT ROWID;

-- Local qualifications concern a specific edition, owner and field. They
-- can limit use or identity even when a spelling has an exact counterpart.
CREATE TABLE caution(
    source TEXT, layer TEXT, owner TEXT, field TEXT, id TEXT, support TEXT, reasoning_ref TEXT,
    PRIMARY KEY (source,owner,layer,id,field)
) WITHOUT ROWID;
-- One relation can cite several entries or members with different qualifications.
CREATE TABLE path_caution(
    source TEXT, layer TEXT, pointer TEXT, reference TEXT, entry TEXT, kind TEXT,
    record_id TEXT, field TEXT, id TEXT, support TEXT, reasoning_ref TEXT,
    PRIMARY KEY (source,pointer,reference,entry,kind,layer,id,record_id,field)
) WITHOUT ROWID;

-- RlA and George are references for names, not geographical identifications.
-- Notizia references below require a particular passage.
CREATE TABLE bibliography(
    occurrence INTEGER REFERENCES occurrence, code TEXT, citation TEXT, url TEXT,
    reader_label TEXT, alignment TEXT CHECK(alignment IN ('same','different')),
    detail TEXT,
    PRIMARY KEY (occurrence,code)
) WITHOUT ROWID;
-- A rendering of the same word on another tablet. The publication
-- belongs to the example and never supplies a value for normalized.
CREATE TABLE parallel(
    occurrence INTEGER REFERENCES occurrence, example INTEGER, code TEXT,
    PRIMARY KEY (occurrence,example,code),
    FOREIGN KEY (example,code) REFERENCES bibliography(occurrence,code),
    CHECK (occurrence != example)
) WITHOUT ROWID;
-- Secondary editions, kept separate even on exact word alignments.
CREATE TABLE edition(
    occurrence INTEGER REFERENCES occurrence, project TEXT, text_id TEXT, ref TEXT,
    cf TEXT, gw TEXT, pos TEXT, epos TEXT, form TEXT, label TEXT, norm TEXT, base TEXT,
    morph TEXT, node TEXT, line INTEGER, start INTEGER, end INTEGER, entry_id TEXT, provenance TEXT,
    PRIMARY KEY (occurrence,project,ref)
) WITHOUT ROWID;
