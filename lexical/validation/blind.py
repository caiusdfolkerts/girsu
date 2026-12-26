"""Audit item spans and changed layout matches with answers hidden from reviewers.

Draw once from a frozen release. Preserve the draw across later revisions.
Displayed CDL line ordinals and inclusive word numbers start at one.
"""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from pathlib import Path
import sys

from lexical.align import key
from lexical.fields import lines
from lexical.query import Index

HERE = Path(__file__).parent
QUOTAS = {'baseline': 90, 'segmented': 10, 'repeat': 10, 'elsewhere': 10}
LAYOUT = {'blank': 11, 'reflow': 21, 'swapped': 1, 'control': 14}
NONE = (0, 0, 0)


def edition(db, source):
    rows = db.execute("""SELECT line_no,label,form,frag FROM word
        WHERE source=? ORDER BY line_no,position""", (source,))
    external = {}
    for ordinal, label, form, frag in rows:
        external.setdefault(ordinal, (label, []))[1].append((form,frag))
    return external


def selections(db, source):
    """Deduplicate by physical support, independently of lemma and classification."""
    fields = defaultdict(list)
    for target, line, token, start, end, spelling in db.execute("""
        SELECT t.id,p.line,p.token,p.start,p.end,p.spelling
        FROM current_target t JOIN piece p ON p.target=t.id
        WHERE t.source=? AND t.kind='item' ORDER BY t.id,p.position""", (source,)):
        fields[target].append((line,token,start,end,spelling))
    result = {}
    for parts in fields.values():
        n, i = parts[0][:2]
        if all((row,j,a,b) == (n,i+k,0,len(s)) for k,(row,j,a,b,s) in enumerate(parts)):
            result[n,i,i+len(parts)] = [s for *_,s in parts]
    return result


def proposed(db, source, line, start, end):
    """Test coverage of the written selection regardless of POS or lemma."""
    groups = list(db.execute("""SELECT start,end,external,first,stop,match FROM alignment
        WHERE source=? AND line=? AND start>=? AND start<? ORDER BY start""",
        (source,line,start,end)))
    if not groups:
        return NONE, False
    external, first = groups[0][2:4]
    i, j = start, first
    segmented = False
    for a,b,n,x,y,match in groups:
        if (a,n,x)!=(i,external,j) or match not in ('exact','segmented'):
            return NONE, False
        i,j = b,y
        segmented |= match == 'segmented'
    return ((external+1,first+1,j),segmented) if i==end else (NONE,False)


def draw(db):
    pools = defaultdict(list)
    for sid, raw in db.execute('SELECT source,witness FROM document WHERE oracc IS NOT NULL'):
        local = [l for l in lines(raw) if l.label and l.tokens]
        if len(local)>40 or sum(len(l.tokens) for l in local)>180:
            continue
        external = edition(db,sid)
        if not external or len(external)>40 or sum(len(g) for _,g in external.values())>180:
            continue
        local_lines = {l.number:l for l in local}
        freq = Counter(key(form) for _,g in external.values() for form,frag in g)
        for (n,i,j), words in selections(db,sid).items():
            if n not in local_lines or list(local_lines[n].tokens[i:j])!=words:
                continue
            address = (sid,n,i,j)
            pools['baseline'].append(address)
            prediction, segmented = proposed(db,*address)
            if segmented:
                pools['segmented'].append(address)
            if len(words)==1:
                count = freq[key(words[0])]
                if count>=2:
                    pools['repeat'].append(address)
                if count and prediction==NONE:
                    pools['elsewhere'].append(address)
    selected, used = {}, set()
    for name, size in QUOTAS.items():
        target = len(selected) + size

        def rank(addr):
            return sha256(f'blind-v1|{name}|{addr}'.encode()).digest()

        for addr in sorted(pools[name],key=rank):
            if addr[0] in used:
                continue
            used.add(addr[0])
            selected[addr]=name
            if len(selected)==target:
                break
        print(name,len(pools[name]),file=sys.stderr)
    if Counter(selected.values()) != Counter(QUOTAS):
        raise ValueError('Insufficient eligible cases')
    order = sorted(selected, key=lambda a: sha256(str(a).encode()).digest())
    return [(addr, selected[addr]) for addr in order]


