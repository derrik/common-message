/** Optional admission budgets; independent of the core schema. */
export interface Limits {
    maxMessageBytes?: number;
    maxDepth?: number;
    maxNodes?: number;
    maxNumberChars?: number;
}

export class InvalidMessageError extends TypeError {
    readonly code = "invalid_message";
}

export class InvalidPayloadError extends TypeError {
    readonly code = "invalid_payload";
}

export class ResourceLimitError extends RangeError {
    readonly code = "resource_limit";
    constructor(readonly limit: keyof Limits) {
        super("CommonMessage resource limit exceeded: " + limit);
    }
}

const defaults: Required<Limits> = {
    maxMessageBytes: 1_048_576, maxDepth: 32, maxNodes: 10_000, maxNumberChars: 256,
};

export function resolveLimits(limits: Limits): Required<Limits> {
    const result = {...defaults, ...limits};
    for (const key of Object.keys(defaults) as (keyof Limits)[]) {
        const value = result[key];
        if (!Number.isInteger(value) || value <= 0 || value > 2**31 - 1)
            throw new RangeError("Invalid limit: " + key);
    }
    if (result.maxDepth > 128) throw new RangeError("Bounded mode supports maxDepth <= 128");
    return result;
}

export function checkText(payload: string, options: Limits): void {
    const l = resolveLimits(options);
    if (payload.length > l.maxMessageBytes) throw new ResourceLimitError("maxMessageBytes");
    // Count UTF-8 bytes without allocating an encoded copy.
    let size = 0;
    for (const c of payload) {
        const n = c.codePointAt(0)!;
        size += n < 0x80 ? 1 : n < 0x800 ? 2 : n < 0x10000 ? 3 : 4;
        if (size > l.maxMessageBytes) throw new ResourceLimitError("maxMessageBytes");
    }
    let depth = 0, nodes = 0, i = 0;
    while (i < payload.length) {
        const c = payload[i];
        if (" \r\n\t,:".includes(c)) { i++; continue; }
        if ("]}".includes(c)) { if (--depth < 0) throw new InvalidPayloadError("Unexpected closing delimiter"); i++; continue; }
        if (++nodes > l.maxNodes) throw new ResourceLimitError("maxNodes");
        if ("[{".includes(c)) {
            if (++depth > l.maxDepth) throw new ResourceLimitError("maxDepth");
            i++;
        } else if (c === '"') {
            i++;
            while (i < payload.length) {
                if (payload[i] === '"') { i++; break; }
                i += payload[i] === "\\" ? 2 : 1;
            }
        } else {
            const start = i;
            while (i < payload.length && !' \r\n\t,:[{}]"'.includes(payload[i]) && payload[i] !== "]") {
                i++;
                if ("-0123456789".includes(c) && i - start > l.maxNumberChars)
                    throw new ResourceLimitError("maxNumberChars");
            }
        }
    }
}

export function checkValue(value: unknown, options: Limits): void {
    const l = resolveLimits(options);
    let nodes = 0, size = 0;
    const active = new Set<object>();
    function visit(v: unknown, depth: number): void {
        if (++nodes > l.maxNodes) throw new ResourceLimitError("maxNodes");
        size += 1 + (typeof v === "string" ? v.length : 0);
        if (size > l.maxMessageBytes) throw new ResourceLimitError("maxMessageBytes");
        if (v === null || typeof v !== "object") return;
        if (depth >= l.maxDepth) throw new ResourceLimitError("maxDepth");
        if (active.has(v)) throw new InvalidMessageError("Cyclic JSON value");
        if (Array.isArray(v) && v.length > l.maxNodes - nodes)
            throw new ResourceLimitError("maxNodes");
        active.add(v);
        try {
            const keys = Reflect.ownKeys(v);
            const array = Array.isArray(v);
            if ((keys.length - (array ? 1 : 0)) * (array ? 1 : 2) > l.maxNodes - nodes)
                throw new ResourceLimitError("maxNodes");
            for (const key of keys) {
                if (array && key === "length") continue;
                if (typeof key !== "string") throw new InvalidMessageError("Non-JSON property");
                const d = Object.getOwnPropertyDescriptor(v, key);
                if (!d || !("value" in d)) throw new InvalidMessageError("Non-JSON property");
                if (!array) visit(key, depth + 1);
                visit(d.value, depth + 1);
            }
        } finally { active.delete(v); }
    }
    visit(value, 0);
}
