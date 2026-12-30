import { isJson, isObject, parseStrict, type JsonValue } from "./json.js";
import { checkText, checkValue, InvalidMessageError, InvalidPayloadError, type Limits } from "./limits.js";

export interface Message {
    id: string;
    ts: number;
    source: string;
    body?: string;
    attributes?: Record<string, JsonValue>;
}

export type CreateOptions = Omit<Message, "id" | "ts"> & Partial<Pick<Message, "id" | "ts">>;

const KEYS = new Set(["id", "ts", "source", "body", "attributes"]);
const own = (o: object, key: string): boolean => Object.hasOwn(o, key);
const nonempty = (value: unknown): value is string => typeof value === "string" && value.length > 0;

export function validate(value: unknown, limits?: Limits): value is Message {
    try {
        if (limits !== undefined) { serialize(value, limits); return true; }
        if (!isObject(value) || !isJson(value)) return false;
        if (!Object.keys(value).every(key => KEYS.has(key))) return false;
        if (!["id", "ts", "source"].every(key => own(value, key))) return false;
        if (!nonempty(value.id) || !nonempty(value.source) ||
            typeof value.ts !== "number" || !Number.isSafeInteger(value.ts)) return false;
        if (own(value, "body") && typeof value.body !== "string") return false;
        if (own(value, "attributes") && !isObject(value.attributes)) return false;
        return (own(value, "body") && nonempty(value.body)) ||
            (own(value, "attributes") && isObject(value.attributes) && Object.keys(value.attributes).length > 0);
    } catch {
        return false;
    }
}

export function requireMessage(value: unknown): Message {
    if (!validate(value)) throw new InvalidMessageError("Invalid CommonMessage core record or non-JSON value");
    return value;
}

/** Generate UUIDv4 and epoch milliseconds only for omitted values. */
export function create(options: CreateOptions, limits?: Limits): Message {
    if (limits !== undefined) checkValue(options, limits);
    if (!isObject(options) || !isJson(options)) throw new InvalidMessageError("Expected JSON-compatible options");
    const record: unknown = {
        ...options,
        id: own(options, "id") ? options.id : globalThis.crypto.randomUUID(),
        ts: own(options, "ts") ? options.ts : Date.now(),
    };
    if (limits !== undefined) serialize(record, limits);
    return requireMessage(record);
}

export function serialize(message: unknown, limits?: Limits): string {
    if (limits !== undefined) checkValue(message, limits);
    const payload = JSON.stringify(requireMessage(message));
    if (limits !== undefined) checkText(payload, limits);
    return payload;
}

export function deserialize(payload: string, limits?: Limits): Message {
    if (typeof payload !== "string") throw new InvalidPayloadError("Expected JSON text");
    if (limits !== undefined) checkText(payload, limits);
    let value: unknown;
    try { value = parseStrict(payload); }
    catch (error) { throw new InvalidPayloadError("Invalid JSON or JSON exceeds runtime limits", {cause: error}); }
    return requireMessage(value);
}
