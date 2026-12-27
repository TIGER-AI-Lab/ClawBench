# Cultural heritage and archival retrieval workflows

This proposed category contains 12 public-portal workflows spanning international museums, national libraries, controlled art-history vocabularies, digitized medieval and early-modern manuscripts (IIIF), OAI-PMH archival harvesting, and open literary repositories. Released V1/V2 corpora and framework code are unchanged.

Each institution exposes the requested machine-readable artifact directly beside plausible near-misses on the same object or catalog view: Linked Art JSON beside RDF/XML, Turtle, or N-Triples; canonical work JSON beside edition lists or author records; IIIF Presentation Manifests beside HTML object viewers or individual canvas/image endpoints; UTF-8 plain-text editions beside EPUB, Kindle, or RDF metadata; and OAI-PMH `GetRecord` Dublin Core XML beside `lido`/`edm` schemas or list verbs.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `bodleian_manuscript_iiif_manifest` | Bodleian Libraries IIIF manifest for `MS. Ind. Inst. Misc. 22` (`e32a277e-...json`) | HTML Digital Bodleian viewer, canvas/annotation endpoints, image `info.json`, other manuscripts |
| `cma_copley_portrait_json` | Cleveland Museum of Art JSON for Copley's *Nathaniel Hurd* (`api/artworks/94979`) | Collection list/search `/api/artworks/`, `/api/creators/`, adjacent IDs, HTML webpage |
| `ecodices_stgall_plan_iiif_manifest` | e-codices IIIF manifest for the *Plan of Saint Gall* (`csg-1092/manifest.json`) | HTML reader `/en/list/one/csg/1092`, TEI XML, other St. Gall codices (`csg-0051`, `csg-0359`) |
| `getty_aat_paintings_json` | Getty AAT Linked Art JSON for *paintings (visual works)* (`aat/300033618.json`) | `.rdf`, `.ttl`, `.nt`, HTML `/page/aat/300033618`, sibling concepts, ULAN/TGN vocabularies |
| `gutenberg_pride_prejudice_txt` | Project Gutenberg eBook `1342` (*Pride and Prejudice*) UTF-8 text (`pg1342.txt`) | `.epub`, `.kf8.images`, `.rdf`, `.html`, `/ebooks/1342` landing page, other eBook IDs |
| `loc_lcsh_art_authority_json` | Library of Congress LCSH JSON for *Art* (`authorities/subjects/sh85007461.json`) | `.rdf`, `.ttl`, `.nt`, `.madsrdf.xml`, `.skos.rdf`, HTML `.html`, other authority IDs |
| `louvre_mona_lisa_json` | Musée du Louvre JSON for *Mona Lisa* (`ark:/53355/cl010062370.json`) | HTML page without `.json`, IIIF manifest, search pages, Venus de Milo / Winged Victory |
| `met_washington_crossing_json` | Met Museum Open Access JSON for *Washington Crossing the Delaware* (`objects/11417`) | Full `/objects` list, `/search`, `/departments`, other Met IDs (`436535`), HTML webpage |
| `openlibrary_pride_prejudice_work_json` | Open Library canonical work JSON for *Pride and Prejudice* (`works/OL66554W.json`) | `.rdf`, `.yml`, HTML work page, `/editions.json`, `/books/OL...M.json`, `/authors/OL21594A.json` |
| `rijksmuseum_misty_sea_oai_dc_xml` | Rijksmuseum OAI-PMH `GetRecord` `oai_dc` XML for Jan Toorop's *Misty Sea* (`200100988`) | `lido`/`edm` prefixes, `ListRecords`/`ListIdentifiers`/`Identify`, other IDs, HTML page |
| `vam_tippoos_tiger_json` | Victoria & Albert Museum API v2 JSON for *Tippoo's Tiger* (`v2/object/O61949`) | `/v2/objects/search`, legacy v1 paths, other object IDs (`O61948`, `O1023`), HTML item page |
| `vatican_codex_vaticanus_iiif_manifest` | Vatican Apostolic Library IIIF manifest for *Codex Vaticanus* (`MSS_Vat.gr.1209/manifest.json`) | HTML viewer `/view/MSS_Vat.gr.1209`, catalog detail page, image API, other manuscripts |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 `eval_schema` URL/method predicate (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally halts transfer once matched and does not assert post-download file parsing.
- **Offline checks:** [`tests/test_cultural_heritage_and_archives_suite.py`](../../tests/test_cultural_heritage_and_archives_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks 21 accepted URL variants, rejects 84 realistic near-miss URLs and wrong HTTP methods, and verifies LF-normalized SHA-256 parity with [`tests/fixtures/cultural_heritage_and_archives_live_captures.json`](../../tests/fixtures/cultural_heritage_and_archives_live_captures.json).
- **Live endpoint verification:** all 12 target URLs were verified twice live against the public institutional portals via HTTP `GET` (returning HTTP `200`/`206` with non-HTML structured payloads, no login wall, no paywall, and no CAPTCHA or anti-bot gate).
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, container-browser CDP UI replay, and human timing studies.

## Running

```bash
uv run clawbench-run test-cases/cultural-heritage-and-archives/louvre_mona_lisa_json --human
```
