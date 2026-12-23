// Validates a value against a JSON Schema, for the subset of keywords contracts/ uses.
// Driven by the generated schema constants, so the checks can't drift from the contract.
// An unknown keyword throws: a new contract feature must be handled here, not silently ignored.

type Schema = { readonly [key: string]: unknown };

const IGNORED = new Set(["$schema", "$id", "$comment", "title", "description", "default"]);
const HANDLED = new Set([
  "type", "enum", "const", "properties", "required", "additionalProperties", "items", "oneOf",
  "maxItems", "minItems", "maxLength", "minLength", "minimum", "maximum", "pattern", "format",
]);

// RFC 3339 date-time, as JSON Schema "format": "date-time".
const DATE_TIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$/i;

const isObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

function matchesType(t: unknown, v: unknown): boolean {
  switch (t) {
    case "string": return typeof v === "string";
    case "number": return typeof v === "number" && Number.isFinite(v);
    case "integer": return Number.isInteger(v);
    case "boolean": return typeof v === "boolean";
    case "null": return v === null;
    case "object": return isObject(v);
    case "array": return Array.isArray(v);
    default: throw new Error(`validate: unsupported type ${String(t)}`);
  }
}

const regexCache = new Map<string, RegExp>();
const regex = (p: string) => regexCache.get(p) ?? regexCache.set(p, new RegExp(p)).get(p)!;

export function matchesSchema(schema: Schema, v: unknown): boolean {
  for (const key of Object.keys(schema)) {
    if (!IGNORED.has(key) && !HANDLED.has(key)) throw new Error(`validate: unsupported keyword "${key}"`);
  }
  const s = schema as Record<string, unknown>;

  if ("const" in s && v !== s.const) return false;
  if (Array.isArray(s.enum) && !s.enum.includes(v)) return false;
  if (s.type !== undefined) {
    const types = Array.isArray(s.type) ? s.type : [s.type];
    if (!types.some((t) => matchesType(t, v))) return false;
  }

  if (typeof v === "string") {
    if (typeof s.maxLength === "number" && [...v].length > s.maxLength) return false;
    if (typeof s.minLength === "number" && [...v].length < s.minLength) return false;
    if (typeof s.pattern === "string" && !regex(s.pattern).test(v)) return false;
    if (s.format === "date-time" && !(DATE_TIME.test(v) && !Number.isNaN(Date.parse(v)))) return false;
  }
  if (typeof v === "number") {
    if (typeof s.minimum === "number" && v < s.minimum) return false;
    if (typeof s.maximum === "number" && v > s.maximum) return false;
  }
  if (Array.isArray(v)) {
    if (typeof s.maxItems === "number" && v.length > s.maxItems) return false;
    if (typeof s.minItems === "number" && v.length < s.minItems) return false;
    if (isObject(s.items) && !v.every((item) => matchesSchema(s.items as Schema, item))) return false;
  }
  if (isObject(v)) {
    const props = (s.properties ?? {}) as Record<string, Schema>;
    if (Array.isArray(s.required) && !s.required.every((k) => Object.hasOwn(v, k))) return false;
    if (s.additionalProperties === false && !Object.keys(v).every((k) => Object.hasOwn(props, k))) {
      return false;
    }
    for (const [k, sub] of Object.entries(props)) {
      if (Object.hasOwn(v, k) && !matchesSchema(sub, v[k])) return false;
    }
  }
  if (Array.isArray(s.oneOf)) {
    const hits = s.oneOf.filter((branch) => matchesSchema(branch as Schema, v)).length;
    if (hits !== 1) return false;
  }
  return true;
}
