# Digital resources

The `resources` list in a catalogue entry indexes source images, drawings,
models, editions, scans and other digital material. Each item cites the
evidence rows that support it. Use `Catalogue.resources(P)` for the individual
observations and their full metadata.

An image can have its own object identification. When its credit URL
points to a museum identifier on the same record, the image inherits
any uncertainty or component scope attached to that identifier. Other
images have their own credits and can remain usable independently.
On joined records the `component` field identifies the part named by
the source. A disputed owner credit retains its original wording and
`credit_status="candidate"`. The [BDTNS checks](acquire/bdtns.md)
explain how the named component and the owner credit are compared.

The `kind` describes the material. The `access` field describes the link.
For example, BDTNS can cite a photograph on a museum record, in a search
result or as an individual file. The link alone gives no assurance of
availability. A malformed address appears as `url_literal` with
`access="invalid"`. The effective `status` and `scope` qualify each association.

The list combines claims only when their displayed fields agree, including
the exact URL, credits, rights, status and scope. The sorted `evidence` list
identifies every supporting row. Distinct views, passages, plates and
versions can share a URL. General catalogue links already carried by an
identifier with the same evidence, status and scope, and routine CDLI
self-references, are available in the underlying records. An external
record with its own credit or rights notice keeps a separate entry.

The `faces` list uses explicit source descriptions. A compound description
can identify several faces of a single image. The original wording remains
in `face_label` or `scope`. Partial views retain their qualifiers. A file
suffix or image number alone supplies no face assignment.
If the Pushkin catalogue uses one file under two different surface
tabs, both tab labels survive with `face_status="candidate"` and
`face_label` instead of an inferred list of surfaces.
The label “envelope” or “detail” identifies the subject or scale of a view.
It survives in `face_label` without creating a `faces` list. In the photo
coverage tables, `view_label` counts all supplied view labels and `face`
counts just those that name a surface or particular edge.

An eBL media item can supply an original and a smaller `display_url`.
The gallery, legacy photo endpoint and separately indexed preview have
their own entries. A Pushkin photograph can have `alternate_lighting`
links for the same view. A Yale photograph can have an `ink_detail_url`
for a crop from the same canvas. An AST glossary link opens at the first page in
`pdf_pages`. Each further annotated leaf in that list is searchable as a
`glossary_page` through the `resource_url` field. Intervening pages have no
implied association. For RT 19, `archive_reader` opens the resource’s own
leaf. On P128383 the French translation starts one leaf after the formula.
These addresses locate evidence and cannot select a tablet by themselves.
A historical CDLI ATF link locates a bulk file, with line and
byte offsets identifying the record.

Attribution strings remain intact in `credits`. Retain the accompanying
rights notices, source links and any separate museum credit. The museum
notice and the photographer’s attribution can give different terms.
On P206574 the image credit names CC BY NC 4.0 and eBL's museum terms
name CC BY-NC-SA 4.0. CDLI assets can cite `collection_notices` from
the corresponding catalogue snapshot. These identify the collection and
its terms separately from the file's credit and terms. For instance, P100876
includes the Ashmolean notice concerning images. A collection licence
or a public-domain statement about the original object alone does not
establish that a particular photograph is covered.
Consult the source for reuse conditions.
