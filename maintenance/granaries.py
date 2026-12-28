"""Bind storehouse clauses to their reviewed postings."""
from copy import deepcopy
from functools import cache
from pathlib import Path
import re

from . import registry
from .author import RecordBuilder
from .storage import decisions_for, digest, encode, require
from .validator import _witness, extract_evidence, line_tokens, local_index, source_lines


@cache
def decisions():
    return decisions_for("granaries")


@cache
def witnesses():
    return registry.originals(Path(registry.__file__).resolve().parents[1])[0]


def plain(text):
    return ' '.join(re.sub(r'[\[\]#<>!?]', '', text).split())


def _check(record, step, ix, literal, lines):
    doc = record['document']
    sid = doc['source_id']
    kind, key = step['mode'], step['key']
    require(step['reason'].strip() and step['words'] and
            all(1 <= i <= len(lines) and line_tokens(lines[i - 1]) == words
                for i, words in step['words']),
            f'{sid}/{key}: changed wording')
    caption = ' '.join(' '.join(words) for _, words in step['words'])
    refs = step['evidence']
    require(refs and all(literal[e] == text for e, text in refs),
            f'{sid}/{key}: changed anchors')
    anchor = [e for e, _ in refs]
    require(set(s['line'] for e in anchor for s in ix[e]['spans']) ==
            set(i for i, _ in step['words']), f'{key}: changed scope')
    if kind == 'duplicate':
        host = ix[step['entry']]
        link, keeper = ix[key], ix[step['keep']]
        require(link in host['participants'] and keeper in host['participants'] and
                link['role'] == 'unclassified' and keeper['role'] == 'intermediary'
                and link['ref'] == keeper['ref'] and link['evidence'] == keeper['evidence'] == anchor
                and caption == link['native_label'] == 'giri3# ugula# ur-{d}nansze'
                and any(z['subject_id'] == keeper['ref'] and z['type'] == 'title'
                        and z['value']['native_term'] == 'ugula' for z in record['relations']
                        if 'subject_id' in z)
                and encode(record).count(encode(key).strip()) == 1,
                f'{key}: nonredundant participant')
        return
    if kind == 'new':
        edge = ix[key]
        require(edge in record['relations'] and edge['type'] == 'unclassified'
                and edge['subject_id'] == step['entry'] and edge['evidence'] == anchor
                and edge['native_label'] == caption and caption.startswith('i3-dub ')
                and not any(set(anchor).intersection(m['evidence']) for m in record['mentions']),
                f'{key}: changed unindexed caption')
    else:
        mention = ix[key]
        require(mention in record['mentions'] and mention['kind'] in {'place', 'institution'}
                and mention['literal'] == step['literal'] and mention['search_form'] == step['search']
                and plain(mention['literal']) in plain(caption)
                and all(any(a['line'] == z['line'] and a['token_start'] <= z['token_start']
                            and a['token_end'] >= z['token_end']
                            for ev in anchor for a in ix[ev]['spans'])
                        for k in mention['evidence'] for z in ix[k]['spans']),
                f'{key}: changed mention')
    if kind == 'bare':
        require(not plain(caption).endswith('-ta') and plain(caption).startswith('i3-dub ')
                and step['peers'], f'{key}: invalid comparison')
        for s, version, spans, phrase in step['peers']:
            raw = witnesses()[s, version['sha256']]
            require(s != sid and digest(raw) == version['sha256'] and len(raw) == version['bytes']
                    and extract_evidence(dict(spans=spans), source_lines(raw)) == phrase
                    and s not in {x['source_id'] for x in record.get('supporting_sources', [])},
                    f'{key}: comparison not bound')
    else:
        require(plain(caption).endswith('-ta') and not re.search(r'-ta\?', caption)
                and not plain(caption).endswith('-ta-ta'),
                f'{key}: absent or queried ablative')
    if kind == 'search':
        require(plain(mention['literal']).endswith('-ta') and
                (mention['search_form'] == plain(mention['literal'])
                 or (sid == 'P116515' and mention['search_form'] == 'musz2-ar-mu-gub')),
                f'{key}: unexpected search boundary')
        return
    require(kind in {'source', 'origin', 'add', 'new', 'bare'}, f'{key}: unexpected operation')
    entry = ix[step['entry']]
    require(entry in record['entries'] and entry.get('measurements')
            and any(v['function'] == 'amount' for v in entry['measurements'])
            and entry['part_id'] == step['part']
            and (kind == 'new' or entry['part_id'] == mention['part_id']),
            f'{key}: changed posting')
    attached = [p for p in entry.get('participants', []) + entry.get('places', []) if p['ref'] == key]
    if kind in {'source', 'bare', 'origin'}:
        p = ix[step['link']]
        expected = {'source': 'unclassified', 'bare': 'source', 'origin': step.get('old')}[kind]
        require(attached == [p] and p['role'] == expected
                and (p['evidence'] == anchor or
                     (sid == 'P101996' and p['evidence'] == mention['evidence'] and
                      set(p['evidence']) <= set(anchor)))
                and (kind != 'source' or p.get('native_label') == caption)
                and mention['kind'] == ('place' if kind == 'origin' else 'institution'),
                f'{key}: missing or competing attachment')
    elif kind == 'add':
        require(not attached and mention['kind'] == 'institution' and anchor == mention['evidence'],
                f'{key}: already linked')
        chain = [ix[x] for x in step['chain']]
        require(all(edge in record['relations'] and edge['type'] == 'unclassified'
                    and edge['native_label'] == caption and edge['evidence'] == anchor
                    for edge in chain) and chain[0]['subject_id'] == key,
                f'{key}: changed native link')
        if len(chain) == 1:
            require(chain[0].get('object_id') == entry['id'] or chain[0].get('scope_refs') == [entry['id']],
                    f'{key}: no posting scope')
        else:
            require(len(chain) == 2 and chain[0]['object_id'] == chain[1]['subject_id']
                    and chain[1]['scope_refs'] == [entry['id']], f'{key}: detached caption')
    protected = {key, step.get('link'), *step.get('chain', [])}
    for q in record['qualifications']:
        for target in q['targets']:
            if target['record_id'] not in protected:
                continue
            if target['record_id'] == key and target['field'] == '/search_form':
                continue
            require(q['support'] == 'well_supported' and not q.get('alternatives'),
                    f'{key}: competing endpoint or role')
        for option in q.get('alternatives', {}).get('options', []):
            require(all(a['target']['record_id'] not in protected or
                        (a['target']['record_id'] == key and a['target']['field'] == '/search_form')
                        for a in option['assignments']), f'{key}: alternative role')


