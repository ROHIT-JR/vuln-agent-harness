"""Write the JSON Schema: python -m vulnagent.data.export_schema"""

import json
from pathlib import Path

from vulnagent.data.models import Trajectory

SCHEMA_PATH = Path("data/schema/trajectory.schema.json")


def build_schema() -> dict:
    return Trajectory.model_json_schema()


if __name__ == "__main__":
    SCHEMA_PATH.write_text(json.dumps(build_schema(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {SCHEMA_PATH}")
