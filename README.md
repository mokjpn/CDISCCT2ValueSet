# SDTM Terminology for JASPEHR Questionnaire (Blaze)

- [English](#english)
- [日本語](#日本語)

## English

This project converts CDISC SDTM Controlled Terminology into questionnaire-oriented FHIR resources for Blaze.

Design goals:
- `Questionnaire.item.answerValueSet` can drive automatic answer options.
- `QuestionnaireResponse.item.answer.valueCoding.code` can store `CDISC Submission Value`.

### 1. Get Source Data

Download SDTM terminology from NCI EVS:
- Source: <https://evs.nci.nih.gov/ftp1/CDISC/SDTM/>
- File: `SDTM Terminology.txt` (tab-separated)

Place `SDTM Terminology.txt` in the project root.

### 2. Mapping (Questionnaire-Oriented)

One codelist becomes one `CodeSystem` + one `ValueSet`.

- `CodeSystem.concept.code` <- `CDISC Submission Value`
- `CodeSystem.concept.display` <- `CDISC Synonym(s)` (fallback: `CDISC Submission Value`)
- `CodeSystem.concept.definition` <- `CDISC Definition`
- `concept.property(code=ncit-code).valueCoding.code` <- `Code` (NCI code)
- `concept.property(code=cdisc-synonyms).valueString` <- `CDISC Synonym(s)`
- `concept.property(code=nci-preferred-term).valueString` <- `NCI Preferred Term`

### 3. Generate Resources (CSV/TSV auto-detected)

```bash
python3 scripts/csv_to_fhir_codesystem.py \
  "SDTM Terminology.txt" \
  output/questionnaire
```

Generated files:
- `output/questionnaire/codesystems/*.json`
- `output/questionnaire/valuesets/*.json`
- `output/questionnaire/index.json`
- `output/questionnaire/bundle-transaction.json`

`index.json` contains `codelist_submission_value -> valueset_url` mapping.

### 4. Start Blaze

```bash
docker compose -f docker-compose.blaze.yml up -d
```

Base URL: `http://localhost:8081/fhir`

### 5. Upload to Blaze

Bulk upload all generated resources:

```bash
curl -X POST \
  "http://localhost:8081/fhir" \
  -H "Content-Type: application/fhir+json" \
  --data-binary @output/questionnaire/bundle-transaction.json
```

### 6. JASPEHR Questionnaire Example

```json
{
  "resourceType": "Questionnaire",
  "id": "demo-cvfars",
  "status": "active",
  "item": [
    {
      "linkId": "cvfars",
      "text": "Cardiovascular Findings About Results",
      "type": "choice",
      "answerValueSet": "http://example.org/fhir/ValueSet/sdtm-vs-cvfars-2f120689"
    }
  ]
}
```

Expand the ValueSet:

```bash
curl -G "http://localhost:8081/fhir/ValueSet/$expand" \
  --data-urlencode "url=http://example.org/fhir/ValueSet/sdtm-vs-cvfars-2f120689"
```

Expected behavior:
- `contains.code` = `CDISC Submission Value`
- `contains.display` = `CDISC Synonym(s)` (or fallback)

### 7. QuestionnaireResponse Example

```json
{
  "resourceType": "QuestionnaireResponse",
  "status": "completed",
  "item": [
    {
      "linkId": "cvfars",
      "answer": [
        {
          "valueCoding": {
            "system": "http://example.org/fhir/CodeSystem/sdtm-cs-cvfars-2f120689",
            "code": "ISCHEMIC STROKE",
            "display": "Ischemic Stroke"
          }
        }
      ]
    }
  ]
}
```

## 日本語

このプロジェクトは、CDISC SDTM Controlled Terminology を Blaze 向けの Questionnaire 利用形に変換します。

目的:
- `Questionnaire.item.answerValueSet` で回答候補を自動生成
- `QuestionnaireResponse.item.answer.valueCoding.code` に `CDISC Submission Value` を格納

### 1. 辞書データ取得

NCI EVS から辞書を取得してください。
- 配布元: <https://evs.nci.nih.gov/ftp1/CDISC/SDTM/>
- ファイル: `SDTM Terminology.txt`（タブ区切り）

`SDTM Terminology.txt` をプロジェクト直下に配置します。

### 2. 変換仕様（Questionnaire向け）

1 codelist を 1 `CodeSystem` + 1 `ValueSet` として生成します。

- `CodeSystem.concept.code` <- `CDISC Submission Value`
- `CodeSystem.concept.display` <- `CDISC Synonym(s)`（空欄時は `CDISC Submission Value`）
- `CodeSystem.concept.definition` <- `CDISC Definition`
- `concept.property(code=ncit-code).valueCoding.code` <- `Code`（NCI code）
- `concept.property(code=cdisc-synonyms).valueString` <- `CDISC Synonym(s)`
- `concept.property(code=nci-preferred-term).valueString` <- `NCI Preferred Term`

### 3. 変換実行（CSV/TSV自動判定）

```bash
python3 scripts/csv_to_fhir_codesystem.py \
  "SDTM Terminology.txt" \
  output/questionnaire
```

生成物:
- `output/questionnaire/codesystems/*.json`
- `output/questionnaire/valuesets/*.json`
- `output/questionnaire/index.json`
- `output/questionnaire/bundle-transaction.json`

`index.json` に `codelist_submission_value -> valueset_url` の対応が出力されます。

### 4. Blaze 起動

```bash
docker compose -f docker-compose.blaze.yml up -d
```

URL: `http://localhost:8081/fhir`

### 5. Blaze への登録

全件一括登録:

```bash
curl -X POST \
  "http://localhost:8081/fhir" \
  -H "Content-Type: application/fhir+json" \
  --data-binary @output/questionnaire/bundle-transaction.json
```

### 6. JASPEHR Questionnaire 利用例

```json
{
  "resourceType": "Questionnaire",
  "id": "demo-cvfars",
  "status": "active",
  "item": [
    {
      "linkId": "cvfars",
      "text": "Cardiovascular Findings About Results",
      "type": "choice",
      "answerValueSet": "http://example.org/fhir/ValueSet/sdtm-vs-cvfars-2f120689"
    }
  ]
}
```

展開確認:

```bash
curl -G "http://localhost:8081/fhir/ValueSet/$expand" \
  --data-urlencode "url=http://example.org/fhir/ValueSet/sdtm-vs-cvfars-2f120689"
```

期待される挙動:
- `contains.code` は `CDISC Submission Value`
- `contains.display` は `CDISC Synonym(s)`（空欄時フォールバックあり）

### 7. QuestionnaireResponse 例

```json
{
  "resourceType": "QuestionnaireResponse",
  "status": "completed",
  "item": [
    {
      "linkId": "cvfars",
      "answer": [
        {
          "valueCoding": {
            "system": "http://example.org/fhir/CodeSystem/sdtm-cs-cvfars-2f120689",
            "code": "ISCHEMIC STROKE",
            "display": "Ischemic Stroke"
          }
        }
      ]
    }
  ]
}
```
