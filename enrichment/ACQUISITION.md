# Regeneration and acquisition

## Rebuild the supplied snapshot

The offline index reads the complete `evidence/` directory, including its JSON receipts, and five lookup tables shipped with the reader. These are [series](acquire/reference_works.tsv), [NSGU references](acquire/edition_nsgu_works.tsv), [publication pages](acquire/work_pages.tsv), [digital copies](acquire/work_scans.tsv) and [reported works](acquire/reported_works.tsv). Their hashes contribute to the exported input fingerprint. No private cache is required. Run from the parent of `enrichment/` on Python 3.11 or later.

```sh
python3 -m enrichment.acquire.pipeline --db rebuilt.sqlite3 --reports rebuilt-reports --data rebuilt-data --repo .
python3 -m enrichment.coverage --reports rebuilt-reports --output rebuilt-coverage.md
python3 -m enrichment --db rebuilt.sqlite3 entry P109033 > rebuilt-example.md
```

The first command builds the index, checks SQLite integrity, verifies the evidence hashes and tests identifiers, relationships and the text comparisons. It then exports the entries and reports. The `--repo .` option also checks the 39 source files and 19,208 originals in this branch. Omit it if you have the `enrichment/` directory alone. To compare independent builds, compare the inputs, the query results and verification report. SQLite page placement can vary between versions.

The offline index and verification use the standard library. To run the source adapters or the complete test suite, install the [optional dependencies](requirements.txt) in a Python environment first. Some source-specific workflows also use Poppler or other tools described in their notes.

```sh
python3 -m pip install -r enrichment/requirements.txt
python3 -m unittest discover -s enrichment/tests
```

