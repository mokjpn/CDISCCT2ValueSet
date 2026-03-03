#!/usr/bin/env python3
"""Generate questionnaire-oriented FHIR CodeSystem/ValueSet resources from SDTM terminology."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
from pathlib import Path


def detect_delimiter(path: Path) -> str:
    sample = path.read_text(encoding="utf-8-sig", errors="replace")[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        return dialect.delimiter
    except csv.Error:
        if path.suffix.lower() in {".txt", ".tsv"}:
            return "\t"
        return ","


def normalize_token(text: str, max_len: int = 48) -> str:
    token = re.sub(r"[^A-Za-z0-9]+", "-", text.strip()).strip("-").lower()
    if not token:
        token = "item"
    if len(token) > max_len:
        token = token[:max_len].rstrip("-")
    return token


def resource_id(prefix: str, submission_value: str, nci_code: str) -> str:
    # Keep IDs deterministic and readable while avoiding collisions.
    base = normalize_token(submission_value, max_len=38)
    short_hash = hashlib.sha1(f"{submission_value}|{nci_code}".encode("utf-8")).hexdigest()[:8]
    return f"{prefix}-{base}-{short_hash}"


def make_codesystem(
    now: str,
    base_url: str,
    version: str,
    root_row: dict[str, str],
    child_rows: list[dict[str, str]],
) -> tuple[dict, dict]:
    root_submission = root_row["CDISC Submission Value"].strip()
    root_nci = root_row["Code"].strip()
    root_name = root_row["Codelist Name"].strip()
    cs_id = resource_id("sdtm-cs", root_submission, root_nci)
    vs_id = resource_id("sdtm-vs", root_submission, root_nci)
    cs_url = f"{base_url}/CodeSystem/{cs_id}"
    vs_url = f"{base_url}/ValueSet/{vs_id}"

    concept_by_code: dict[str, dict] = {}
    duplicate_codes = 0
    for row in child_rows:
        submission = row["CDISC Submission Value"].strip()
        if not submission:
            continue
        synonym = row["CDISC Synonym(s)"].strip()
        display = synonym if synonym else submission
        concept = {
            "code": submission,
            "display": display,
            "definition": row["CDISC Definition"].strip(),
            "property": [
                {
                    "code": "ncit-code",
                    "valueCoding": {"system": "http://ncit.nci.nih.gov", "code": row["Code"].strip()},
                },
                {"code": "cdisc-synonyms", "valueString": synonym},
                {"code": "nci-preferred-term", "valueString": row["NCI Preferred Term"].strip()},
                {"code": "codelist-submission-value", "valueString": root_submission},
                {"code": "codelist-ncit-code", "valueCode": root_nci},
            ],
        }
        if submission in concept_by_code:
            duplicate_codes += 1
            continue
        concept_by_code[submission] = concept

    codesystem = {
        "resourceType": "CodeSystem",
        "id": cs_id,
        "url": cs_url,
        "version": version,
        "name": re.sub(r"[^A-Za-z0-9]", "", f"SDTM{root_submission}")[:255] or f"SDTM{root_nci}",
        "title": f"CDISC SDTM Codelist {root_submission}",
        "status": "active",
        "experimental": True,
        "date": now,
        "publisher": "Local Experiment",
        "description": f"Questionnaire-oriented codelist for {root_submission} ({root_name}).",
        "caseSensitive": True,
        "content": "complete",
        "property": [
            {
                "code": "ncit-code",
                "uri": "http://example.org/fhir/CodeSystem/property/ncit-code",
                "description": "NCI Thesaurus code.",
                "type": "Coding",
            },
            {
                "code": "cdisc-synonyms",
                "uri": "http://example.org/fhir/CodeSystem/property/cdisc-synonyms",
                "description": "CDISC Synonym(s).",
                "type": "string",
            },
            {
                "code": "nci-preferred-term",
                "uri": "http://example.org/fhir/CodeSystem/property/nci-preferred-term",
                "description": "NCI Preferred Term.",
                "type": "string",
            },
            {
                "code": "codelist-submission-value",
                "uri": "https://www.cdisc.org/standards/terminology/controlled-terminology",
                "description": "Parent codelist CDISC Submission Value.",
                "type": "string",
            },
            {
                "code": "codelist-ncit-code",
                "uri": "http://example.org/fhir/CodeSystem/property/codelist-ncit-code",
                "description": "Parent codelist NCI code.",
                "type": "code",
            },
        ],
        "concept": list(concept_by_code.values()),
    }

    valueset = {
        "resourceType": "ValueSet",
        "id": vs_id,
        "url": vs_url,
        "version": version,
        "name": re.sub(r"[^A-Za-z0-9]", "", f"SDTMVS{root_submission}")[:255] or f"SDTMVS{root_nci}",
        "title": f"CDISC SDTM ValueSet {root_submission}",
        "status": "active",
        "experimental": True,
        "date": now,
        "publisher": "Local Experiment",
        "description": f"Answer options for codelist {root_submission} ({root_name}).",
        "compose": {"include": [{"system": cs_url}]},
    }

    meta = {
        "codelist_submission_value": root_submission,
        "codelist_nci_code": root_nci,
        "codelist_name": root_name,
        "codesystem_id": cs_id,
        "codesystem_url": cs_url,
        "valueset_id": vs_id,
        "valueset_url": vs_url,
        "concept_count": len(concept_by_code),
        "duplicate_codes_skipped": duplicate_codes,
    }
    return codesystem, valueset, meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_file", type=Path, help="Path to SDTM terminology CSV/TSV file.")
    parser.add_argument("output_dir", type=Path, help="Directory to write generated resources.")
    parser.add_argument(
        "--base-url",
        default="http://example.org/fhir",
        help="Base canonical URL prefix for generated CodeSystem/ValueSet resources.",
    )
    parser.add_argument("--version", default="0.1.0", help="Resource version string.")
    parser.add_argument(
        "--only-codelist-submission-value",
        action="append",
        default=[],
        help="If set, generate only for the given parent CDISC Submission Value (repeatable).",
    )
    args = parser.parse_args()

    delimiter = detect_delimiter(args.input_file)
    with args.input_file.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=delimiter))

    required_columns = {
        "Code",
        "Codelist Code",
        "Codelist Name",
        "CDISC Submission Value",
        "CDISC Synonym(s)",
        "CDISC Definition",
        "NCI Preferred Term",
    }
    if not rows or not rows[0]:
        raise ValueError("Input file has no data rows.")
    missing = sorted(col for col in required_columns if col not in rows[0])
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    roots = [r for r in rows if not r["Codelist Code"].strip()]
    children_by_parent: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        parent = r["Codelist Code"].strip()
        if not parent:
            continue
        children_by_parent.setdefault(parent, []).append(r)

    filter_set = {v.strip() for v in args.only_codelist_submission_value if v.strip()}
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

    codesystems_dir = args.output_dir / "codesystems"
    valuesets_dir = args.output_dir / "valuesets"
    codesystems_dir.mkdir(parents=True, exist_ok=True)
    valuesets_dir.mkdir(parents=True, exist_ok=True)

    index: list[dict] = []
    bundle_entries: list[dict] = []
    total_duplicate_codes = 0

    for root in roots:
        codelist_submission = root["CDISC Submission Value"].strip()
        if filter_set and codelist_submission not in filter_set:
            continue
        parent_nci = root["Code"].strip()
        child_rows = children_by_parent.get(parent_nci, [])
        if not child_rows:
            continue

        codesystem, valueset, meta = make_codesystem(now, args.base_url.rstrip("/"), args.version, root, child_rows)
        (codesystems_dir / f"{codesystem['id']}.json").write_text(
            json.dumps(codesystem, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (valuesets_dir / f"{valueset['id']}.json").write_text(
            json.dumps(valueset, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        index.append(meta)
        total_duplicate_codes += meta["duplicate_codes_skipped"]
        bundle_entries.append({"resource": codesystem, "request": {"method": "PUT", "url": f"CodeSystem/{codesystem['id']}"}})
        bundle_entries.append({"resource": valueset, "request": {"method": "PUT", "url": f"ValueSet/{valueset['id']}"}})

    index.sort(key=lambda x: x["codelist_submission_value"])
    (args.output_dir / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    bundle = {"resourceType": "Bundle", "type": "transaction", "entry": bundle_entries}
    (args.output_dir / "bundle-transaction.json").write_text(
        json.dumps(bundle, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    delim_name = "tab" if delimiter == "\t" else "comma"
    print(f"Generated codelists: {len(index)}")
    print(f"Duplicate concept.code skipped within codelists: {total_duplicate_codes}")
    print(f"Wrote index: {args.output_dir / 'index.json'}")
    print(f"Wrote transaction bundle: {args.output_dir / 'bundle-transaction.json'}")
    print(f"Detected {delim_name}-separated input")


if __name__ == "__main__":
    main()
