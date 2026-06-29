"""Tool implementations for the MCP DevOps Server.

Each module here exposes plain Python functions that return JSON-serializable
dictionaries. The MCP server (``server/main.py``) wraps these functions with
``@mcp.tool()`` so they are discoverable by any MCP client. Keeping the logic
free of MCP imports makes the tools trivial to unit test offline.
"""
