# Core conformance fixtures

Each file in `valid/` must validate against `../../schemas/v0.1/message.schema.json`; each file in `invalid/` must fail structural validation. Fixtures are independent records, not a single stream; repeated IDs across test cases are intentional.

The fixtures test the JSON binding, not global uniqueness, authentication, duplicate-key rejection before parsing, immutability, or forwarding behavior. Those require separate implementation-level tests.

To verify the fixtures and examples locally with Python 3 and a Draft 2020-12 validator:

```sh
python -m pip install jsonschema
python tests/conformance/check.py
```
