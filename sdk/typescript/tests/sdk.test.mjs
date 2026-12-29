import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { create, validate, serialize, deserialize, validateConventions } from "../dist/index.js";

const root = new URL("../../../", import.meta.url);
const read = path => readFileSync(new URL(path, root), "utf8");
const json = path => JSON.parse(read(path));
const paths = path => readdirSync(new URL(path + "/", root)).filter(x => x.endsWith(".json")).sort().map(x => path + "/" + x);

test("core fixtures and examples", () => {
    for (const [dir, expected] of [["examples", true], ["tests/conformance/valid", true], ["tests/conformance/invalid", false]]) {
        const fixtures = paths(dir);
        assert(fixtures.length > 0);
        for (const path of fixtures) {
            const raw = read(path);
            const value = JSON.parse(raw);
            assert.equal(validate(value), expected, path);
            if (expected) {
                assert.deepEqual(deserialize(raw), value, path);
                assert.deepEqual(deserialize(serialize(value)), value, path);
            } else {
                assert.throws(() => deserialize(raw), undefined, path);
                assert.throws(() => serialize(value), undefined, path);
            }
        }
    }
});

test("convention cases, registry examples and core examples", () => {
    for (const kind of ["valid", "invalid"]) {
        const cases = json("conventions/tests/" + kind + "/cases.json");
        assert(cases.length > 0);
        for (const { name, message, invalid_keys = [] } of cases) {
            assert(validate(message), name);
            assert.deepEqual(validateConventions(message), [...invalid_keys].sort(), name);
            assert.deepEqual(deserialize(serialize(message)), message, name);
        }
    }
    for (const path of paths("conventions/registry")) {
        const entry = json(path);
        assert.deepEqual(validateConventions(create({source:"test", attributes:{[entry.key]:entry.example}})), [], path);
    }
    for (const path of paths("examples")) assert.deepEqual(validateConventions(deserialize(read(path))), [], path);
    assert.throws(() => validateConventions({}));
});

test("create generates ID and timestamp, preserves explicit values", () => {
    const before = Date.now();
    const msg = create({source:"test",body:"hello"});
    assert.match(msg.id, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i);
    assert(msg.ts >= before && msg.ts <= Date.now());
    assert(!Object.hasOwn(msg, "attributes"));
    assert.notEqual(create({source:"test",body:"hello"}).id, msg.id);
    assert.deepEqual(create({source:"test",attributes:{x:null},id:"opaque",ts:-1}),
        {source:"test",attributes:{x:null},id:"opaque",ts:-1});
    for (const opts of [{}, {body:null}, {body:"x",attributes:undefined}, {body:"x",id:null}, {body:"x",ts:true}, {body:"x",extra:1}]) {
        assert.throws(() => create({source:"test",...opts}));
    }
});

test("strict JSON decoding and runtime data validation", () => {
    const prefix = '{"id":"x","ts":0,"source":"x","attributes":';
    for (const payload of [
        '{"id":"x","id":"y","ts":0,"source":"x","body":"x"}',
        prefix + '{"x":{"a":1,"\\u0061":2}}}',
        prefix + '{"x":NaN}}', prefix + '{"x":Infinity}}',
        prefix + '{"x":1e999}}', prefix + '{"x":1e-999}}',
        prefix + '{"x":0.10000000000000001}}',
        prefix + '{"x":9007199254740993}}',
        '{"id":"x","ts":9007199254740991.1,"source":"x","body":"x"}',
        prefix + '{"x":1,}}'
    ]) assert.throws(() => deserialize(payload), undefined, payload);
    const cycle = [];
    cycle.push(cycle);
    const sparse = Array(1);
    const decorated = [1]; decorated.extra = "x";
    const accessor = {get x() { throw new Error("should not read getter"); }};
    const hidden = Object.defineProperty({}, "hidden", {value: 1});
    for (const value of [NaN, Infinity, undefined, 1n, Symbol(), () => {}, new Date(), new Map(), cycle, sparse, decorated, accessor, hidden, {[Symbol()]:1}]) {
        const msg = {id:"x",ts:0,source:"x",attributes:{x:value}};
        assert.equal(validate(msg), false);
        assert.throws(() => serialize(msg));
    }
    const msg = deserialize(prefix + '{"__proto__":{"x":1},"constructor":null,"unicode":"😀"}}');
    assert(Object.hasOwn(msg.attributes, "__proto__"));
    assert.equal(Object.prototype.x, undefined);
    assert.deepEqual(deserialize(serialize(msg)), msg);
    assert.equal(deserialize('{"id":"x","ts":1.0e2,"source":"x","body":"x"}').ts,100);
});

test("URI syntax and media edge cases", () => {
    for (const uri of ["urn:example:x", "file:///tmp/x", "https://[2001:db8::1]/a%20b?q=x#frag",
        "custom://[v1.a:b]:42/x", "mailto:user@example.com"]) {
        assert.deepEqual(validateConventions(create({source:"test",attributes:{"message.url":uri}})), [], uri);
    }
    for (const uri of ["relative", "https://x/%zz", "https://[not-ip]/", "https://x:abc/",
        "https://x/a b", "https://x/#a#b", "https://x/\n"]) {
        assert.deepEqual(validateConventions(create({source:"test",attributes:{"message.url":uri}})), ["message.url"], uri);
    }
});
