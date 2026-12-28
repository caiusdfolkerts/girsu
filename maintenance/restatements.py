"""Retain native account captions without imputing their missing values or scope."""
from .storage import decisions_for, digest, encode, require
from .validator import local_index, _witness, line_tokens


def decisions():
    return decisions_for('restatements', key='line')


def _check(record, index, literals, lines, step):
    n, key, ev, label, mode = (step[k] for k in ('line', 'entry', 'evidence', 'label', 'mode'))
    require(0 < n <= len(lines), 'invalid line')
    words = line_tokens(lines[n - 1])
    require(words == step['words'] and step['reason'].strip() and label,
            f'{n}: changed wording')
    rid = f'caption_{n}'
    require(not any(k in index for k in (rid, 'q_' + rid, 'reason_' + rid, 'ev_' + rid, 'action_' + rid)),
            f'{n}: repeated ID')
    if ev:
        spans = index[ev]['spans']
        require(len(spans) == 1 and spans[0]['line'] == n and literals[ev] == label,
                f'{n}: changed evidence')
    else:
        require(mode == 'caption' and ' '.join(words) == label and
                not any(z['line'] == n for v in record['document']['evidence'] for z in v['spans']),
                f'{n}: existing evidence')
    if mode == 'caption':
        require(key is None and label in {'gub-ba-am3', 'gu4 apin gub-ba', 'ud5 gub-ba'}
                and label == ' '.join(words), f'{n}: changed heading')
        parts = [x['id'] for x in record['document']['parts']
               if any(z['start'] <= n < z['end'] for z in x['line_ranges'])]
        require(len(parts) == 1 and not any(ev in e['evidence'] for e in record['entries']),
                f'{n}: ambiguous part or existing entry')
        return parts[0]
    entry = index[key]
    require(entry in record['entries'] and any(z['start'] <= n < z['end']
            for z in index[entry['part_id']]['line_ranges']), f'{n}: changed entry')
    if mode == 'subtotal':
        measure, = entry['measurements']
        require(entry['kind'] == 'detail' and ev in entry['evidence'] and words[:2] == ['[szunigin', 'x]']
                and measure['adopted'] is None and measure['function'] == 'amount'
                and measure['subject_ref'] in {a['id'] for a in entry['items']}
                and 'membership' not in entry and not any(
                    a['record_id'] == key and a['field'] == '/kind' for q in record['qualifications']
                    for a in q['targets']), f'{key}: changed recap')
    else:
        require(mode == 'label' and any(v in label.split() for v in ('su-su', 'gub-ba', 'zi-ga', 'ri-ri-ga'))
                and not any(x.get('subject_id') == key and x.get('native_label') == label
                            for x in record['relations']), f'{key}: changed predicate')
        require(any(z['line'] == n for ref in entry['evidence'] for z in index[ref]['spans'])
                or any(ev in x['evidence'] for x in entry.get('participants') or []),
                f'{key}: changed predicate scope')
    return entry['part_id']


def repair(record, plan, original):
    """Replay only the assessed postings on the pinned predecessor."""
    prior = digest(encode(record))
    require(plan and all(step['prior'] == prior for step in plan)
            and len({step['line'] for step in plan}) == len(plan), 'changed predecessor or duplicate line')
    index = local_index(record)
    literals, lines = _witness(record['document'], original)
    parts = [_check(record, index, literals, lines, step) for step in plan]
    edits = []
    for step, part in zip(plan, parts, strict=True):
        n, key, ev, label, mode = (step[k] for k in ('line', 'entry', 'evidence', 'label', 'mode'))
        rid = f'caption_{n}'
        qid = 'q_' + rid
        reason = 'reason_' + rid
        edit = dict(id=rid, mode=mode, line=n, entry=key, qualification=qid, reason=reason)
        if mode == 'caption':
            if not ev:
                ev = 'ev_' + rid
                record['document']['evidence'].append(dict(id=ev, spans=[
                    dict(line=n, token_start=0, token_end=len(step['words']))]))
                edit['anchor'] = ev
            action = dict(id='action_' + rid, type='other', state='stated', evidence=[ev], native_label=label)
            record['entries'].append(dict(id=rid, part_id=part, kind='detail', evidence=[ev], action=action))
            targets = [dict(record_id=action['id'], field='/type')]
        elif mode == 'subtotal':
            index[key]['kind'] = 'subtotal'
            edit.update(id=key, prior='detail', result='subtotal')
            targets = [dict(record_id=key, field='/kind')]
        else:
            rel = dict(id=rid, type='unclassified', subject_id=key, native_label=label, evidence=[ev],
                     value=dict(code='unclassified', native_term=label))
            record['relations'].append(rel)
            targets = [dict(record_id=rid, field='/value')]
        claim = dict(id=qid, support='well_supported', targets=targets,
                   impact=['meaning', 'evidence_dependence', 'permitted_use'], reasoning_ref=reason)
        if mode == 'subtotal' or label.startswith('[szunigin'):
            claim['reading_marks'] = [dict(evidence_ref=ev, condition='restored')]
        elif '#' in label:
            claim['reading_marks'] = [dict(evidence_ref=ev, condition='damaged')]
        record['reasoning'].append(dict(id=reason, evidence_refs=[ev], premise_refs=[], text=step['reason']))
        record['qualifications'].append(claim)
        edits.append(edit)
    return edits
