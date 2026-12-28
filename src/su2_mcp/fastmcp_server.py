"""FastMCP server factory for SU2 tooling."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from fastmcp import FastMCP

from . import tools

APP_NAME = "su2-mcp"
APP_INSTRUCTIONS = (
    "Expose SU2 session lifecycle, configuration, solver, and results "
    "management tools using FastMCP. Create a session first, then operate "
    "on its config, runs, and outputs."
)


def _server_version() -> str:
    """Return the package version, falling back to a development marker."""
    try:
        return version("su2-mcp")
    except PackageNotFoundError:
        return "0.0.0-dev"


def build_server() -> FastMCP:
    """Construct a FastMCP server with all SU2 tools registered."""
    server = FastMCP(
        APP_NAME,
        instructions=f"{APP_INSTRUCTIONS} Version: {_server_version()}.",
    )
    for tool in (
        tools.ping,
        tools.create_su2_session,
        tools.close_su2_session,
        tools.get_session_info,
        tools.get_config_text,
        tools.parse_config,
        tools.update_config_entries,
        tools.set_mesh,
        tools.generate_mesh_from_step,
        tools.analyze_mesh,
        tools.run_su2_solver,
        tools.generate_deformed_mesh,
        tools.get_su2_status,
        tools.list_result_files,
        tools.get_result_file_base64,
        tools.read_history_csv,
        tools.sample_surface_solution,
    ):
        server.tool(tool)
    return server


__all__ = ["APP_INSTRUCTIONS", "APP_NAME", "build_server"]
