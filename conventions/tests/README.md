# Convention conformance tests

Every fixture is intentionally **core-valid**. Valid cases must have no violations of the selected experimental registry; invalid cases must fail only the listed convention keys. This demonstrates that a convention failure is not a core failure. Unknown keys are ignored by convention validation.

From the repository root:

```sh
python -m pip install 'jsonschema[format]'
python tests/conformance/check.py
python conventions/tests/check.py
```

The runner validates registry documents, checks each embedded schema and its example, and checks every fixture and core example. URI format assertions are explicitly enabled; the format extra installs URI validation dependencies. This is specification tooling, not a runtime SDK or a required consumer behavior. Behavioral semantics, authorization and native platform integration are not tested by these fixtures.
