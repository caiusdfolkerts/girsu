CREATE INDEX evidence_tablet ON evidence(source_id);
CREATE INDEX evidence_dataset ON evidence(dataset,source_id);
CREATE INDEX identifier_lookup ON identifier(scheme,value);
CREATE INDEX alias_lookup ON alias(term);
CREATE INDEX alias_evidence ON alias(evidence_id);
CREATE INDEX resource_kind ON resource(kind);
CREATE INDEX relation_target ON relation(target);
CREATE INDEX resolved_target_tablet ON resolved_target(source_id);

-- A candidate, an older catalogue, or a component alone cannot resolve an
-- external target. A competing live assertion vetoes automatic resolution.
WITH keys AS (
    SELECT DISTINCT target, substr(target,1,instr(target,':')-1) AS scheme,
           substr(target,instr(target,':')+1) AS value
    FROM relation WHERE target GLOB 'bdtns:*' OR target GLOB 'ebl:*'
), matches AS (
    SELECT k.target, e.source_id, CASE WHEN i.status='confirmed'
        AND i.scope IN ('record','object') AND
        ((k.scheme='bdtns' AND e.source IN ('bdtns','bdtns_index')) OR
         (k.scheme='ebl' AND e.source IN ('ebl','ebl_search')))
        THEN e.id END AS authority
    FROM keys k JOIN identifier i ON i.scheme=k.scheme AND i.value=k.value
    JOIN evidence e ON e.id=i.evidence_id
    WHERE i.status IN ('confirmed','asserted') AND i.scope IN ('record','object','component')
)
INSERT INTO resolved_target
SELECT target,min(source_id),min(authority) FROM matches GROUP BY target
HAVING count(DISTINCT source_id)=1 AND min(authority) IS NOT NULL;

-- Q and S are typed CDLI authorities. Resolve only literal relationship
-- targets, never a similar label, or a Wikidata or FactGrid Q number.
WITH keyed AS (
    SELECT i.value, e.source_id,
        CASE WHEN e.source='cdli' AND e.status='confirmed' AND i.scope='record'
             THEN e.id END AS authority
    FROM identifier i JOIN evidence e ON e.id=i.evidence_id
    WHERE i.scheme IN ('cdli_seal','cdli_composite')
        AND i.status IN ('confirmed','asserted') AND i.scope IN ('record','object','component')
        AND i.value IN (SELECT target FROM relation)
)
INSERT INTO resolved_target
SELECT value,min(source_id),min(authority) FROM keyed GROUP BY value
HAVING count(DISTINCT source_id)=1 AND min(authority) IS NOT NULL;
CREATE INDEX issue_kind ON issue(kind);
CREATE INDEX issue_evidence ON issue(evidence_id);
CREATE INDEX citation_lookup ON citation(work_key, reference COLLATE NOCASE);
CREATE INDEX citation_pages ON citation(url) WHERE instr(url,'#page=') OR instr(url,'/page/');
CREATE INDEX citation_occurrences ON citation(evidence_id);
CREATE INDEX work_record_lookup ON work_record(key);
CREATE INDEX work_link_target ON work_link(target);
CREATE INDEX work_label_lookup ON work_label(term);
CREATE INDEX work_label_key ON work_label(key);
CREATE INDEX work_family_canonical ON work_family(canonical_key);
CREATE INDEX holding_lookup ON holding(collection_id);
