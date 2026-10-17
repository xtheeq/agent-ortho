"""Export the synthetic seed to JSON for the frontend person picker.

Run after editing ``src/clinic/data/patients.csv``::

    uv run python scripts/export_demo_patients.py

The picker is a development affordance only. In production the caller is
identified by their phone number, and no patient list is ever exposed.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "src" / "clinic" / "data" / "patients.csv"
OUT = ROOT / "frontend" / "src" / "demo-patients.json"


def main() -> None:
    with SEED.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    patients = [
        {
            "id": row["patient_id"],
            "name": row["full_name"],
            "name_latin": (row.get("name_latin") or "").split(";")[0],
            "procedure": row.get("procedure", "").replace("_", " "),
            "side": row.get("side", ""),
            "surgery_date": row.get("surgery_date", ""),
        }
        for row in rows
    ]

    OUT.write_text(
        json.dumps(patients, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(patients)} patients to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
