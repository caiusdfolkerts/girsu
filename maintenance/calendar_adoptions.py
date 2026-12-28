"""Reviewed native date readings, independent of any modern chronology.

The version dispatcher selects the exact record. This step only changes the
assessment of fields already adopted there. A comparison is an independent
witness to wording, never a source of numeric values or endpoint links.
"""
from functools import cache
from pathlib import Path

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, extract_evidence, local_index, resolve_target, source_lines


def decisions():
    return decisions_for("calendar_adoptions", key="claim")


@cache
def _sources():
    from . import registry
    return registry.originals(Path(registry.__file__).resolve().parents[1])[0]


def _binding(index, step):
    q = index[step['claim']]
    records = [index[k] for k, _, _ in step['targets']]
    anchors = [index[k] for k, _ in step['refs']]
    extras = [index[k] for k, _, _ in step.get('notes', ())]
    return digest(encode([q, index[q['reasoning_ref']], records, anchors, extras]))


def _check(record, index, literal, step):
    key = step['claim']
    q = index[key]
    note = index[q['reasoning_ref']]
    doc = record['document']
    dates = {d['id'] for d in doc['dates'] if d['kind'] in {'calendar', 'interval'}}
    links = {a['id'] for e in record['entries'] for a in e.get('dates') or []}
    require(q['support'] in {'ambiguous', 'unresolved'} and not q.get('null_reason')
            and 'alternatives' not in q and not note['premise_refs']
            and not note.get('supporting_evidence_refs') and step['text'].strip()
            and _binding(index, step) == step['binding'],
            f'{key}: changed date assessment')
    require([a for a in record['qualifications'] if a['reasoning_ref'] == note['id']] == [q]
            and not any(key in a['premise_refs'] for a in record['reasoning']),
            f'{key}: shared or dependent assessment')
    targets = []
    for k, field, value in step['targets']:
        target = dict(record_id=k, field=field)
        valid = ((k in dates and field in {'/year_formula', '/month_name', '/day',
                                          '/year_number', '/kind', '/end_ref', '/start_ref'})
                 or (k in links and field in {'/ref', '/role'}))
        require(valid and value is not None and resolve_target(index, target) == value
                and target in q['targets'] and target not in targets
                and all(o == q or target not in o['targets'] for o in record['qualifications']),
                f'{key}: absent or competing date field')
        targets.append(target)
    fields = [t for t in q['targets'] if t not in targets]
    refs = dict(step['refs'])
    require(targets and refs and len(refs) == len(step['refs'])
            and all(literal[k] == v for k, v in refs.items())
            and all(set(index[t['record_id']]['evidence']).intersection(refs) for t in targets),
            f'{key}: different local authority')
    move = set(step.get('move', ()))
    marks = [m for m in q.get('reading_marks', ()) if m['evidence_ref'] in move]
    require({m['evidence_ref'] for m in marks} == move <= refs.keys()
            and (fields or (not move and set(note['evidence_refs']) <= refs.keys())),
            f'{key}: lost evidence or wrong mark')
    for rid, prior, replacement in step.get('notes', ()):
        require(doc['source_id'] == 'P101830' and rid in {'reason28', 'reason29'}
                and index[rid]['text'].count(prior) == 1 and prior != replacement,
                f'{key}: unexpected legacy cross-reference')
    peers = []
    for sid, version, spans, phrase in step.get('witnesses', ()):
        raw = _sources()[sid, version['sha256']]
        require(sid != doc['source_id'] and version['sha256'] == digest(raw)
                and version['bytes'] == len(raw) and version['encoding'] == 'utf-8'
                and phrase and extract_evidence(dict(spans=spans), source_lines(raw)) == phrase,
                f'{key}: incorrect lexical comparison')
        peers.append((sid, version, spans, raw))
    return q, note, targets, fields, marks, peers


def repair(record, plan, original):
    literal, _ = _witness(record['document'], original)
    index = local_index(record)
    sources = {peer['source_id'] for peer in record.get('supporting_sources', ())}
    require(plan and len({step['claim'] for step in plan}) == len(plan)
            and all(sid not in sources for step in plan for sid, *_ in step.get('witnesses', ())),
            'overlapping comparison, empty or duplicate date plan')
    ready = [_check(record, index, literal, step) for step in plan]
    editor = RecordBuilder._for_edit(record, original, namespace='calendar')
    edits = []
    for step, (q, note, targets, fields, marks, peers) in zip(plan, ready, strict=True):
        external = [editor.supporting_anchor(sid, version, spans, original=raw)
                    for sid, version, spans, raw in peers]
        refs = [k for k, _ in step['refs']]
        impact = list(dict.fromkeys([*q['impact'], 'meaning', 'evidence_dependence']))
        if fields:
            q['targets'] = fields
            if marks:
                prior = q.pop('reading_marks')
                kept = [m for m in prior if m not in marks]
                if kept:
                    q['reading_marks'] = kept
            supported = editor.qualify(targets, 'well_supported', impact, step['text'], refs,
                                       supporting_evidence_refs=external or None,
                                       **({'reading_marks': marks} if marks else {}))
        else:
            q.update(support='well_supported', impact=impact)
            note.update(text=step['text'], evidence_refs=refs)
            if external:
                note['supporting_evidence_refs'] = external
            supported = q['id']
        for rid, prior, replacement in step.get('notes', ()):
            index[rid]['text'] = index[rid]['text'].replace(prior, replacement)
        edits.append(dict(claim=q['id'], assessment=supported, targets=targets,
                          comparisons=external, remaining=fields))
    return edits
