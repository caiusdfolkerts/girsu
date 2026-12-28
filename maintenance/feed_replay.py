"""Link local fodder panels and their separate recaps without inferred operands."""
from .storage import digest, encode, require, decisions_for
from .validator import local_index, _witness


def decisions():
    return decisions_for('feed_replay', key='close')


def apply_feed(record, step, original):
    doc = record['document']
    require(digest(original) == doc['source_version']['sha256'], 'changed original')
    doc['evidence'].extend(step['evidence'])
    i = local_index(record)
    texts, _ = _witness(doc, original)
    close, dark, ox, technical, tally = (step[x] for x in ('close', 'dark', 'ox', 'technical', 'tally'))
    require(all(i[x] in record['entries'] for x in [close, dark, *ox, *technical, tally]),
            'changed posting')
    require(i[close]['kind'] in ('total', 'subtotal') and len(ox) in (1, 2) and len(technical) <= 2 and
            i[tally]['kind'] in ('subtotal', 'total'), 'changed feed panel')
    require(texts[step['heading']] == 'sza3-gal gu4' and
            texts[step['closing']].rstrip('#') == 'szunigin', 'changed source caption')
    purpose = i[step['purpose']]
    require(purpose in doc['purposes'] and purpose['category'] in ('animal_feed', 'other')
            and any(p['ref'] == purpose['id'] for p in i[dark]['purposes']), 'changed purpose')
    def field(key, path):
        return dict(record_id=key, field=path)
    def assess(key, targets, refs, text):
        q = 'q_' + key
        reason = 'reason_' + key
        require(q not in i and reason not in i and all(v in texts for v in refs),
                f'{key}: changed reason or anchor')
        record['qualifications'].append(dict(id=q, targets=targets, support='well_supported',
            impact=['meaning', 'evidence_dependence', 'permitted_use'], reasoning_ref=reason))
        record['reasoning'].append(dict(id=reason, evidence_refs=list(dict.fromkeys(refs)),
                                         premise_refs=[], text=text))
    def scope(key, subject, hosts, anchor):
        require(key not in i and len(hosts) == len(set(hosts)) and subject not in hosts,
                f'{key}: invalid scope')
        label = texts[anchor]
        record['relations'].append(dict(id=key, type='unclassified', subject_id=subject,
            scope_refs=hosts, evidence=[anchor], native_label=label,
            value=dict(code='unclassified', native_term=label)))
    def refs(hosts):
        return [v for k in hosts for v in i[k]['evidence']]
    if step['duplicate']:
        shadow = i['entry1']
        prior = shadow['participants'][0]
        retained = i['entry3']['participants'][0]
        require(not shadow.get('measurements') and len(shadow['participants']) == 1 and
                prior['ref'] == retained['ref'] == 'm1' and prior['evidence'] == retained['evidence'] and
                prior['role'] == retained['role'] == 'associated_person' and
                shadow['dates'][0]['ref'] == i['entry3']['dates'][0]['ref'] and
                not any(t['record_id'] in ('entry1', 'link1', 'link2') for q in record['qualifications']
                        for t in q['targets']), 'changed duplicate')
        record['entries'].remove(shadow)
        i['q1']['targets'].append(field(retained['id'], '/role'))
        i['reason1']['evidence_refs'] = list(dict.fromkeys(i['entry3']['evidence'] + retained['evidence']))
        i['reason1']['text'] = 'The single Ur-Baba name follows the second sheep provision at L8. Its local association is retained with that posting. No independent transaction, ownership, receipt, office, family, herd continuity or identification across accounts follows.'
    if step['purpose_change']:
        require(purpose['category'] == 'other', 'changed cattle purpose')
        purpose['category'] = 'animal_feed'
    panel = ox + technical + [tally]
    if step['ox_text']:
        scope('rel_ox_panel', dark, panel, step['heading'])
        targets = [field('rel_ox_panel', '/scope_refs'), field(purpose['id'], '/category')]
        if technical:
            scope('rel_ground', technical[0], ox, step['ground'])
            targets.append(field('rel_ground', '/scope_refs'))
        assess('ox_panel', targets, refs([*panel, dark]) + [step['heading']] + ([step['ground']] if technical else []), step['ox_text'])
    if step.get('extra_scope'):
        e = step['extra_scope']
        require(i['rel3']['scope_refs'] == ['entry5', 'entry6', 'entry7', 'entry8']
                and i['q23']['targets'] == [field('rel3', '/scope_refs')] and i['q23']['support'] == 'well_supported'
                and i['rel3']['subject_id'] == dark and e == ['entry9', 'entry17'], 'changed group scope')
        i['rel3']['scope_refs'].extend(e)
        i['reason23']['evidence_refs'] = list(dict.fromkeys(i['reason23']['evidence_refs'] + refs(e)))
        i['reason23']['text'] = step['extra_scope_text']
    hosts = step['hosts']
    require(set(hosts) == {e['id'] for e in record['entries'] if e['id'] != close and e.get('measurements')},
            'changed closing scope')
    scope('rel_feed_close', close, hosts, step['closing'])
    amount_keys = step['amounts']
    require(all(i[k]['function'] == 'amount' and i[k]['adopted'] and
                i[k]['adopted']['dimension'] == 'capacity' for k in amount_keys),
            'changed capacity scope')
    assess('feed_close', [field('rel_feed_close', '/scope_refs')] +
           [field(k, '/adopted')for k in amount_keys],
           refs(hosts + [close]) + [step['closing'], step['heading']], step['close_text'])
    for key in step['context_items']:
        item = i[key]
        require(item['type_id'] == 'barley' and item['designation'] and
                item['native_term_id'] in ('atf:sze', 'atf:sze-bi'), 'changed grain designation')
        item.update(designation=None, native_term_id=None)
    if step['context_items']:
        assess('context_grain', [field(key, '/type_id') for key in step['context_items']],
               refs(hosts + [close]), step['context_text'])
    for pos, (host, rows, anchor) in enumerate(step['paired'], 1):
        require(texts[anchor] == 'sze' and all(i[k].get('measurements') for k in [host, *rows]),
                'changed named grain posting')
        key = 'sheep_panel_' + str(pos)
        scope('rel_' + key, host, rows, anchor)
        assess(key, [field('rel_' + key, '/scope_refs')], refs([*rows, host]) + [anchor],
               'The named grain line closes the immediately preceding stock lines with their rate statements. It belongs with that local panel. Keep its separate written amount without deriving it by multiplying the rates or restoring any uncertain stock classification.')
    for relation, members in step['count_repeats']:
        require(i[relation]['type'] == 'repeated_representation' and i[relation]['members'] == members
                and all(i[k]['adopted']['dimension'] == 'count' for k in members)
                and i[members[0]]['adopted'] == i[members[1]]['adopted'], 'changed repeated heads')
        assess('heads_' + relation, [field(k, '/adopted')for k in members],
               i[relation]['evidence'] + refs(members),
               'The same animal class appears once in the detail and again in the marked recap with the same head count. The two counts represent one class in this account. Keep both statements without adding the recap as a second allotment or inferring herd identity beyond this record.')
    return dict(id=close, ox=panel, technical=technical, duplicate=step['duplicate'])


def repair(record, plan, original):
    from copy import deepcopy
    require(len(plan) == 1, 'expected one account')
    step = plan[0]
    require(digest(encode(record)) == step['base'], 'changed source version')
    require(digest(encode({k: v for k, v in step.items() if k != 'binding'})) == step['binding'],
            'changed reviewed edits')
    projected = deepcopy(record)
    changes = apply_feed(projected, step, original)
    record.clear()
    record.update(projected)
    return [changes]
