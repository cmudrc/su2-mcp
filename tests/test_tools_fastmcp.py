"""FastMCP integration coverage for SU2 tool registration and execution flow."""

from __future__ import annotations

import pytest
from fastmcp import Client

from su2_mcp.fastmcp_server import build_server


@pytest.mark.anyio()
async def test_fastmcp_server_supports_tool_discovery() -> None:
    """The FastMCP surface exposes expected SU2 tool names."""
    app = build_server()

    async with Client(app) as client:
        tools = await client.list_tools()

    tool_names = {tool.name for tool in tools}

    expected = {
        "ping",
        "create_su2_session",
        "close_su2_session",
        "get_session_info",
        "get_config_text",
        "parse_config",
        "update_config_entries",
        "set_mesh",
        "generate_mesh_from_step",
        "run_su2_solver",
        "generate_deformed_mesh",
        "get_su2_status",
        "list_result_files",
        "get_result_file_base64",
        "read_history_csv",
        "sample_surface_solution",
    }
    assert expected.issubset(tool_names)


@pytest.mark.anyio()
async def test_fastmcp_call_flow_for_session_lifecycle() -> None:
    """FastMCP call flow can create, inspect, and close SU2 sessions."""
    app = build_server()

    async with Client(app) as client:
        created = (await client.call_tool("create_su2_session", {})).data
        assert isinstance(created, dict)
        session_id = str(created["session_id"])

        info = (
            await client.call_tool("get_session_info", {"session_id": session_id})
        ).data
        closed = (
            await client.call_tool(
                "close_su2_session",
                {"session_id": session_id, "delete_workdir": True},
            )
        ).data

    assert isinstance(info, dict)
    assert isinstance(closed, dict)

    assert info["session_id"] == session_id
    assert closed["success"] is True


@pytest.mark.anyio()
async def test_fastmcp_invalid_session_surfaces_structured_error() -> None:
    """Missing sessions return a stable not_found payload through FastMCP."""
    app = build_server()

    async with Client(app) as client:
        payload = (
            await client.call_tool("get_session_info", {"session_id": "invalid"})
        ).data

    assert isinstance(payload, dict)
    assert payload["error"]["type"] == "not_found"
    assert "Unknown session_id" in payload["error"]["message"]
