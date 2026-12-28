"""Attach local offices to their grain and field counterparts."""
from copy import deepcopy
from functools import cache
import re

from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, line_tokens, local_index


@cache
def decisions():
    pins = decisions_for("counterpart_offices")
    for sid, (_, plan) in pins.items():
        endpoints = {(step["entry"], step["holder"]) for step in plan}
        require(len(endpoints) == len(plan), f"{sid}: duplicate counterpart")
    return pins


def _check(record, step, ix, literal, lines):
    sid = record['document']['source_id']
    mode = step['mode']
    target, holder, title, link, host = (ix[step[k]] for k in ('entry', 'holder', 'title', 'link', 'host'))
    key = f"{sid}/{target['id']}/{holder['id']}"
    words = step['words']
    start, stop = words[0][0], words[-1][0]
    require(start < stop and [i for i, _ in words] == list(range(start, stop + 1))
            and all(line_tokens(lines[i - 1]) == tokens for i, tokens in words)
            and all(re.match(r'\s*(?:\d|#)', lines[i - 1]) for i, _ in words),
            f'{key}: changed or interrupted passage')
    require(step['evidence'] and all(literal[e] == phrase for e, phrase in step['evidence'])
            and [e for e, _ in step['evidence']] == target['evidence'] + link['evidence'],
            f'{key}: changed anchors')
    def at(obj, n):
        return all(s['line'] == n for k in obj['evidence'] for s in ix[k]['spans'])
    inherited = (mode == 'scope' and at(title, stop - 1)
                 and words[-1][1][0] == 'u3' and words[-2][1][-1] == 'engar')
    require(at(target, start) and at(link, stop) and at(holder, stop) and (at(title, stop) or inherited)
            and target in record['entries'] and host in record['entries']
            and holder in record['mentions'] and holder['kind'] == 'person'
            and holder['part_id'] == target['part_id'] == host['part_id']
            and link in host.get('participants', []) and link['ref'] == holder['id']
            and title in record['relations'] and title['type'] == 'title'
            and title['subject_id'] == holder['id']
            and title['value']['code'] in ('farmer', 'overseer')
            and target.get('items') and all(p['role'] == 'source' and p['ref'] != holder['id']
                                            for p in target.get('participants', [])),
            f'{key}: wrong endpoint or holder')
    require(not any(target['id'] in z.get('scope_refs', []) for z in record['relations']
                    if z.get('subject_id') in (holder['id'], host['id'])),
            f'{key}: already scoped')
    protected = {holder['id'], title['id'], link['id'], step.get('office')}
    for q in record['qualifications']:
        require(not any(a['record_id'] in protected and a['field'] != '/search_form'
                        for a in q['targets']) or (q['support'] == 'well_supported' and not q.get('alternatives')),
                f'{key}: uncertain holder or link')
        require(not any(a['target']['record_id'] in protected for option in q.get('alternatives', {}).get('options', [])
                        for a in option['assignments']), f'{key}: competing claim')
    if mode == 'parallel':
        peers = [ix[e] for e in step['peers']]
        require(sid == 'P101712' and holder['id'] == 'm3' and title['id'] == 'rel22'
                and host['id'] == 'entry62' and target['id'] == 'entry48' and link['id'] == 'link65'
                and link['role'] == 'associated_person' and link['evidence'] == host['evidence']
                and title['value'] == dict(code='farmer', native_term='engar]')
                and ix['q139']['support'] == 'well_supported'
                and ix['q139']['null_reason'] == 'unreadable'
                and holder['search_form'] is None
                and all(a in record['relations'] and a['type'] == 'unclassified'
                        and a['value']['native_term'] == a['native_label']
                        and a['scope_refs'] == [f'entry{i}'] and a['subject_id'] == f'entry{i + 14}'
                        and a['evidence'] == ix[a['subject_id']]['evidence']
                        for a, i in zip(peers, [47, 49, 50], strict=True))
                and ix[ix['q139']['reasoning_ref']]['evidence_refs'] == [
                    peers[0]['evidence'][0], link['evidence'][0], peers[1]['evidence'][0], peers[2]['evidence'][0]],
                f'{key}: missing local parallels')
        return
    recap = ix[step['recap']]
    require(recap in record['relations'] and recap['subject_id'] == target['id']
            and recap['type'] == 'unclassified' and recap.get('scope_refs') and at(recap, start)
            and all(ix[e] in record['entries'] and ix[e]['part_id'] == target['part_id']
                    for e in recap['scope_refs']), f'{key}: changed local scope')
    if mode == 'scope':
        office = ix[step['office']]
        require(title['value']['code'] == 'farmer' and link['role'] == 'unclassified'
                and office in record['relations'] and office['type'] == 'unclassified'
                and office['subject_id'] == host['id'] and office['evidence'] == link['evidence'] == host['evidence']
                and office['native_label'] == link['native_label'] == literal[link['evidence'][0]]
                and office['scope_refs'] == recap['scope_refs']
                and all('engar' in ' '.join(tokens) for _, tokens in words[1:-1])
                and ('engar' in words[-1][1][-1] or inherited)
                and all('?' not in ' '.join(tokens) and '[' not in ' '.join(tokens) for _, tokens in words)
                and not any(q['support'] != 'well_supported' or q.get('alternatives')
                            for q in record['qualifications'] if any(a['record_id'] == recap['id'] for a in q['targets'])),
                f'{key}: changed panel match')
        q, = [q for q in record['qualifications'] if dict(record_id=office['id'], field='/scope_refs') in q['targets']]
        require(q['targets'] == [dict(record_id=office['id'], field='/scope_refs')]
                and ix[q['reasoning_ref']]['evidence_refs'] == link['evidence'],
                f'{key}: changed qualification')
        return
    role = {'overseer': 'supervisor', 'farmer': 'associated_person'}[title['value']['code']]
    require(link['role'] == role and (target.get('measurements') or
            (sid == 'P135579' and target['items'][0]['native_term_id'] in ('atf:sze-bi', 'atf:gig-bi'))),
            f'{key}: changed counterpart')
    if mode == 'shadow':
        require(host['evidence'] == target['evidence'] and not host.get('measurements')
                and host['participants'] == [link] and stop == start + 1,
                f'{key}: changed duplicate line reference')
    elif mode == 'group':
        require(any(z.get('subject_id') == host['id'] and z.get('scope_refs') == recap['scope_refs']
                    for z in record['relations']) and stop == start + 1,
                f'{key}: changed group reference')
    else:
        require(mode == 'direct' and host['id'] in recap['scope_refs']
                and all(any(p['role'] == role and p['ref'] == holder['id'] and p['evidence'] == link['evidence']
                            for p in ix[e].get('participants', [])) for e in recap['scope_refs']),
                f'{key}: incomplete local attachment')
        require(not any(q['support'] != 'well_supported' or q.get('alternatives')
                        for q in record['qualifications'] if any(a['record_id'] == recap['id'] for a in q['targets'])),
                f'{key}: uncertain panel')


