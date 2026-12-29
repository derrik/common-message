/** Optional validation of the seven experimental registry keys. */
import { requireMessage } from "./core.js";
import { isObject } from "./json.js";

const nonempty = (v: unknown): boolean => typeof v === "string" && v.length > 0;
const component = "(?:[A-Za-z0-9._~!$&'()*+,;=-]|%[0-9A-Fa-f]{2})";
const mime = /^[A-Za-z0-9!#$%&'*+.^_\x60|~-]+\/[A-Za-z0-9!#$%&'*+.^_\x60|~-]+(?![\s\S])/;
const urgencies = new Set(["low", "normal", "high", "critical"]);

function part(value: string, extra: string): boolean {
    return new RegExp("^(?:" + component + "|" + extra + ")*(?![\\s\\S])").test(value);
}

function authority(input: string): boolean {
    let value = input;
    const at = value.indexOf("@");
    if (at !== -1) {
        if (!part(value.slice(0, at), ":")) return false;
        value = value.slice(at + 1);
    }
    if (value.startsWith("[")) {
        const match = /^\[([^\]]+)\](?::[0-9]*)?$/.exec(value);
        if (!match) return false;
        const host = match[1];
        if (/^[vV][0-9A-Fa-f]+\.[A-Za-z0-9._~!$&'()*+,;=:-]+$/.test(host)) return true;
        // WHATWG URL is used only for checking an IPv6 literal, not generic URI syntax.
        if (host.includes("%") || !/^[0-9A-Fa-f:.]+$/.test(host)) return false;
        try {
            new URL("http://[" + host + "]/");
            return true;
        } catch {
            return false;
        }
    }
    const colon = value.indexOf(":");
    const host = colon === -1 ? value : value.slice(0, colon);
    return part(host, "(?!)") && (colon === -1 || /^[0-9]*$/.test(value.slice(colon + 1)));
}

function uri(v: unknown): boolean {
    if (typeof v !== "string" || /[^\x21-\x7e]/.test(v)) return false;
    const match = /^([A-Za-z][A-Za-z0-9+.-]*):([^?#]*)(?:\?([^#]*))?(?:#(.*))?$/.exec(v);
    if (!match) return false;
    let path = match[2];
    if (path.startsWith("//")) {
        const rest = path.slice(2);
        const slash = rest.indexOf("/");
        if (!authority(slash === -1 ? rest : rest.slice(0, slash))) return false;
        path = slash === -1 ? "" : rest.slice(slash);
    }
    return part(path, "[:@/]") &&
        (match[3] === undefined || part(match[3], "[:@/?]")) &&
        (match[4] === undefined || part(match[4], "[:@/?]"));
}

function attachments(v: unknown): boolean {
    return Array.isArray(v) && v.length > 0 && v.every(item =>
        isObject(item) && Object.hasOwn(item, "uri") && uri(item.uri) &&
        (!Object.hasOwn(item, "name") || nonempty(item.name)) &&
        (!Object.hasOwn(item, "content_type") || (typeof item.content_type === "string" && mime.test(item.content_type))));
}

const validators = new Map<string, (value: unknown) => boolean>([
    ["message.title", nonempty],
    ["message.urgency", v => typeof v === "string" && urgencies.has(v)],
    ["message.type", nonempty],
    ["message.url", uri],
    ["message.reply_to", nonempty],
    ["message.correlation_id", nonempty],
    ["message.attachments", attachments],
]);

/** Return sorted invalid known keys; throw on invalid core; ignore unknown keys. */
export function validateConventions(message: unknown): string[] {
    const record = requireMessage(message);
    return Object.entries(record.attributes ?? {})
        .filter(([key, value]) => validators.has(key) && !validators.get(key)!(value))
        .map(([key]) => key).sort();
}
