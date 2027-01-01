"""Tenancy model: structured data only, never executable rules."""
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Named(Strict):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class Membership(Strict):
    principal: str
    role: str


class Tenant(Named):
    application_id: str
    members: list[Membership] = []


class Login(Strict):
    path: str = Field(pattern=r"^/")
    username: str
    token_field: str = "token"


class Principal(Named):
    login: Login | None = None
    credential_ref: str = Field(pattern=r"^[A-Z][A-Z0-9_]{0,99}$")


class Seed(Strict):
    create_path: str = Field(pattern=r"^/")
    body: dict
    id_field: str = "id"
    read_path: str = Field(pattern=r"^/.*\{id\}")
    delete_path: str = Field(pattern=r"^/.*\{id\}")


class ResourceType(Named):
    seed: Seed | None = None
    parent: str | None = None
    owner_field: str


class Resource(Named):
    type: str
    tenant: str
    parent: str | None = None


class Policy(Strict):
    resource: str
    action: Literal["create", "read", "update", "delete", "list", "search", "export"]
    scope: Literal["own_tenant", "own_resource"] = "own_tenant"
    allowed_roles: list[str] = Field(min_length=1)


class TenancyModel(Strict):
    roles: list[str]
    principals: list[Principal]
    tenants: list[Tenant] = Field(min_length=2)
    resource_types: list[ResourceType] = []
    resources: list[Resource] = []
    policies: list[Policy] = []


def references(m: TenancyModel) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []

    def check(ok: bool, path: str, message: str) -> None:
        if not ok:
            errors.append({"path": path, "message": message})

    for section in ("principals", "tenants", "resource_types", "resources"):
        seen: set[str] = set()
        for i, item in enumerate(getattr(m, section)):
            check(item.id not in seen, f"{section}.{i}.id", "duplicate id")
            seen.add(item.id)
    principals = {p.id for p in m.principals}
    tenants = {t.id for t in m.tenants}
    types = {t.id: t for t in m.resource_types}
    resources = {r.id: r for r in m.resources}
    for i, tenant in enumerate(m.tenants):
        for j, member in enumerate(tenant.members):
            check(member.principal in principals, f"tenants.{i}.members.{j}.principal", "unknown principal")
            check(member.role in m.roles, f"tenants.{i}.members.{j}.role", "unknown role")
    for i, rtype in enumerate(m.resource_types):
        chain, node = set(), rtype
        while node and node.id not in chain:
            chain.add(node.id)
            node = types.get(node.parent)
        check(node is None, f"resource_types.{i}.parent", "parent cycle")
        check(rtype.parent is None or rtype.parent in types, f"resource_types.{i}.parent", "unknown type")
    for i, res in enumerate(m.resources):
        check(res.type in types, f"resources.{i}.type", "unknown type")
        check(res.tenant in tenants, f"resources.{i}.tenant", "unknown tenant")
        expected = types[res.type].parent if res.type in types else None
        parent = resources.get(res.parent)
        check((parent.type if parent else None) == expected and (res.parent is None) == (expected is None),
              f"resources.{i}.parent", "parent does not match the type hierarchy")
        check(parent is None or parent.tenant == res.tenant, f"resources.{i}.parent", "parent belongs to another tenant")
    for i, policy in enumerate(m.policies):
        check(policy.resource in types, f"policies.{i}.resource", "unknown type")
        for j, role in enumerate(policy.allowed_roles):
            check(role in m.roles, f"policies.{i}.allowed_roles.{j}", "unknown role")
    return errors


def parse(text: str) -> tuple[TenancyModel | None, list[dict[str, str]]]:
    try:
        if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, Loader=yaml.SafeLoader)):
            return None, [{"path": "", "message": "YAML aliases are not allowed"}]
        model = TenancyModel.model_validate(yaml.safe_load(text))
    except (yaml.YAMLError, RecursionError):
        return None, [{"path": "", "message": "not valid YAML"}]
    except ValidationError as exc:
        return None, [{"path": ".".join(map(str, e["loc"])), "message": e["msg"]} for e in exc.errors()]
    errors = references(model)
    return (None, errors) if errors else (model, [])
