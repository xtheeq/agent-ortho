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
