"""Entry point and helpers for the SU2 MCP FastMCP server."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from typing import Any, Literal

from fastmcp import FastMCP

from su2_mcp.fastmcp_server import APP_INSTRUCTIONS, APP_NAME, build_server

Transport = Literal["stdio", "sse", "streamable-http"]
TransportInput = Literal["stdio", "sse", "streamable-http", "http"]

TRANSPORT_CHOICES: tuple[TransportInput, ...] = (
    "stdio",
    "sse",
    "streamable-http",
    "http",
)


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser for running the SU2 MCP server."""
    parser = argparse.ArgumentParser(description="Run the SU2 MCP server.")
    parser.add_argument(
        "--transport",
        choices=list(TRANSPORT_CHOICES),
        default="stdio",
        help="Transport to expose (default: stdio).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind for HTTP transports (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to bind for HTTP transports (default: 8000).",
    )
    parser.add_argument(
        "--path",
        default="/mcp",
        help="Base HTTP path for the standard HTTP transport (default: /mcp).",
    )
    parser.add_argument(
        "--streamable-http-path",
        default="/mcp",
        help="Path for the streamable HTTP transport (default: /mcp).",
    )
    parser.add_argument(
        "--sse-path",
        default="/sse",
        help="Path for the SSE transport (default: /sse).",
    )
    return parser


def create_app() -> FastMCP:
    """Build a FastMCP application with all SU2 tools registered."""
    return build_server()


def _resolve_transport(transport: TransportInput) -> Transport:
    """Map CLI transport input into a FastMCP transport value."""
    if transport == "http":
        return "streamable-http"
    if transport in ("stdio", "sse", "streamable-http"):
        return transport
    msg = f"Unsupported transport: {transport!s}"
    raise ValueError(msg)


def main(argv: Sequence[str] | None = None) -> int:
    """Run the SU2 MCP server with CLI-selected transport settings."""
    raw = list(argv) if argv is not None else __import__("sys").argv[1:]
    if raw and raw[0] == "check-runtime":
        from su2_mcp.runtime_check import print_runtime_report

        print_runtime_report()
        return 0

    parser = build_parser()
    args = parser.parse_args(argv)

    resolved_transport = _resolve_transport(args.transport)
    streamable_path = (
        args.path if args.transport == "http" else args.streamable_http_path
    )
    server = create_app()

    transport_kwargs: dict[str, Any] = {}
    if resolved_transport != "stdio":
        transport_kwargs["host"] = args.host
        transport_kwargs["port"] = args.port
    if resolved_transport == "sse":
        transport_kwargs["path"] = args.sse_path
    elif resolved_transport == "streamable-http":
        transport_kwargs["path"] = streamable_path

    server.run(transport=resolved_transport, **transport_kwargs)
    return 0


APP = create_app()

__all__ = [
    "APP",
    "APP_INSTRUCTIONS",
    "APP_NAME",
    "TRANSPORT_CHOICES",
    "build_parser",
    "create_app",
    "main",
]