def _apply(record, editor, step):
    ix = local_index(record)
    kind, key = step['mode'], step['key']
    evidence = [ev for ev, _ in step['evidence']]
    targets, peers = [], []
    edit = dict(mode=kind, id=key, reason=step['reason'], lines=[n for n, _ in step['words']])
    if kind == 'search':
        edit['prior'] = ix[key]['search_form']
        ix[key]['search_form'] = plain(ix[key]['literal']).removesuffix('-ta')
        targets.append(dict(record_id=key, field='/search_form'))
    else:
        entry = ix[step['entry']]
        edit['entry'] = entry['id']
        if kind == 'duplicate':
            link = ix[key]
            edit.update(prior=deepcopy(link), position=entry['participants'].index(link))
            entry['participants'].remove(link)
            return edit
        if kind == 'source':
            link = ix[step['link']]
            edit.update(prior=deepcopy(link), link=link['id'])
            del link['native_label']
            link['role'] = 'source'
        elif kind == 'bare':
            link = ix[step['link']]
            for sid, version, spans, _ in step['peers']:
                peers.append(editor.supporting_anchor(sid, version, spans,
                              original=witnesses()[sid, version['sha256']]))
            evidence = list(dict.fromkeys([*entry['evidence'], *entry['action']['evidence'], *evidence]))
        else:
            if kind == 'new':
                key = editor.mention('institution', evidence, entry['part_id'],
                                  plain(ix[key]['native_label']).removesuffix('-ta'))
                edit['mention'] = key
                targets.extend(dict(record_id=key, field=f) for f in ('/kind', '/search_form'))
            role = 'origin' if kind == 'origin' else 'source'
            link = editor.link(key, role, evidence)
            entry.setdefault('places' if role == 'origin' else 'participants', []).append(link)
            edit['added'] = link['id']
        targets.append(dict(record_id=link['id'], field='/role'))
        evidence = list(dict.fromkeys([*evidence, *entry['evidence']]))
    if kind == 'source' and any(targets[0] in q['targets'] for q in record['qualifications']):
        return edit
    edit['qualification'] = editor.qualify(targets, 'well_supported',
        ['meaning', 'evidence_dependence', 'permitted_use'], step['reason'], evidence,
        supporting_evidence_refs=peers or None)
    return edit


