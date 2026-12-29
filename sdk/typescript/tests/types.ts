import { create, deserialize, serialize, validate, validateConventions, type Message, type JsonValue } from "../dist/index.js";

const value: JsonValue = { nested: [null, true, 1, "x"] };
const msg: Message = create({ source: "typed-client", attributes: { value } });
const roundTrip: Message = deserialize(serialize(msg));
const candidate: unknown = roundTrip;
if (validate(candidate)) {
    const id: string = candidate.id;
    const errors: string[] = validateConventions(candidate);
    void id; void errors;
}
// @ts-expect-error source is required
create({ body: "x" });
// @ts-expect-error non-JSON attribute
create({ source: "x", attributes: { bad: undefined } });
// @ts-expect-error explicit null is invalid
create({ source: "x", body: null });
