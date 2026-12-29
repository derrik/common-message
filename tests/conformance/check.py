"""Validate structural fixtures and examples; no runtime SDK dependencies."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
schema = json.loads((ROOT / "schemas/v0.1/message.schema.json").read_text(encoding="utf-8"))
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema)
count = 0
failures = []
for directory, expected in [
    (ROOT / "examples", True),
    (ROOT / "tests/conformance/valid", True),
    (ROOT / "tests/conformance/invalid", False),
]:
    paths = sorted(directory.glob("*.json"))
    if not paths:
        failures.append(f"{directory}: no fixtures found")
    for path in paths:
        record = json.loads(path.read_text(encoding="utf-8"))
        actual = validator.is_valid(record)
        count += 1
        if actual != expected:
            failures.append(f"{path.relative_to(ROOT)}: expected valid={expected}, got {actual}")
if failures:
    raise SystemExit("\n".join(failures))
print(f"PASS: {count} structural conformance cases")