def _check_step(record, step, ix, literal, lines):
    mode = step['mode']
    if mode not in {'split', 'caption', 'embedded'}:
        _check(record, step, ix, literal, lines)
        if 'assessment' in step:
            q = ix[step['assessment']]
            require(q['support'] == 'well_supported' and not q.get('alternatives')
                    and q['targets'] == [dict(record_id=step['key'], field='/search_form')]
                    and ix[q['reasoning_ref']]['text'] == step['old_reason'],
                    'conflicting search claim')
        return
    n, words = step['words'][0]
    ev, phrase = step['evidence'][0]
    require(n > 0 and n <= len(lines) and words == line_tokens(lines[n - 1])
            and literal[ev] == phrase == ' '.join(words)
            and plain(phrase).endswith('-ta') and not phrase.endswith('-ta?')
            and step['reason'].strip() and len(step['words']) == len(step['evidence']) == 1,
            'changed source clause')
    entry = ix[step['entry']]
    owner = ix[step['link']]
    mention = ix[step['key']]
    require(entry in record['entries'] and mention in record['mentions']
            and owner in entry['participants'] and owner['ref'] == mention['id']
            and owner['role'] == 'unclassified' and owner['native_label'] == phrase
            and owner['evidence'] == [ev] and entry['part_id'] == mention['part_id']
            and entry['part_id'] == step['part'], 'changed store attachment')
    if mode == 'split':
        require(phrase.startswith('i3-dub ') and mention['kind'] == 'person'
                and phrase.split()[-1] == mention['literal']
                and not any(m['literal'] == phrase for m in record['mentions'])
                and any(x['function'] == 'amount' for x in entry['measurements']),
                'changed nested designation')
        if step.get('reference'):
            place = ix[step['reference']]
            require(place in entry['places'] and place['role'] == 'reference_location'
                    and place['evidence'] == [ev] and ix[place['ref']]['literal'] == words[1],
                    'changed nested place')
    else:
        require(mention['kind'] == 'institution' and phrase.endswith(mention['literal'])
                and mention['literal'].startswith('i3-dub '),
                'changed institutional designation')
        if mode == 'caption':
            scope = ix[step['scope']]
            require(not entry.get('measurements') and scope in record['relations']
                    and scope['subject_id'] == entry['id'] and scope['evidence'] == [ev]
                    and scope['native_label'] == phrase == mention['literal']
                    and scope['scope_refs'] == step['covered']
                    and step['counterpart'] == scope['scope_refs'][-1],
                    'unbound reference caption')
            counterpart = ix[step['counterpart']]
            require(counterpart in record['entries'] and counterpart['part_id'] == entry['part_id']
                    and any(a['function'] == 'amount' and ix[a['subject_ref']]['type_id'] == 'barley'
                            for a in counterpart['measurements'])
                    and not any(x['ref'] == mention['id'] for x in counterpart.get('participants', [])),
                    'changed grain counterpart')
        else:
            require(phrase.startswith('sze ur5-ra i3-dub ') and entry['action']['type'] == 'loan'
                    and any(a['function'] == 'amount' and ix[a['subject_ref']]['type_id'] == 'barley'
                            for a in entry['measurements']), 'changed loan clause')
    for q in record['qualifications']:
        if any(t['record_id'] in {owner['id'], step.get('scope')} for t in q['targets']):
            require(q['support'] == 'well_supported' and 'alternatives' not in q,
                    'held source clause')


def _apply_step(record, editor, step):
    mode = step['mode']
    ix = local_index(record)
    if mode not in {'split', 'caption', 'embedded'}:
        edit = _apply(record, editor, step)
        if 'assessment' in step:
            note = ix[ix[step['assessment']]['reasoning_ref']]
            edit.update(note=note['id'], prior_reason=note['text'])
            note['text'] = step['reason']
        return edit
    host = ix[step['entry']]
    ev = step['evidence'][0][0]
    key = step['key']
    edit = dict(mode=mode, id=key, entry=host['id'], reason=step['reason'],
              lines=[step['words'][0][0]])
    targets = []
    if mode == 'split':
        key = editor.mention('institution', [ev], host['part_id'],
                           plain(step['evidence'][0][1]).removesuffix('-ta'))
        edit['mention'] = key
        targets.extend(dict(record_id=key, field=f) for f in ('/kind', '/search_form'))
    else:
        link = ix[step['link']]
        edit.update(prior=deepcopy(link), link=link['id'])
        link.pop('native_label')
        link['role'] = 'source'
        targets.append(dict(record_id=link['id'], field='/role'))
    refs = [ev]
    if mode != 'embedded':
        dest = ix[step['counterpart']] if mode == 'caption' else host
        link = editor.link(key, 'source', [ev])
        dest.setdefault('participants', []).append(link)
        edit.update(added=link['id'], destination=dest['id'])
        targets.append(dict(record_id=link['id'], field='/role'))
        refs.extend(x for x in dest['evidence'] if x not in refs)
    edit['qualification'] = editor.qualify(targets, 'well_supported',
        ['meaning', 'evidence_dependence', 'permitted_use'], step['reason'], refs)
    return edit


def repair(record, plan, original):
    literal, lines = _witness(record['document'], original)
    ix = local_index(record)
    sid = record['document']['source_id']
    require(sid in decisions() and decisions()[sid] == (digest(encode(record)), plan),
            f'{sid}: expected the exact reviewed predecessor and decision list')
    for step in plan:
        _check_step(record, step, ix, literal, lines)
    updated = deepcopy(record)
    editor = RecordBuilder._for_edit(updated, original, namespace='store')
    changes = [_apply_step(updated, editor, step) for step in plan]
    record.update(updated)
    return changes
