# JavaScript / TypeScript reference SDK

Implemented in TypeScript, distributed as ordinary ESM JavaScript with .d.ts type declarations. No runtime dependencies and no TypeScript installation required for JS consumers of the compiled package.

Build locally:

```sh
cd sdk/typescript
npm install
npm run build
```

Install the built package in another local project using its filesystem path (npm install /path/to/common-message/sdk/typescript), or import dist/index.js directly. Node.js 20+ and modern browsers with Web Crypto are supported; the default UUID generator uses crypto.randomUUID(), available in secure browser contexts. The package is not published and has no CommonJS build.

```javascript
import { create, validate, serialize, deserialize, validateConventions } from "common-message";

const msg = create({
    source: "software-building-system",
    body: "Build completed.",
    attributes: { "message.urgency": "normal" }
});
console.log(validate(msg));             // true
console.log(validateConventions(msg));  // []
const payload = serialize(msg);
const roundTrip = deserialize(payload);
```

TypeScript consumers can also import the Message, CreateOptions and JsonValue types. create accepts optional id and ts overrides. Explicit undefined is not a JSON value; omit optional fields rather than assigning undefined. Invalid core input causes create, serialize, deserialize and validateConventions to throw; validate returns false instead. JSON syntax errors may be SyntaxError; other validation failures are typically TypeError.

See [SDK documentation](../README.md) for runtime boundaries and tests. No publishing interface is provided.
