"""OpenAPI import. Nothing is fetched; only references inside the document are followed."""
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
Category = Literal["create", "read", "update", "partial_update", "delete", "list", "search", "export",
                   "administrative", "membership", "file", "custom"]


class Template(BaseModel):
    model_config = ConfigDict(extra="forbid")
    path_params: dict[str, str] = {}
    query: dict[str, str] = {}
    headers: dict[str, str] = {}
    body: dict | None = None

    @field_validator("headers")
    @classmethod
    def no_credentials(cls, value: dict) -> dict:
        if {k.lower() for k in value} & {"authorization", "cookie", "host"}:
            raise ValueError("credentials and Host come from the principal and environment")
        return value


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
    path: str = Field(pattern=r"^/", max_length=500)
    category: Category = "custom"
    excluded: bool = False
    manual: bool = False
    requires_auth: bool = False
    parameters: list[str] = []
    body_fields: list[str] = []
    resource_ids: dict[str, str] = {}
    template: Template = Template()
    warnings: list[str] = []

    @property
    def key(self) -> str:
        return f"{self.method} {self.path}"


def classify(method: str, path: str) -> str:
    low = path.lower()
    for word in ("search", "export"):
        if word in low:
            return word
    if method == "GET":
        return "read" if low.rstrip("/").endswith("}") else "list"
    return {"POST": "create", "PUT": "update", "PATCH": "partial_update", "DELETE": "delete"}.get(method, "custom")


def resolve(doc: dict, node: object, warnings: list[str], seen: frozenset = frozenset()) -> dict:
    while isinstance(node, dict) and "$ref" in node:
        ref = str(node["$ref"])
        if not ref.startswith("#/") or ref in seen:
            warnings.append(f"reference not followed: {ref[:100]}")
            return {}
        seen |= {ref}
        node = doc
        for part in ref[2:].split("/"):
            node = node.get(part.replace("~1", "/").replace("~0", "~")) if isinstance(node, dict) else None
    return node if isinstance(node, dict) else {}


def fields(doc: dict, schema: object, warnings: list[str], prefix: str = "", depth: int = 0) -> list[str]:
    schema = resolve(doc, schema, warnings)
    if depth > 4:
        warnings.append("body schema truncated at depth 5")
        return []
    out: list[str] = []
    for part in ("allOf", "anyOf", "oneOf"):
        for sub in schema.get(part, []):
            out += fields(doc, sub, warnings, prefix, depth + 1)
    if "items" in schema:
        out += fields(doc, schema["items"], warnings, prefix + "[]", depth + 1)
    for name, sub in (schema.get("properties") or {}).items():
        path = f"{prefix}.{name}" if prefix else name
        out += [path] + fields(doc, sub, warnings, path, depth + 1)
        if len(out) > 200:
            warnings.append("body fields truncated at 200")
            return out[:200]
    return out


def parse(text: str) -> list[Operation]:
    try:
        if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, Loader=yaml.SafeLoader)):
            raise ValueError("YAML aliases are not allowed")
        doc = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError):
        raise ValueError("not valid JSON or YAML") from None
    if not isinstance(doc, dict) or not str(doc.get("openapi", "")).startswith("3."):
        raise ValueError("only OpenAPI 3 documents are supported")
    out: list[Operation] = []
    for path, item in (doc.get("paths") or {}).items():
        item_warnings: list[str] = []
        item = resolve(doc, item, item_warnings)
        for method in (m for m in METHODS if m in item):
            warnings = list(item_warnings)
            op = item[method] if isinstance(item[method], dict) else {}
            params = [resolve(doc, p, warnings) for p in item.get("parameters", []) + op.get("parameters", [])]
            body = resolve(doc, op.get("requestBody", {}), warnings)
            names: list[str] = []
            for media in (body.get("content") or {}).values():
                names += fields(doc, media.get("schema", {}), warnings)
            out.append(Operation(
                method=method.upper(), path=path, category=classify(method.upper(), path),
                requires_auth=bool(op.get("security", doc.get("security"))),
                parameters=list(dict.fromkeys(f"{p.get('in')}:{p.get('name')}" for p in params)),
                body_fields=list(dict.fromkeys(names)), warnings=warnings))
        if item_warnings and not any(m in item for m in METHODS):
            # Listed so it cannot vanish unnoticed; the user supplies the real methods.
            out.append(Operation(method="GET", path=path, warnings=item_warnings))
        if len(out) > 500:
            raise ValueError("more than 500 operations")
    if not out:
        raise ValueError("no operations found")
    return out


def merge(old: list[dict], new: list[Operation]) -> tuple[list[dict], dict]:
    """Re-import keeps the user's corrections and reports what changed."""
    before = {o.key: o for o in map(Operation.model_validate, old)}
    result, added, changed = {}, [], []
    for op in new:
        prior = before.get(op.key)
        if not prior:
            added.append(op.key)
        else:
            if (prior.parameters, prior.body_fields) != (op.parameters, op.body_fields):
                changed.append(op.key)
            op = op.model_copy(update={k: getattr(prior, k)
                                       for k in ("category", "excluded", "resource_ids", "template")})
        result[op.key] = op
    removed = [k for k, o in before.items() if k not in result and not o.manual]
    result |= {k: o for k, o in before.items() if o.manual and k not in result}
    return [o.model_dump() for o in result.values()], {"added": added, "changed": changed, "removed": removed}
