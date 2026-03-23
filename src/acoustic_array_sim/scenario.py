from __future__ import annotations

import json
from pathlib import Path

from .models import Scenario


def load_scenario(path: str | Path) -> Scenario:
    raw = json.loads(Path(path).read_text())
    return Scenario.model_validate(raw)
