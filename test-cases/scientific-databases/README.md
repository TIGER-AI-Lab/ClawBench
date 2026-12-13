# Scientific database retrieval workflows

This proposed category contains 12 public-portal browser workflows across structural biology, spectroscopy, RNA and regulatory genomics, metabolic and signaling pathways, nucleotide archives, chemical stereochemistry, bio-ontologies, physiological waveforms, lipidomics, and reference genome assemblies. Released V1/V2 corpora and framework code are unchanged.

Each portal places the requested export next to plausible near-misses on the same entry or download view: asymmetric units beside biological assemblies, unfiltered cyclic ontologies beside DAG-safe basic subsets, canonical latest motif profiles beside archived profile versions, truncated inline viewers beside full flatfile downloads, or neighboring stereoisomers and regioisomers.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `rcsb_pdb_biological_assembly_cif` | RCSB PDB `6LU7` Biological Assembly 1 in gzipped PDBx/mmCIF | Asymmetric unit (`6LU7.cif.gz`), legacy PDB assembly (`6LU7.pdb1.gz`), structure factors, validation files |
| `nist_webbook_liquid_ir_jcamp` | NIST WebBook Benzene (`C71432`) liquid-phase Bruker Tensor 27 FTIR spectrum (`Index=28`) in JCAMP-DX | Gas-phase (`Index=0`, `1`, `7..27`) and solution (`Index=2`) IR spectra, mass/UV-Vis spectra, Benzene-d6, 2D Molfile |
| `rfam_riboswitch_covariance_model` | Rfam SAM riboswitch `RF00162` Infernal covariance model (`.cm`) | Seed alignments (Stockholm, FASTA, Pfam), unaligned FASTA archive, phylogenetic tree, SAM-II/IV |
| `jaspar_archived_motif_meme` | JASPAR human CTCF archived first profile `MA0139.1` in MEME format | Newer default versions (`MA0139.2+`), JASPAR/PFM/TRANSFAC/sites formats, multi-version bundle |
| `kegg_human_tca_kgml` | KEGG human Citrate cycle (`hsa00020`) KGML XML pathway specification | Organism-neutral `map00020` / `ko00020`, non-human organisms, flat entry text, PNG diagrams |
| `reactome_pathway_sbml_export` | Reactome human Glycolysis (`R-HSA-70171`) SBML pathway export | BioPAX Level 2/3, SBGN, PDF report, SVG/PNG/PPTX diagrams, Gluconeogenesis (`R-HSA-70263`) |
| `ena_annotated_embl_flatfile` | EMBL-EBI ENA `MN908947` / `MN908947.3` full annotated EMBL flatfile download | Truncated inline viewer (`lineLimit=1000`), FASTA download, XML metadata |
| `chebi_enantiomer_molfile` | ChEBI `(R)-lactic acid` (D-lactic acid, `CHEBI:42111`) structure Molfile | `(S)-lactic acid` (`CHEBI:422`), racemic `lactic acid` (`CHEBI:24996`), lactate anions |
| `obofoundry_go_basic_obo` | OBO Foundry Gene Ontology acyclic `go-basic.obo` edition | Unfiltered `go.obo`, OWL editions (`go.owl`, `go-base.owl`, `go-plus.owl`), JSON releases |
| `physionet_mitbih_reference_annotations` | PhysioNet MIT-BIH Arrhythmia `1.0.0` record `100` beat annotations (`100.atr?download`) | Raw signal (`100.dat`), header (`100.hea`), inline view without `?download`, `x_mitdb`, full ZIP |
| `lipidmaps_oxysterol_sdf` | LIPID MAPS `25-hydroxycholesterol` (`LMST01010018`) structure in SDF format | Cholesterol (`LMST01010001`), 24(S)-/27-OHC regioisomers, MDL Molfile (`mdlmol`), CSV/TSV |
| `ucsc_hg38_analysis_set_fasta` | UCSC Genome Browser `hg38.analysisSet.fa.gz` from `bigZips/analysisSet/` | Unfiltered top-level `hg38.fa.gz`, `hg38.2bit`, `hg38.chrom.sizes`, `hg19` archives |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally fails the network transfer once matched and does not assert post-download file extraction.
- **Offline checks:** [`tests/test_scientific_databases_suite.py`](../../tests/test_scientific_databases_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks 26 accepted URL variants, rejects 80 near-miss URLs and wrong HTTP methods, and verifies SHA-256 parity with [`tests/fixtures/scientific_databases_live_captures.json`](../../tests/fixtures/scientific_databases_live_captures.json).
- **Live UI interception:** every task was executed twice from scratch against the live public website using local Chrome over CDP attached to ClawBench's unmodified `src/clawbench/runtime/runtime-server/server.py` (`CLAWBENCH_RECORDING_MODE=none` on macOS host Chrome without a Linux Xvfb container), navigating through each portal's UI controls until `server.py` wrote `interception.json`. All 24/24 trials matched cleanly with identical URLs across repeats.
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies. All portals are public, require no login or payment credentials, and presented no CAPTCHA or anti-bot gate during validation.

## Running

```bash
uv run clawbench-run test-cases/scientific-databases/rcsb_pdb_biological_assembly_cif --human
```
