from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .harness import FIXED_HARNESS


def append_ledger_entry(entry: dict) -> None:
    ledger_path = Path(FIXED_HARNESS["fixed_artifacts"]["results_ledger"])
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "harness_version": FIXED_HARNESS["harness_version"],
        **entry,
    }
    with ledger_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload) + "\n")
