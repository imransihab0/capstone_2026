"""Tests for the tool registry and its translation into Gemini's dialect.

No network and no API key: these exercise schema translation and the dispatch
chokepoint, which is where a malformed tool declaration would otherwise only
show up as an opaque HTTP 400 at demo time.
"""

import pytest

from app.agent import gemini
from app.agent import tools as T


def test_every_declared_tool_is_wired_to_an_implementation():
    """A tool the model can see but we cannot run is a guaranteed dead turn."""
    for name in T.tool_names():
        result = T.dispatch("test-session", name, {})
        unwired = isinstance(result, dict) and "not wired to an implementation" in str(
            result.get("error", "")
        )
        assert not unwired, f"{name} is declared but not dispatched"


def test_translation_accepts_every_tool():
    declarations = gemini.to_function_declarations(T.TOOL_SPECS)
    assert len(declarations) == len(T.TOOL_SPECS)
    assert {d["name"] for d in declarations} == set(T.tool_names())


def test_the_live_sdk_validates_the_declarations():
    """Catches a bad schema here rather than as an HTTP 400 mid-demo."""
    from google.genai import types

    tool = types.Tool(function_declarations=gemini.to_function_declarations(T.TOOL_SPECS))
    assert len(tool.function_declarations) == len(T.TOOL_SPECS)


def test_types_are_uppercased_for_the_openapi_subset():
    declaration = gemini.to_function_declarations(
        [
            {
                "name": "t",
                "description": "d",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "a": {"type": "string"},
                        "b": {"type": "number"},
                        "c": {"type": "integer"},
                        "d": {"type": "boolean"},
                    },
                    "required": ["a"],
                },
            }
        ]
    )[0]
    kinds = {k: v["type"] for k, v in declaration["parameters"]["properties"].items()}
    assert kinds == {"a": "STRING", "b": "NUMBER", "c": "INTEGER", "d": "BOOLEAN"}
    assert declaration["parameters"]["required"] == ["a"]


def test_a_no_argument_tool_is_declared_without_a_parameters_block():
    """Gemini rejects an OBJECT schema that has no properties."""
    declaration = gemini.to_function_declarations(
        [{"name": "t", "description": "d", "parameters": {"type": "object", "properties": {}}}]
    )[0]
    assert "parameters" not in declaration


def test_unsupported_json_schema_keywords_are_dropped():
    declaration = gemini.to_function_declarations(
        [
            {
                "name": "t",
                "description": "d",
                "parameters": {
                    "type": "object",
                    "additionalProperties": False,
                    "$schema": "http://json-schema.org/draft-07/schema#",
                    "properties": {"a": {"type": "string", "default": "x", "pattern": "^a"}},
                },
            }
        ]
    )[0]
    assert set(declaration["parameters"]) <= {"type", "properties", "required"}
    assert set(declaration["parameters"]["properties"]["a"]) == {"type"}


def test_nested_arrays_of_objects_survive_translation():
    declaration = next(
        d
        for d in gemini.to_function_declarations(T.TOOL_SPECS)
        if d["name"] == "compare_input_offers"
    )
    listings = declaration["parameters"]["properties"]["listings"]
    assert listings["type"] == "ARRAY"
    assert listings["items"]["type"] == "OBJECT"
    assert "pack_unit" in listings["items"]["properties"]


def test_required_entries_that_name_no_property_are_pruned():
    declaration = gemini.to_function_declarations(
        [
            {
                "name": "t",
                "description": "d",
                "parameters": {
                    "type": "object",
                    "properties": {"a": {"type": "string"}},
                    "required": ["a", "ghost"],
                },
            }
        ]
    )[0]
    assert declaration["parameters"]["required"] == ["a"]


def test_an_unknown_tool_is_refused_and_the_whitelist_is_returned():
    result = T.dispatch("s", "rm_minus_rf", {"path": "/"})
    assert "Unknown tool" in result["error"]
    assert "convert_land_area" in result["available_tools"]


def test_invented_parameters_are_dropped_and_reported():
    """Silently ignoring a hallucinated argument would hide it from the trace."""
    result = T.dispatch(
        "s", "convert_land_area", {"amount": 2, "unit": "bigha", "plot_shape": "L"}
    )
    assert result["area_hectares"] == pytest.approx(0.267093, abs=1e-6)
    assert result["ignored_parameters"]["dropped"] == ["plot_shape"]


def test_missing_required_arguments_return_a_corrigible_error():
    """The model must be able to read the error and retry within the turn."""
    result = T.dispatch("s", "convert_land_area", {})
    assert "Bad arguments" in result["error"]
    assert "amount" in result["expected_parameters"]


def test_a_tool_exception_becomes_data_not_a_crash():
    result = T.dispatch("s", "convert_land_area", {"amount": -5, "unit": "bigha"})
    assert "error" in result
    assert "LandAreaError" in result["error"]


def test_destructive_deletion_requires_explicit_confirmation():
    """Invariant #4, enforced at the dispatcher rather than only in the prompt."""
    result = T.dispatch("s", "clear_farm_data", {"confirmed": False})
    assert result["status"] == "confirmation_required"
    assert T.dispatch("s", "clear_farm_data", {})["status"] == "confirmation_required"


def test_write_tools_are_all_real_tools():
    assert T.WRITE_TOOLS <= set(T.tool_names())


def test_arithmetic_tools_are_read_only():
    """Calculation must never be a side-effecting operation."""
    for name in (
        "convert_land_area",
        "scale_official_rate",
        "compare_input_offers",
        "cost_input_basket",
        "compute_financials",
    ):
        assert name not in T.WRITE_TOOLS


def test_tool_result_wrapping_produces_a_json_object():
    """Gemini requires a function response to be an object."""
    assert gemini._wrap_tool_result({"a": 1}) == {"a": 1}
    assert gemini._wrap_tool_result([1, 2]) == {"result": [1, 2]}
    assert gemini._wrap_tool_result("text") == {"result": "text"}


def test_unserialisable_tool_results_are_stringified_not_raised():
    class Opaque:
        pass

    wrapped = gemini._wrap_tool_result({"obj": Opaque()})
    assert isinstance(wrapped["result"], str)


def test_data_url_decoding_rejects_non_images():
    with pytest.raises(ValueError):
        gemini.decode_data_url("data:text/plain;base64,aGk=")
    with pytest.raises(ValueError):
        gemini.decode_data_url("https://example.com/leaf.jpg")


def test_data_url_decoding_returns_bytes_and_mime():
    # A 1x1 transparent GIF.
    payload = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
    data, mime = gemini.decode_data_url(payload)
    assert mime == "image/gif"
    assert data.startswith(b"GIF89a")