The corpus is the one at [f22104f](https://github.com/caiusdfolkerts/girsu/tree/f22104f3deb148b2a05964afe0cff5b50e683e0d). The root manifest on this branch reflects the updated README and Git ignore rules. The [population receipt](evidence/girsu.json) pins that manifest and the individual corpus files. To reproduce the receipt and anchors separately, run `python3 -m enrichment.acquire.corpus --repo . --output ../anchors --ids ../anchors/ids.txt`. The two `girsu.json*` files should match those in `enrichment/evidence/` when built with the same Python and compression library.

## Run a new acquisition

Use a **working copy** of the directory. Importers write new observations in that copy, and a live catalogue may have changed. Keep the previous release intact for comparison. Store the cache outside the checkout. The command below uses the three main network queues and ends with a local build and verification.

```sh
python3 -m enrichment.acquire.pipeline --cache ../girsu-cache \
    --fetch cdli bdtns ebl --db new.sqlite3 --reports new-reports
```

Select one name to update just that group. The command uses the shipped Girsu population and other authorities as input. For an expanded canonical corpus add `--repo .` with `--fetch cdli` from its checkout. This refreshes the Girsu anchors, reads CDLI pages with their returned cursors, then checks missing numbers directly. It writes complete replacement observations over the original base. The build rejects admissions outside Girsu, missing anchors, an incompatible source manifest or an incomplete CDLI population. Retired IDs retain their old record and any confirmed redirect. Do not copy a successor's holdings to a predecessor. If upstream has changed the schema, handle the changed fields before accepting the next release.

* CDLI uses the catalogue and publication indexes, bounded SPARQL queries, asset facets and targeted page checks. Add `--assets` for the much slower search of the ordered asset index. All concurrent CDLI clients must share the same cache and timestamp lock. The public site's 60-second crawl delay is rounded up to 62 seconds.
* BDTNS reads the Girsu browse and the reverse index across proveniences, then the union of CDLI, ORACC, search and explicit leads. A successful response is committed before the next request. The pipeline gives isolated missed pages one further pass. See `bdtns/outstanding.txt` and `bdtns/unreviewed.tsv` in the cache. Key conflicts and unreviewed editorial notes never become automatic corrections.
* eBL reads the published inventory, Ur III search, AfO Register, traditional references and available media lists before prioritising individual fragment requests. Use `--ebl-limit N` to cap additional individual requests on this run. A search result and a full fragment response provide different evidence. The queue honours the 10-second crawl delay. Individual receipts distinguish HTTP 404 from unattempted or deferred retrievals.
* The pipeline is serial. Do not start a second worker on the same host. It relies on POSIX file locking for a live or replay campaign. To resume, rerun with the same cache, directly after temporary network failures have cleared, or after reviewing changed access requirements. Stop when a server denies access. Start a fresh cache when updating to a new snapshot. Never splice pages from different result sets. Source-specific control files such as `pause-assets`, `pause-pages`, `pause-search` and `stop` allow deliberate pauses.

To extract again without new requests from a populated cache, use the same command with `--replay` in place of `--fetch`. The shipped scoped CDLI observations replace the need for the original raw catalogue exports. Replay operates on the chosen cache, so partial acquisition produces partial evidence. This release covers the CDLI asset-index ranges for Girsu and the eBL Ur III search apart from the individual server errors listed in [the search receipts](evidence/ebl_search.json). Individual eBL responses were targeted. See [the scope of those checks](acquire/ebl.md).

For the distributed layout, write `--reports enrichment/reports --data enrichment/data` to a working copy. Then generate the coverage summary and examples.

```sh
python3 -m enrichment.coverage
mkdir -p enrichment/examples
for pid in P109033 P317343 P317345
do
    python3 -m enrichment --db new.sqlite3 entry "$pid" > "enrichment/examples/$pid.md"
done
```

The report checks all coverage partitions against the canonical population and the publication index against the exported pairs. The offline release test exercises selected real entries whenever the exported manifest is present.

The publication worker fetches an independent CDLI record for DAS after the complete publication index. It checks residual RDF-only identifiers individually, preserving HTTP receipts and any missing endpoints. The verifier compares DAS links from both directions within CDLI. A changed link requires rechecking the two snapshots. Other sources can supply additional references independently.

The [publication index comparison](acquire/cdli_bibliography.tsv) supplements
the 800 CDLI works cited in the catalogue with 253 further descriptions.
For these additions 236 comparisons support equivalence, 17 describe a
part and 5 remain candidates. A further 35 comparisons concern existing
CDLI identifiers. Each comparison pins both descriptions by SHA-256.
`acquire.cdli_bibliography` rechecks the pairs during the comparison
stage and records changes for review. The [review links](acquire/work_reviews.tsv)
identify 42 review–work pairs. The [digital copies](acquire/work_scans.tsv)
table lists checked publication files. When building the index, a matching
citation must still point to the file before a `work_scans` record appears.
The [library update instructions](acquire/bibliography.md#rebuild-and-update)
include the separate MARC imprint fields.

After the principal imports the pipeline checks British Museum components
before reconciling explicit BDTNS links, lettered eBL keys and join partners.
A capped eBL run leaves further partner requests for a later uncapped pass.
The CDLI pass also checks P numbers outside the population, using the
linked-data batches in `linked/targets` and individual checks in `cdli/`.
Replay uses `cdli_targets --offline` if a batch manifest is present.
After a CDLI or BDTNS update the pipeline also rechecks the publication
and object references for [Firth's headband study](acquire/headbands.tsv)
and the [Garcia Ventura thesis](acquire/textiles.md). The verifier compares
calendar expressions with the registered lines and checks their original
text hashes. If an edition changes, inspect the affected passage before
updating its reference.

The final comparisons check accession numbers, documentary and seal
references, then compare measurements using the new evidence line numbers.

With the British Museum RDF extract in `bm/`, the process rechecks
disputed registrations. It also recomputes component links when both
the collection export and CBT I–II extracts are present.
With the five Marburg BDTNS PDFs in `relations/`, it refreshes the
AST concordance after a BDTNS update. Otherwise those separate surveys
retain their supplied snapshots. The main queue downloads neither the
museum archive nor the Marburg PDFs.

The [AfO comparisons](acquire/afo.md), [work authorities](acquire/bibliography.md)
and [registration comparisons](acquire/inventory_review.md) explain
which findings depend on specific editions or objects. The checked
passage tables are inputs to regeneration. No automatic rule assigns
a passage based on a shared title or a similar text.

## Resume long downloads

For a long run, the optional `download` command works on an existing acquisition cache. It expects the scoped current CDLI file, the corpus ID list, the publication and asset index seeds, the CDLI linked-data cache, the eBL inventory and the scoped evidence installed by the main adapters. Use a separate working copy. A site can update intermediate evidence files there. Run from the repository root. The default queue runs to completion. An optional `--until` accepts an ISO timestamp with UTC offset, bounds the entire queue and enables additional eBL lookups after the priority work.

```sh
python3 -m enrichment.acquire.download bdtns --cache "$CACHE" --cdli "$CURRENT" --ids "$IDS"
```

Use `ebl` or `cdli` for the other two queues. The three hosts can progress independently. Each queue holds a file lock inherited by its worker. Do not mix a supervised run with a manual fetch against the same source. Transport failures and interrupted workers resume from the on-disk responses after increasing delays. An access refusal blocks further requests to that provider. An incompatible index is recorded for review and independent endpoints may continue. After investigating a refusal, archive the affected `queue.json` before restarting. No settings are installed on the host machine.

The current stage and any deferred endpoints are in `$CACHE/<site>/queue.json`, with diagnostics in `queue.log`. To stop early, create `stop-queue` in the same folder. Move it aside and repeat the command to resume. A time limit is a checkpoint, not a coverage claim. Complete a cache replay before measuring coverage. The BDTNS queue also writes any outstanding numbers to `outstanding.txt` after the last retry.

The eBL queue checks explicit BDTNS links against the public eBL inventory before and after the main media pass. These are lookup leads. A lettered component can be a separate record. The detail response must attest its own link before that link enters the direct catalogue evidence. The media queue includes direct records outside the Ur III search. Each newly fetched detail is saved as a separate compressed file. Older complete response streams remain readable.

## Source-specific work

The main queue does not rerun every independent museum, edition or historical survey. Their programs and source instructions are linked from [the source guide](SOURCES.md). Run those adapters in the working copy before the final build if taking new snapshots of their sources. For example, after rebuilding the base metadata, derive the standard input for a museum concordance with

```sh
python3 -m enrichment.acquire.current --output ../current.jsonl.gz
python3 -m enrichment.acquire.factgrid --cache ../girsu-cache/factgrid --fetch
python3 -m enrichment.acquire.factgrid_aliases
```

Projecting the archived CDLI exports retains factual metadata and hashes of text structure. The Girsu partitions and source digests supply the independent comparison. The issue register distinguishes agreement after whitespace normalisation, changed numbered lines, missing texts, and duplicate sequences. Repeated formulae are not identity evidence.

Reviewed correspondences are ordinary TSV, JSON Lines or small source-specific tables under `acquire/`. Each has source locators, scope or a stated matching method. Check new candidates against the original before updating these tables. Rebuild `work_links` and rerun `bdtns` with the resulting work links when revising bibliographic mappings. Rebuild the final index after all evidence writers have stopped. The builder checks for mid-build changes. Keep raw source responses, cookies, working transcriptions, PDFs and media outside any distributed archive.
