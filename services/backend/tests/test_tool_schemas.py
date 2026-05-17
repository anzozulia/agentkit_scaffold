"""AI-04 / Pitfall #5 — generated JSON schemas reject banned constructs.

Run via: docker compose exec -T backend uv run pytest tests/test_tool_schemas.py -x
Make target: `make test-tool-schemas` (Phase 5 plan 05-07 added this target).

Banned constructs (per CLAUDE.md "Tool input models use concrete typed fields"):
  - additionalProperties: true (Pydantic extra='allow' or default)
  - "type": "object" without "properties" (anonymous Dict[str, Any])
  - bare "type": "array" without "items" (bare list)
  - "anyOf"/"oneOf" with 3+ branches (Optional[Union[A,B,C]])

Phase 7.3 additions:
  - test_no_tool_input_schema_contains_identity_or_renamed_field — guards
    against the LLM passing customer_id / customer_name / user_id / user_name
    / q / *_price_cents through any tool schema (ROADMAP-3 + ROADMAP-8 invariant).
  - test_list_my_orders_has_zero_input_properties — pins the rename + zero-arg
    semantics (ROADMAP-7.3-3).

Populated in plan 05-07 (Wave 3). Depends on plan 05-04 (Wave 2) for the
function_tool definitions in app.crm_tools.{order,catalog,returns}.
"""
from __future__ import annotations

from typing import Any

import pytest

# Import every function_tool module so the @function_tool decorator runs.
import app.crm_tools.catalog
import app.crm_tools.customer
import app.crm_tools.order
import app.crm_tools.returns


def _walk(schema: Any, path: str = "$") -> Any:
    """Yield (path, node) for every dict node in a JSON schema."""
    if isinstance(schema, dict):
        yield path, schema
        for k, v in schema.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(schema, list):
        for i, v in enumerate(schema):
            yield from _walk(v, f"{path}[{i}]")


def _collect_function_tools(module: Any) -> list[Any]:
    """Find every FunctionTool object exposed at module level."""
    from agents import FunctionTool  # type from openai-agents 0.15
    out: list[Any] = []
    for name in dir(module):
        obj = getattr(module, name)
        if isinstance(obj, FunctionTool):
            out.append(obj)
    return out


ALL_TOOLS = [
    *_collect_function_tools(app.crm_tools.order),
    *_collect_function_tools(app.crm_tools.catalog),
    *_collect_function_tools(app.crm_tools.returns),
    *_collect_function_tools(app.crm_tools.customer),
]
# Sanity — Quick-260517-k7a: 9 base + place_order (in order.py) +
# get_my_customer_info (in customer.py) = 11.
assert len(ALL_TOOLS) == 11, (
    f"Expected 11 function_tools (9 base + 2 quick-260517-k7a); got {len(ALL_TOOLS)}: "
    f"{[t.name for t in ALL_TOOLS]}"
)


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_additional_properties_true(tool: Any) -> None:
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if "additionalProperties" in node and node["additionalProperties"] is True:
            pytest.fail(
                f"{tool.name} has additionalProperties:true at {path} — "
                f"add model_config = ConfigDict(extra='forbid') to the input model.",
            )


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_anonymous_dict(tool: Any) -> None:
    """Banned: type='object' without 'properties' (anonymous Dict[str, Any])."""
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if node.get("type") == "object" and "properties" not in node:
            # Allow $ref-only nodes
            if "$ref" in node or "allOf" in node:
                continue
            pytest.fail(
                f"{tool.name} has anonymous object at {path} — "
                f"replace Dict[str, Any] with a concrete Pydantic model.",
            )


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_bare_array(tool: Any) -> None:
    """Banned: type='array' without 'items' (bare list)."""
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        if node.get("type") == "array" and "items" not in node:
            pytest.fail(
                f"{tool.name} has bare array at {path} — "
                f"replace bare `list` with `list[ConcreteType]`.",
            )


@pytest.mark.parametrize("tool", ALL_TOOLS, ids=lambda t: t.name)
def test_tool_schema_no_3plus_anyof(tool: Any) -> None:
    """Banned: anyOf/oneOf with 3+ branches (Optional[Union[A,B,C]]).

    Allowed: 2-branch nullable shorthand (`T | None` produces anyOf:[T, null]).
    """
    schema = tool.params_json_schema
    for path, node in _walk(schema):
        for key in ("anyOf", "oneOf"):
            branches = node.get(key, [])
            if isinstance(branches, list) and len(branches) >= 3:
                pytest.fail(
                    f"{tool.name} has {key} with {len(branches)} branches at "
                    f"{path} — banned per CLAUDE.md 'no Optional[Union[A,B,C]]'.",
                )


# ---- Phase 7.3 invariants -------------------------------------------------

def test_no_tool_input_schema_contains_identity_or_renamed_field() -> None:
    """Phase 7.3 ROADMAP-3 + ROADMAP-8: forbidden property names in tool schemas.

    The LLM cannot pass identity fields (Spoofing prevention) nor the dropped
    ``q`` parameter, nor the legacy ``*_price_cents`` parameter names.
    """
    forbidden = {
        "customer_id", "customer_name", "user_id", "user_name",
        "q", "min_price_cents", "max_price_cents",
    }
    for tool in ALL_TOOLS:
        props = (tool.params_json_schema or {}).get("properties", {}) or {}
        leak = forbidden & set(props.keys())
        assert not leak, (
            f"Tool {tool.name!r} input schema leaked forbidden property "
            f"name(s): {leak}; full props: {sorted(props.keys())}"
        )


def test_list_my_orders_has_zero_input_properties() -> None:
    """Phase 7.3 ROADMAP-7.3-3: list_my_orders is the renamed
    list_orders_for_customer with NO arguments (identity bound implicitly via ctx).
    """
    matches = [t for t in ALL_TOOLS if t.name == "list_my_orders"]
    assert len(matches) == 1, (
        f"list_my_orders missing; got names: {[t.name for t in ALL_TOOLS]}"
    )
    props = (matches[0].params_json_schema or {}).get("properties", {}) or {}
    assert props == {}, (
        f"list_my_orders should have zero input fields; got {sorted(props)}"
    )

    # And the old name is gone.
    old = [t for t in ALL_TOOLS if t.name == "list_orders_for_customer"]
    assert old == [], (
        "list_orders_for_customer should be renamed to list_my_orders"
    )
