/** Strict JSON-compatible runtime values and loss-aware JSON text decoding. */
export type JsonValue = null | boolean | number | string | JsonValue[] | { [key: string]: JsonValue };

export function isObject(value: unknown): value is Record<string, unknown> {
    if (typeof value !== "object" || value === null || Array.isArray(value)) return false;
    const proto = Object.getPrototypeOf(value);
    return proto === Object.prototype || proto === null;
}

export function isJson(value: unknown, active = new Set<object>()): value is JsonValue {
    if (value === null || typeof value === "string" || typeof value === "boolean") return true;
    if (typeof value === "number") return Number.isFinite(value);
    if (typeof value !== "object" || active.has(value)) return false;
    if (!Array.isArray(value) && !isObject(value)) return false;
    active.add(value);
    try {
        if (Array.isArray(value)) {
            // Reject holes, extra properties, symbols and accessors before JSON.stringify.
            if (Object.getPrototypeOf(value) !== Array.prototype || Reflect.ownKeys(value).length !== value.length + 1) return false;
            for (let i = 0; i < value.length; i++) {
                const d = Object.getOwnPropertyDescriptor(value, String(i));
                if (!d || !d.enumerable || !("value" in d) || !isJson(d.value, active)) return false;
            }
            return true;
        }
        for (const key of Reflect.ownKeys(value)) {
            if (typeof key !== "string") return false;
            const d = Object.getOwnPropertyDescriptor(value, key);
            if (!d || !d.enumerable || !("value" in d) || !isJson(d.value, active)) return false;
        }
        return true;
    } finally {
        active.delete(value);
    }
}

// Compare decimal values, not their spelling. For example 1, 1.0 and 1e0 agree.
function decimalIdentity(token: string): string {
    const parts = /^(-?)([0-9]+)(?:\.([0-9]+))?(?:[eE]([+-]?[0-9]+))?$/.exec(token);
    if (!parts) throw new TypeError("Invalid JSON number");
    const fraction = parts[3] ?? "";
    let digits = (parts[2] + fraction).replace(/^0+/, "");
    if (!digits) return "0";
    const trailing = digits.length - digits.replace(/0+$/, "").length;
    digits = digits.replace(/0+$/, "");
    const exponent = BigInt(parts[4] ?? "0") - BigInt(fraction.length) + BigInt(trailing);
    return parts[1] + digits + "e" + exponent.toString();
}

/** JSON.parse checks grammar; this lexical pass detects otherwise silent losses. */
export function parseStrict(payload: string): unknown {
    if (typeof payload !== "string") throw new TypeError("Expected JSON text");
    const result: unknown = JSON.parse(payload);
    const tokens = payload.match(/"(?:[^"\\]|\\[\s\S])*"|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|true|false|null|[{}\[\]:,]/g) ?? [];
    let pos = 0;
    function scan(): void {
        const token = tokens[pos++];
        if (token === "{") {
            const keys = new Set<string>();
            if (tokens[pos] !== "}") {
                for (;;) {
                    const key: string = JSON.parse(tokens[pos++]);
                    if (keys.has(key)) throw new TypeError("Duplicate JSON member: " + key);
                    keys.add(key);
                    pos++; // colon, already grammar-checked
                    scan();
                    if (tokens[pos] !== ",") break;
                    pos++;
                }
            }
            pos++; // closing brace
        } else if (token === "[") {
            if (tokens[pos] !== "]") {
                for (;;) {
                    scan();
                    if (tokens[pos] !== ",") break;
                    pos++;
                }
            }
            pos++; // closing bracket
        } else if (/^-?[0-9]/.test(token)) {
            const value = Number(token);
            if (!Number.isFinite(value) || decimalIdentity(token) !== decimalIdentity(JSON.stringify(value))) {
                throw new TypeError("Number cannot round-trip in this runtime");
            }
        }
    }
    scan();
    if (pos !== tokens.length) throw new TypeError("Unexpected JSON token");
    return result;
}
