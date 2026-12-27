# Medical Device Safety and Regulatory Surveillance

These 12 read-only workflows cover US, Canadian and UK device records. They test choices that matter when assembling a regulatory file. A US product code identifies a device type, a DI identifies a specific marketed configuration, and a post-approval requirement identifies a study within an application. A Canadian recall type and an FDA device class describe different things.

As in [scientific-databases](../scientific-databases/README.md), each directory name identifies a standalone task. No released suite, runner or schema changes are needed. The agent sees the instruction. The following links are for reviewers.

| Official starting page | Expected GET and evidence | Examples to exclude |
|---|---|---|
| [`fda_alaris_recall`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfres/res.cfm?start_search=1&event_id=75353) | [Alaris PC recall Z-1520-2017, Class 2, terminated 24 April 2020](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfres/res.cfm?id=150118) | Earlier Model 8000 action or event list |
| [`fda_dexcom_510k_summary`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/pmn.cfm?id=K213919) | [Dexcom G7 K213919, 7 December 2022, substantial equivalence](https://www.accessdata.fda.gov/cdrh_docs/pdf21/K213919.pdf) | FDA review PDF instead of the Summary link |
| [`fda_watchman_pma_order`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma.cfm?ID=P130013) | [WATCHMAN P130013 original approval order, 13 March 2015](https://www.accessdata.fda.gov/cdrh_docs/pdf13/P130013A.pdf) | Labeling, supplement or safety and effectiveness summary |
| [`fda_oximeter_classification`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpcd/classification.cfm?start_search=1&devicename=oximeter) | [Oximeter DQA, class 2, 21 CFR 870.2700](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpcd/classification.cfm?id=DQA) | Ear, fetal, OTC and reprocessed oximeters |
| [`accessgudid_micra_json`](https://accessgudid.nlm.nih.gov/devices/00643169711761) | [Medtronic Micra primary DI 00643169711761, MC1VR01US, JSON](https://accessgudid.nlm.nih.gov/devices/00643169711761.json) | HTML display, XML or truncated DI |
| [`fda_watchman_option_pas`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma_pas.cfm?tid=843304) | [WATCHMAN FLX Pro OPTION PAS, P130013 S074/PAS001](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpma/pma_pas.cfm?t_id=843304&c_id=8404) | NOAC Alone under the same supplement |
| [`fda_excor_hde_probable_benefit`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfhde/hde.cfm?id=h100004) | [Berlin Heart EXCOR H100004 safety and probable benefit summary](https://www.accessdata.fda.gov/cdrh_docs/pdf10/H100004B.pdf) | Order or labeling for the same HDE |
| [`canada_trilogy_flow_sensor`](https://recalls-rappels.canada.ca/en/search/site?search_api_fulltext=Trilogy) | [Health Canada RA-73573, Type II, CA2200X12B and CA2110X12B](https://recalls-rappels.canada.ca/en/alert-recall/philips-respironics-trilogy-ev300-and-evo-ventilator) | Other Trilogy notices involving the same model family |
| [`mhra_insight_key_lock`](https://www.gov.uk/drug-device-alerts/accu-chek-insight-insulin-pump-system-risk-of-over-or-under-infusion-of-insulin) | [MHRA MDA/2016/016, Insight Key Lock and Quick Bolus](https://assets.publishing.service.gov.uk/media/57c6ecaae5274a34de000002/MDA-2016-016.pdf) | Other alerts or the HTML notice |
| [`fda_apple_ecg_de_novo`](https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfpmn/denovo.cfm?id=DEN180044) | [Apple ECG App DEN180044 classification order, QDA, 21 CFR 870.2345](https://www.accessdata.fda.gov/cdrh_docs/pdf18/DEN180044.pdf) | Review memorandum or irregular rhythm feature |
| [`mhra_philips_foam_natpsa`](https://www.gov.uk/drug-device-alerts/national-patient-safety-alert-philips-ventilator-cpap-and-bipap-devices-potential-for-patient-harm-due-to-inhalation-of-particles-and-volatile-organic-compounds-natpsa-slash-2021-slash-005-slash-mhra) | [MHRA NatPSA/2021/005/MHRA, particles and volatile organic compounds](https://assets.publishing.service.gov.uk/media/60d33fd58fa8f57ced82c703/Philips_Foam_NatPSA.pdf) | Manufacturer notice or HTML alert |
| [`fda_resmed_magnet_communication`](https://www.fda.gov/medical-devices/safety-communications/2024-safety-communications) | [FDA ResMed magnet communication, 18 January 2024](https://www.fda.gov/medical-devices/safety-communications/certain-resmed-ltd-masks-bipap-cpap-machines-recalled-due-safety-issue-magnets-may-affect-certain) | Firm announcement or recall page |

## What a match means

The [runtime](../../src/clawbench/runtime/runtime-server/server.py) stops the matching GET before delivery. The task ends when the browser requests the specific record or export. A match cannot establish that the agent read the response, saved a file, understood a risk or independently verified every fact. The reference facts support manual source review. No free-text answer, clinical decision or adverse-event causality assessment is scored. Full benchmark scoring also has a [judge stage](../../eval/scoring.md).

The [cases](../../tests/fixtures/medical_device_safety_cases.json) give the starting page, accepted requests, excluded requests and record identifiers. Compare the official response with the facts outside interception mode. For AccessGUDID, check the primary identifier as a string. For the Philips alert, the published link redirects to the updated PDF. Both URLs identify the same document. The FDA classification search also resolves DQA to numeric record 221. Matchers deliberately restrict query parameters to observed variants to exclude ambiguous identifiers. Future URL changes may require rechecking these links.

## Reproduction

From the repository root, run the [offline checks](../../tests/test_medical_device_safety_suite.py) and then a human session for each directory. A running Docker or Podman engine is needed for the second command. In each session, use the instruction to find the target and confirm the intercepted URL. Record elapsed time separately.

```bash
uv run --frozen pytest tests/test_medical_device_safety_suite.py
for task in test-cases/medical-device-safety/*/; do
  uv run --frozen clawbench-run "$task" --human --no-judge --no-upload
done
```

The [capture fixture](../../tests/fixtures/medical_device_safety_live_captures.json) summarizes two automated Chromium runs per task using the stock runtime server's CDP handler. Each run began on the official starting page above, selected an existing link by its destination and clicked it. This verifies the last navigation and interceptor, with no claim about unaided discovery or human completion time. The task hashes use LF line endings. Refresh captures after changing an instruction or matcher.
