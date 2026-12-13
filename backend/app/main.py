from fastapi import FastAPI
from fastapi_mcp import FastApiMCP

from app.api.v1.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")
app.include_router(api_router)

mcp = FastApiMCP(
    app,
    name="BackendMCPServer",
    description="MCP server exposing the FastAPI endpoints and database operations.",
)
# FastAPI-MCP 0.4.0 passes description as the MCP SDK's positional version argument.
mcp.server.version = app.version
mcp.server.instructions = mcp.description
mcp.mount_http()