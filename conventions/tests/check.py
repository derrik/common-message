"""Validate experimental registry entries separately from the core."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
CONVENTIONS = ROOT / "conventions"
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

formats = FormatChecker()
if "uri" not in formats.checkers:
    raise SystemExit("URI format checker missing; install jsonschema[format]")
meta_schema = load(CONVENTIONS / "schemas/convention.schema.json")
core_schema = load(ROOT / "schemas/v0.1/message.schema.json")
Draft202012Validator.check_schema(meta_schema)
Draft202012Validator.check_schema(core_schema)
meta = Draft202012Validator(meta_schema)
core = Draft202012Validator(core_schema)
validators = {}
paths = sorted((CONVENTIONS / "registry").glob("*.json"))
if not paths:
    raise SystemExit("No convention entries")
for path in paths:
    entry = load(path)
    meta.validate(entry)
    key = entry["key"]
    if path.stem != key or key in validators:
        raise SystemExit(f"Duplicate or mismatched key: {path}")
    schema = entry["schema"]
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=formats)
    validator.validate(entry["example"])
    validators[key] = validator

def invalid_keys(message):
    core.validate(message)
    return sorted(
        key for key, value in message.get("attributes", {}).items()
        if key in validators and not validators[key].is_valid(value)
    )

count = 0
for kind in ("valid", "invalid"):
    paths = sorted((CONVENTIONS / "tests" / kind).glob("*.json"))
    if not paths:
        raise SystemExit(f"No {kind} fixtures")
    for path in paths:
        cases = load(path)
        if not cases:
            raise SystemExit(f"Empty fixture file: {path}")
        for case in cases:
            expected = sorted(case.get("invalid_keys", []))
            if (kind == "invalid") != bool(expected):
                raise SystemExit(f"Invalid fixture expectation: {case['name']}")
            actual = invalid_keys(case["message"])
            if actual != expected:
                raise SystemExit(f"{case['name']}: expected {expected}, got {actual}")
            count += 1

examples = sorted((ROOT / "examples").glob("*.json"))
for path in examples:
    actual = invalid_keys(load(path))
    if actual:
        raise SystemExit(f"{path.name}: unexpected violations: {actual}")

print(f"PASS: {len(validators)} registry entries, {count} convention cases, {len(examples)} core examples")