def display(db, case, address):
    sid,n,i,j = address
    raw, = db.execute('SELECT witness FROM document WHERE source=?',(sid,)).fetchone()
    out=[f'Case {case}', 'Girsu']
    for l in lines(raw):
        if l.raw.startswith('@'):
            out.append(l.raw)
        if l.label and l.tokens:
            tokens=list(l.tokens)
            if l.number==n:
                tokens[i:j]=['⟦'+' '.join(tokens[i:j])+'⟧']
            out.append(l.label+'. '+' '.join(tokens))
    out.append('ORACC')
    for ordinal,(label,words) in edition(db,sid).items():
        shown=[]
        for k,(form,frag) in enumerate(words,1):
            extra='‹'+frag+'›' if frag and frag!=form else ''
            shown.append(f'{k}:{form}{extra}')
        out.append(f'{ordinal+1} ({label}) '+ ' '.join(shown))
    return '\n'.join(out)+'\n'


def reviewed(row, external, prefix=''):
    answer = tuple(int(row[prefix+k]) for k in ('line','first','last'))
    if answer not in (NONE, (-1,-1,-1)):
        n,i,j = answer
        if n-1 not in external or not 1<=i<=j<=len(external[n-1][1]):
            raise ValueError(f'Invalid reviewed word range in case {row["case"]}')
    return answer


def outcome(answer, prediction):
    if min(answer)<0:
        return 'indeterminate'
    if answer==prediction:
        return 'agreement' if prediction!=NONE else 'both withheld'
    return 'miss' if prediction==NONE else 'disagreement'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,required=True)
    parser.add_argument('--layout',action='store_true',help='check the separate layout sample')
    selection=parser.add_mutually_exclusive_group()
    selection.add_argument('--draw',action='store_true',help='show the original cases without answers')
    selection.add_argument('--redraw',action='store_true',help='sample the current build afresh')
    args=parser.parse_args()
    if args.layout and args.redraw:
        parser.error('The layout follow-up uses frozen coordinates from a comparison of two builds')
    with Index(args.db) as index:
        if args.redraw:
            for case,(address,_) in enumerate(draw(index.db),1):
                print(display(index.db,case,address))
            return
        filename = 'layout-review.csv' if args.layout else 'blind-review.csv'
        with (HERE/filename).open(encoding='utf-8') as f:
            review=list(csv.DictReader(f))
        if (Counter(r['group'] for r in review)!=Counter(LAYOUT if args.layout else QUOTAS)
                or len({r['source'] for r in review})!=(33 if args.layout else 120)
                or sum(bool(r['second_line']) for r in review)!=(9 if args.layout else 24)):
            raise ValueError('Unexpected review sample')
        initial, result, paired = Counter(), Counter(), Counter()
        writer=csv.writer(sys.stdout,lineterminator='\n')
        if not args.draw:
            writer.writerow('case group source line start end initial proposed reviewed original_result result note'.split())
        for case,r in enumerate(review,1):
            addr=(r['source'],int(r['physical']),int(r['start']),int(r['end']))
            group=r['group']
            shown=display(index.db,case,addr)
            if case!=int(r['case']) or r['digest']!=sha256(shown.encode()).hexdigest():
                raise ValueError(f'Blind review case {case} changed')
            if args.draw:
                print(shown)
                continue
            if not args.layout and addr[1:] not in selections(index.db,addr[0]):
                raise ValueError(f'Item selection {case} changed')
            external = edition(index.db,addr[0])
            answer = reviewed(r,external)
            original = reviewed(r,external,'initial_')
            if r['second_line']:
                second = reviewed(r,external,'second_')
                paired['agree' if second==answer else 'disagree']+=1
            prediction,_=proposed(index.db,*addr)
            before, status = outcome(answer,original), outcome(answer,prediction)
            initial[group,before]+=1
            result[group,status]+=1
            writer.writerow([case,group,*addr,original,prediction,answer,before,status,r['note']])
        if not args.draw:
            print('Initial',initial,'\nCurrent',result,'\nPaired',paired,file=sys.stderr)


if __name__=='__main__':
    main()
