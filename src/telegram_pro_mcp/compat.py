"""Compatibility shim supporting both mcp 2.x (MCPServer) and mcp 1.x (FastMCP)."""

from __future__ import annotations

try:
    from mcp.server.mcpserver import MCPServer  # mcp >= 2.0
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore[no-redef]  # mcp 1.x

__all__ = ["MCPServer"]
