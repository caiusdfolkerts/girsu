"""Draw whole alignment groups for review of positions across the two editions."""
import csv
from hashlib import sha256
from pathlib import Path
import sys

from lexical.query import ALTERNATE_FORMS, Index
from lexical.validation.blind import display

HERE = Path(__file__).parent


def pools(db):
    # First five strata sample editorial disagreements. The last two sample numeral-bearing fields.
    for rule in ('saga', 'prefix', 'group', 'attested', 'aform'):
        if rule == 'aform':
            select, args = ALTERNATE_FORMS, ()
        elif rule == 'attested':
            select, args = 'SELECT analysis FROM attestation', ()
        else:
            select, args = 'SELECT analysis FROM comparison WHERE rule=?', (rule,)
        yield rule, db.execute(f"""SELECT DISTINCT w.alignment FROM analysis a
            JOIN word w ON a.word=w.id JOIN hit h ON h.analysis=a.id
            JOIN current_target t ON t.id=h.target WHERE a.id IN ({select})""", args)
    for basis, match in [('number', 'exact'), ('segmented_number', 'segmented')]:
        yield basis, db.execute("""SELECT DISTINCT l.id FROM completion c
            JOIN current_target t ON t.id=c.target JOIN piece p ON p.target=t.id
            JOIN alignment l ON l.id=p.alignment WHERE t.kind='item' AND c.basis=?
            AND l.match=? AND (?='segmented' OR EXISTS (
                SELECT 1 FROM word w JOIN analysis a ON w.id=a.word
                WHERE w.alignment=l.id AND a.pos='n' AND a.cf=''))""", (basis, match, match))


def draw(db):
    seen = set()
    for name in ('blind-review', 'layout-review', 'multiline-review', 'review'):
        with (HERE/(name+'.csv')).open() as f:
            seen.update(r['source'] for r in csv.DictReader(f))
    chosen = []
    for rule, pool in pools(db):
        def rank(row):
            return sha256(f'convention-v1|{rule}|{row[0]}'.encode()).digest()

        count = 0
        for lid, in sorted(pool, key=rank):
            row = db.execute("""SELECT source,line,start,end,external+1,first+1,stop
                FROM alignment WHERE id=?""", (lid,)).fetchone()
            if row[0] in seen:
                continue
            if len(display(db, 0, row[:4])) > 3200:
                continue
            seen.add(row[0])
            chosen.append((rule, *row))
            count += 1
            if count == 8:
                break
        if count != 8:
            raise ValueError(f'Insufficient passages for {rule}')
    return sorted(chosen, key=lambda x: sha256(x[1].encode()).digest())


def render(db, folder):
    with (folder/'convention-proposals.csv').open('x') as out, (folder/'convention-cases.txt').open('x') as cases:
        w = csv.writer(out, lineterminator='\n')
        w.writerow('case rule source physical start end line first last sha256'.split())
        for n, row in enumerate(draw(db), 1):
            passage = display(db, n, row[1:5])
            cases.write(passage+'\n')
            w.writerow([n, *row, sha256(passage.encode()).hexdigest()])


if __name__ == '__main__':
    with Index(sys.argv[1]) as index:
        render(index.db, Path(sys.argv[2]))
