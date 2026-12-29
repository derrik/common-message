"""Round-trip the same records through independent Python and compiled JS SDKs."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sdk/python/src"))
from common_message import create, deserialize, serialize, validate_conventions

NODE = """
import { create, deserialize, serialize, validateConventions } from './sdk/typescript/dist/index.js';
import { readFileSync } from 'node:fs';
for (const line of readFileSync(0, 'utf8').split('\\n').filter(Boolean)) {
    const msg = deserialize(line);
    console.log(JSON.stringify({payload: serialize(msg), invalid: validateConventions(msg)}));
}
console.log(JSON.stringify({payload: serialize(create({
    source: 'javascript', attributes: {'vendor.example': ['😀', null, true, {x: 0.1}]}
})), invalid: []}));
"""

records = []
for directory in ("examples", "tests/conformance/valid"):
    for path in sorted((ROOT / directory).glob("*.json")):
        records.append(deserialize(path.read_text(encoding="utf-8")))
for kind in ("valid", "invalid"):
    for case in json.loads((ROOT / f"conventions/tests/{kind}/cases.json").read_text()):
        records.append(case["message"])
records.append(create(source="python", attributes={
    "vendor.example": {"__proto__": {"constructor": None}, "unicode": "😀", "number": 0.1}
}))

def exchange(messages):
    result = subprocess.run(
        ["node", "--input-type=module", "-e", NODE],
        cwd=ROOT, input="".join(serialize(m) + "\n" for m in messages),
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    responses = [json.loads(line) for line in result.stdout.splitlines()]
    if len(responses) != len(messages) + 1:
        raise AssertionError("Unexpected response count")
    for before, response in zip(messages, responses):
        after = deserialize(response["payload"])
        if before != after or validate_conventions(before) != response["invalid"]:
            raise AssertionError(f"Cross-language mismatch: {before!r}")
    generated = deserialize(responses[-1]["payload"])
    if generated["source"] != "javascript" or validate_conventions(generated):
        raise AssertionError("Unexpected JS-generated record")
    return generated

generated = exchange(records)
exchange([generated])
print(f"PASS: {len(records) + 1} cross-language records, including Python- and JS-created messages")
