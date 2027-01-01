# Materials and metrology retrieval workflows

This proposed category contains 12 public-portal browser workflows across fundamental metrology, SI unit standards, crystallography, interatomic potentials, thermochemistry, optical constants, DFT pseudopotentials, nuclear data, and molecular spectroscopy. Released V1/V2 corpora and framework code are unchanged.

Each portal places the requested export next to plausible near-misses on the same entry or download view: superseded and retracted interatomic potentials beside the current LAMMPS file, crystalline alumina polymorphs beside alpha-corundum, efficiency and PBEsol pseudopotentials beside PBE precision protocols, archived CODATA editions beside the 2022 table, or neighboring isotopologues and documentation files beside the requested spectral catalog.

| Workflow | Target artifact | Key near-misses excluded |
|---|---|---|
| `bipm_si_brochure_9th_en_pdf` | BIPM 9th edition English SI Brochure (`SI-Brochure-9-EN.pdf`) | French (`-FR`), bilingual (`SI-Brochure-9.pdf`), concise summary, Appendix 3, SI FAQs, 8th/older editions |
| `cod_silicon_diamond_cif` | Crystallography Open Database `9008566` diamond-cubic Silicon current CIF (`9008566.cif`) | Archived SVN revisions (`9008566.cif@...`), JSmol preview path (`cif/9/00/85/9008566.cif`), HTML card, neighboring COD entries |
| `hitran_co2_main_partition_sum_txt` | HITRAN `12C16O2` (`626`, global ID `7`) TIPS partition-sum table (`q7.txt`) | Global `molparam.txt`, H2O `q1.txt`, minor CO2 isotopologues (`q8.txt`, `q9.txt`, `q10.txt`) |
| `iaea_livechart_co60_ground_state_csv` | IAEA LiveChart Cobalt-60 (`60Co`) ground-state nuclear properties CSV | Decay radiations (`decay_rads`), excited levels (`levels`), gammas (`gammas`), `59Co`, `60Ni`, full-chart `all` |
| `jpl_spec_carbon_monoxide_cat` | NASA JPL Molecular Spectroscopy Catalog Carbon Monoxide `CO` (`28001`) line list (`c028001.cat`) | PDF/TeX docs (`doc/d028001.pdf`, `doc/d028001.cat`), `13CO` (`c029001.cat`), `C18O` (`c030001.cat`), `HC-13-N` (`c028002.cat`) |
| `materialscloud_sssp_130_pbe_precision_json` | Materials Cloud Archive (`rcyfm-68h65`) SSSP v1.3.0 PBE Precision metadata JSON | Efficiency JSON, PBEsol JSON, `.tar.gz` bundles, older releases (`1.2.1`, `1.1.2`, `1.0`), inline preview route |
| `nist_codata_2022_constants_ascii` | NIST CODATA 2022 complete Fundamental Physical Constants ASCII table (`allascii.txt`) | Archived 2018/2014/2010 tables (`ArchiveASCII/allascii_2018.txt`), wall chart / wallet card PDFs, HTML listings |
| `nist_ipr_mendelev_fe2_eam_fs` | NIST IPR Mendelev et al. (2003) `Fe-2` active LAMMPS `eam/fs` potential (`3/Fe_2.eam.fs`) | Superseded v1 (`1/Fe_2.eam.fs`), retracted plain `.eam` (`2/Fe_2.eam`), OpenKIM page, `Fe-4`/`Fe-5` entries |
| `nist_janaf_alpha_alumina_txt` | NIST-JANAF crystalline alpha-alumina `Al2O3(cr)` (`Al-096.txt`) tab-delimited table | HTML view (`Al-096.html`), Delta/Gamma/Kappa polymorphs (`Al-097..099.txt`), liquid (`Al-100.txt`), gas species (`Al-095.txt`) |
| `pseudodojo_copper_pbe_standard_psp8` | PseudoDojo `nc-sr-04` PBE standard Copper ABINIT pseudopotential (`Cu.psp8.gz`) | Stringent accuracy, PBEsol/LDA (`pw`), full-relativistic (`nc-fr-04`), UPF/HTML formats, full `.tgz` bundle, `Ni`/`Zn` |
| `qe_pslibrary_si_pbe_paw_upf` | Quantum ESPRESSO PSlibrary 1.0.0 Silicon scalar-relativistic PBE PAW (`Si.pbe-n-kjpaw_psl.1.0.0.UPF`) | Ultrasoft (`rrkjus`), `nl` variant, PBEsol, full-relativistic (`rel-pbe`), legacy `psl.0.1` |
| `refractiveindex_fused_silica_malitson_yml` | RefractiveIndex.INFO fused silica `SiO2` Malitson (1965) raw YAML (`Malitson.yml`) | Tabulated CSV (`data_csv.php`), TXT (`data_txt.php`), dispersion expressions (`data_expressions.php`), other SiO2 datasets |

## Validation and scope boundaries

- **Evaluated outcome:** initiation of the qualifying HTTP `GET` request intercepted by ClawBench's Stage-1 CDP `Fetch.requestPaused` handler (`runtime-server/server.py`). As with other request-initiation suites, interception intentionally fails the network transfer once matched and does not assert post-download file extraction.
- **Offline checks:** [`tests/test_materials_and_metrology_suite.py`](../../tests/test_materials_and_metrology_suite.py) validates all 12 `task.json` files against [`test-cases/task.schema.json`](../task.schema.json), checks 20 accepted URL variants, rejects 88 near-miss URLs and wrong HTTP methods, and verifies task SHA-256 parity and recorded live HTTP metadata against [`tests/fixtures/materials_and_metrology_live_captures.json`](../../tests/fixtures/materials_and_metrology_live_captures.json).
- **Live portal verification:** every public entry page and exact download target URL was verified twice over live HTTPS, confirming HTTP 200 status, presence of the UI download link/path on the public portal page, non-empty authentic payload bytes, and identical payload SHA-256 digests across repeated fetches (24/24 live checks passed).
- **Not covered here:** paid-model agent rollouts, Stage-2 LLM judging, and human timing studies. All 12 portals are public, require no login or payment credentials, and presented no CAPTCHA or anti-bot gate during validation.

## Running

```bash
uv run clawbench-run test-cases/materials-and-metrology/nist_codata_2022_constants_ascii --human
```
