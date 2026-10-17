"""Export the synthetic seed to JSON for the frontend person picker.

Run after editing ``src/data/patients.json``::

    uv run python scripts/export_demo_patients.py

The picker is a development affordance only. In production the caller is
identified by their phone number, and no patient list is ever exposed.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "src" / "data" / "patients.json"
OUT = ROOT / "frontend" / "src" / "demo-patients.json"


def main() -> None:
    data = json.loads(SEED.read_text(encoding="utf-8"))

    patients = [
        {
            "id": patient["id"],
            "name": patient["name"],
            "name_latin": patient["name_latin"][0] if patient["name_latin"] else "",
            "procedure": (
                patient["surgery"]["procedure"].replace("_", " ")
                if patient["surgery"]
                else ""
            ),
            "side": patient["surgery"]["side"] if patient["surgery"] else "",
            "surgery_date": patient["surgery"]["date"] if patient["surgery"] else "",
        }
        for patient in data["patients"]
    ]

    OUT.write_text(
        json.dumps(patients, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {len(patients)} patients to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
