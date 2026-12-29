# British Museum references in Aula Orientalis

Two further publisher PDFs were inspected on 27 December 2026. They add 102 in-scope tablet records to the [earlier article checks](aula_orientalis.md). The article texts and figures remain with their authors and publisher. The data contain bibliographic, object and source-location facts only.

## Manuel Molina, Neo-Sumerian Letter-Orders in the British Museum. I

[AuOr 17–18, 1999–2000, pp. 215–228](https://www.ub.edu/ipoa/aula-orientalis/au-or-1999-2000-17-18/), BDTNS B000857, CDLI 51936. The [checked table](aula_orientalis_letters.tsv) records British Museum numbers, first and subsequent edition references, seal indications and date labels. Of the 97 entries on [p. 216](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19992000AuOr2Molina.pdf#page=2) and [p. 217](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19992000AuOr2Molina.pdf#page=3), 96 have matching corpus inventories. BM 16056 (no. 3) is outside the selection. A further five of the seventeen numbers in [p. 215 n. 1](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19992000AuOr2Molina.pdf#page=1) match. Each of the 101 records requires the exact inventory, unique in the corpus, and an existing matching publication ID, reference and citation link. The 39 in-scope numbered editions also account for every CDLI citation of 51936 in the selection.

The 107 references to other publications are indirect evidence, attributed with `cited_by`, `cited_at` and `citation_url`. LEM is Michalowski’s *Letters from Early Mesopotamia* (WAW 3). The table distinguishes the volume’s item numbers from page references such as the nine CBT 2 cross-references. Fourteen rows carry a positive seal label and nine give a date or partial date. Dashes do not establish an absence of seals or dates.

**Scan limitation.** The publisher’s PDF contains ten leaves. Printed p. 219 appears twice on leaves 5 and 6. Page 220 begins on leaf 7 and [p. 223](https://www.ub.edu/ipoa/wp-content/uploads/2021/09/19992000AuOr2Molina.pdf#page=10) ends the file. The 21 in-scope copies on pp. 218–223 were checked visually. Each links to both faces. The scale indication on p. 215 has been recorded without estimating physical dimensions from the digital scan. Nos. 23–40 are checked against the catalogue on p. 217. CDLI supplies their later page locators, but the missing printed copies on pp. 224–228 were not checked. Those 18 entries have no drawing link here. The full range is supported by the printed citation on p. 215, the journal contents and the pagination visible in the [indexed author copy](https://www.academia.edu/10126718/).

## Miguel Civil, “Watering by Foot”: GEN 36-37 and Parallels

[AuOr 39/1, 2021, p. 66 n. 10](https://www.ub.edu/ipoa/wp-content/uploads/2021/12/20211AuOrCivilOct19F.pdf#page=4), BDTNS B007553. Civil refers to ASJ 17 p. 229. CDLI has a single in-scope entry for that page of Maekawa’s article, P102623, no. 118, and [BDTNS 038104](https://bdtns.cesga.es/catalogo_directo_new.php?numBDTS=038104) independently cites the note. Civil gives no item or tablet line number. The publisher PDF runs from p. 63 to p. 71, the [contents listing](https://www.ub.edu/ipoa/aula-orientalis/au-or-2021-391/) gives pp. 63–72 and the BDTNS work record lists only the opening page.

## Reproduction

From the checkout root, run

```sh
python3 -m enrichment.acquire.aula_orientalis_bm
python3 -m unittest enrichment.tests.test_aula_orientalis_bm
```

Optional `--scans DIRECTORY` verifies the two local files against their SHA-256 values before rebuilding from the checked locators.

| Publisher PDF | SHA-256 |
| --- | --- |
| `19992000AuOr2Molina.pdf` | `1a4f6294a216aa7ae3fc3b0a10f54953a4922e3c063ed5e0354531ee254af60e` |
| `20211AuOrCivilOct19F.pdf` | `159434fded2718ef03b23dcc8f7bc2034e2c907d2063a18edf576e170db80376` |
