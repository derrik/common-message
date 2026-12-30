import test from "node:test";
import assert from "node:assert/strict";
import {create, deserialize, serialize, validate, InvalidMessageError,
    InvalidPayloadError, ResourceLimitError} from "../dist/index.js";

const message = {id:"x", ts:0, source:"test", body:"hello"};

test("byte boundary, UTF-8 and validity versus admission", () => {
    const payload = serialize(message);
    const size = Buffer.byteLength(payload);
    assert.deepEqual(deserialize(payload, {maxMessageBytes:size}), message);
    assert.equal(serialize(message, {maxMessageBytes:size}), payload);
    for (const op of [
        () => deserialize(payload, {maxMessageBytes:size-1}),
        () => serialize(message, {maxMessageBytes:size-1}),
    ]) assert.throws(op, e => e instanceof ResourceLimitError && e.limit === "maxMessageBytes");
    assert.equal(validate(message, {maxMessageBytes:size-1}), false);
    assert.equal(validate(message), true);
    const unicode = payload.replace("hello", "😀");
    assert.throws(() => deserialize(unicode, {maxMessageBytes:unicode.length}), ResourceLimitError);
});

test("nesting, nodes, numeric tokens and escaped delimiters", () => {
    const value = {...message, attributes:{nested:[[1]]}};
    const payload = serialize(value);
    assert.deepEqual(deserialize(payload, {maxDepth:4}), value);
    for (const op of [
        () => deserialize(payload, {maxDepth:3}),
        () => serialize(value, {maxDepth:3}),
        () => deserialize(payload, {maxNodes:8}),
        () => serialize(value, {maxNodes:8}),
        () => deserialize('{"id":"a","ts":0,"source":"s","body":"x","attributes":{"n":1e'+'0'.repeat(500)+'}}', {}),
    ]) assert.throws(op, ResourceLimitError);
    const body = '[{}]"\\';
    assert.equal(deserialize(serialize({...message,body}), {maxDepth:1}).body, body);
    assert.equal(deserialize('{"id":"x","ts":0,"source":"s","body":"x"}', {maxNodes:9}).ts, 0);
});

test("typed invalid timestamps and malformed payloads", () => {
    for (const ts of [true,null,"1",1.5,9007199254740992]) {
        assert.throws(() => create({source:"test",body:"x",ts}, {}), InvalidMessageError);
        assert.throws(() => deserialize(JSON.stringify({...message,ts}), {}), InvalidMessageError);
    }
    assert.throws(() => deserialize('{"id":"a","id":"b"}', {}), InvalidPayloadError);
    assert.throws(() => deserialize('{"x":', {}), InvalidPayloadError);
    assert.throws(() => deserialize(serialize(message), {maxDepth:129}), RangeError);
    assert.throws(() => serialize({...message,body:"x".repeat(10000)}, {maxMessageBytes:100}), ResourceLimitError);
});
