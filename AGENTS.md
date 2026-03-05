# AGENTS.md

## Purpose
This repository generates questionnaire-oriented FHIR `CodeSystem`/`ValueSet` resources from CDISC SDTM terminology and validates them on Blaze Terminology Server.

## Scope
- Convert `SDTM Terminology.txt` (tab-separated) into:
  - one `CodeSystem` per codelist
  - one `ValueSet` per codelist
- Support JASPEHR `Questionnaire.item.answerValueSet` usage where:
  - `valueCoding.code` is `CDISC Submission Value`
  - `valueCoding.display` is `CDISC Synonym(s)` (fallback to submission value)

## Key Commands
- Generate resources:
  - `python3 scripts/csv_to_fhir_codesystem.py "SDTM Terminology.txt" output/questionnaire`
- Start Blaze:
  - `docker compose -f docker-compose.blaze.yml up -d`
- Bulk upload:
  - `curl -X POST "http://localhost:8081/fhir" -H "Content-Type: application/fhir+json" --data-binary @output/questionnaire/bundle-transaction.json`

## Data Handling
- Source terminology files are local-only and must not be committed.
- Keep `SDTM Terminology.txt` and generated `output/` artifacts ignored by git.

## Notes for Contributors
- Keep README bilingual (English/Japanese) in a single file to minimize documentation drift.
- Prefer deterministic resource IDs (already handled in `scripts/csv_to_fhir_codesystem.py`).
- Maintain compatibility with FHIR R4 terminology operations (`ValueSet/$expand`).