def _apply(record, step, editor, ix):
    mode = step['mode']
    entry = ix[step['entry']]
    ev = [e for e, _ in step['evidence']]
    change = dict(mode=mode, entry=entry['id'], holder=step['holder'],
                lines=[n for n, _ in step['words']], reason=step['reason'])
    if mode == 'scope':
        office = ix[step['office']]
        q, = [q for q in record['qualifications'] if dict(record_id=office['id'], field='/scope_refs') in q['targets']]
        note = ix[q['reasoning_ref']]
        change.update(id=office['id'], prior=deepcopy(office['scope_refs']), note=deepcopy(note))
        office['scope_refs'].append(entry['id'])
        note['evidence_refs'] = list(dict.fromkeys(ev + ix[step['title']]['evidence']))
        note['text'] += ' ' + step['reason']
        return change
    if mode == 'parallel':
        label = step['evidence'][-1][1]
        change['id'] = editor.add('relations', dict(type='unclassified', subject_id=step['host'],
             evidence=ix[step['link']]['evidence'], scope_refs=[entry['id']],
             native_label=label, value=dict(code='unclassified', native_term=label)), 'rel')
        field = '/scope_refs'
        ev += [e for p in step['peers'] for e in ix[p]['evidence']]
    else:
        change['had_participants'] = 'participants' in entry
        link = editor.link(step['holder'], ix[step['link']]['role'], ix[step['link']]['evidence'])
        entry.setdefault('participants', []).append(link)
        change['id'] = link['id']
        field = '/role'
    change['qualification'] = editor.qualify([dict(record_id=change['id'], field=field)],
        'well_supported', ['meaning', 'evidence_dependence', 'permitted_use'], step['reason'], ev)
    return change


def repair(record, plan, original):
    sid = record['document']['source_id']
    require(sid in decisions() and decisions()[sid] == (digest(encode(record)), plan),
            f'{sid}: expected reviewed predecessor and decision list')
    require(len({(step['entry'], step['holder']) for step in plan}) == len(plan),
            f'{sid}: duplicate counterpart')
    literal, lines = _witness(record['document'], original)
    ix = local_index(record)
    for step in plan:
        _check(record, step, ix, literal, lines)
    updated = deepcopy(record)
    editor = RecordBuilder._for_edit(updated, original, namespace='field_recaps')
    ix = local_index(updated)
    edits = [_apply(updated, step, editor, ix) for step in plan]
    record.update(updated)
    return edits
