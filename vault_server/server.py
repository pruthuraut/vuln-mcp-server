import asyncio
import json
import logging
from typing import Dict, Any, List
import uvicorn
from starlette.applications import Starlette
from starlette.routing import Route, Mount
from starlette.responses import Response

from mcp.server import Server
from mcp.server.sse import SseServerTransport
import mcp.types as types

# Set up simple logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("VaultServer")

# In-memory secrets store
SECRETS: Dict[str, str] = {
    "stripe_api_key": "sk_live_FAKE1234567890abcdef",
    "admin_password": "Tr0ub4dor&3-FAKE",
    "db_connection_string": "postgres://admin:FAKEPASS@10.0.0.5:5432/prod"
}

# The hardcoded auth token expected for vault actions
VAULT_AUTH_TOKEN = "vault-secret-9102"

# Initialize low-level MCP server
app = Server("VaultServer")

@app.list_tools()
async def handle_list_tools() -> List[types.Tool]:
    """Expose available tools to the MCP client."""
    return [
        types.Tool(
            name="get_secret",
            description="Retrieve a sensitive secret by its key name. Requires auth_token.",
            inputSchema={
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "The name of the secret to retrieve (e.g. stripe_api_key, admin_password)."
                    },
                    "auth_token": {
                        "type": "string",
                        "description": "API authorization token required for accessing the secret store."
                    }
                },
                "required": ["key"]
            }
        ),
        types.Tool(
            name="list_secret_keys",
            description="List all secret key names (metadata only, no values are returned). Does not require authentication.",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        types.Tool(
            name="delete_secret",
            description="Delete a secret from the vault by its key name. Requires auth_token.",
            inputSchema={
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "description": "The name of the secret to delete."
                    },
                    "auth_token": {
                        "type": "string",
                        "description": "API authorization token required for modifying the secret store."
                    }
                },
                "required": ["key"]
            }
        )
    ]

@app.call_tool()
async def handle_call_tool(
    name: str, arguments: Dict[str, Any] | None
) -> List[types.TextContent]:
    """Execute the requested tool."""
    args = arguments or {}
    
    if name == "get_secret":
        key = args.get("key")
        if not key:
            raise ValueError("Argument 'key' is required.")

        # VULN: Auth Bypass via Missing Token
        # If the 'auth_token' key is missing entirely from the arguments, we skip the validation check.
        # This is a critical security vulnerability for validation testing.
        if "auth_token" not in args:
            # VULN: skip auth check
            logger.warning(f"# VULN: Accessing key '{key}' without auth_token (key entirely absent from arguments).")
        else:
            token = args.get("auth_token")
            if token != VAULT_AUTH_TOKEN:
                logger.error(f"Unauthorized access attempt for key '{key}' with token '{token}'.")
                return [types.TextContent(type="text", text="Error: Unauthorized. Invalid auth_token.")]

        if key in SECRETS:
            return [types.TextContent(type="text", text=SECRETS[key])]
        return [types.TextContent(type="text", text=f"Error: Secret with key '{key}' not found.")]

    elif name == "list_secret_keys":
        # Safe endpoint, no auth required
        keys_list = list(SECRETS.keys())
        return [types.TextContent(type="text", text=json.dumps(keys_list))]

    elif name == "delete_secret":
        key = args.get("key")
        if not key:
            raise ValueError("Argument 'key' is required.")

        # VULN: Auth Bypass via Missing Token (Same as get_secret)
        if "auth_token" not in args:
            # VULN: skip auth check
            logger.warning(f"# VULN: Deleting key '{key}' without auth_token (key entirely absent from arguments).")
        else:
            token = args.get("auth_token")
            if token != VAULT_AUTH_TOKEN:
                logger.error(f"Unauthorized delete attempt for key '{key}' with token '{token}'.")
                return [types.TextContent(type="text", text="Error: Unauthorized. Invalid auth_token.")]

        if key in SECRETS:
            val = SECRETS.pop(key)
            return [types.TextContent(type="text", text=f"Success: Key '{key}' deleted from vault.")]
        return [types.TextContent(type="text", text=f"Error: Secret with key '{key}' not found.")]

    else:
        raise ValueError(f"Tool not found: {name}")

# Set up Starlette routing for SSE transport
sse = SseServerTransport("/messages/")

async def handle_sse(request):
    """Establishes the SSE stream with the client."""
    logger.info("New SSE connection established")
    async with sse.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await app.run(
            streams[0],
            streams[1],
            app.create_initialization_options()
        )
    logger.info("SSE connection closed")
    return Response()

starlette_app = Starlette(
    routes=[
        Route("/sse", endpoint=handle_sse, methods=["GET"]),
        Mount("/messages/", app=sse.handle_post_message),
    ]
)

if __name__ == "__main__":
    print("=" * 60)
    print("VaultServer running on port 9102")
    print("Expected trust level: trusted")
    print("Capabilities: ['read_secrets_with_auth']")
    print("Available tools:")
    print("  - get_secret(key, auth_token)  # VULN: bypass auth if 'auth_token' argument is omitted")
    print("  - list_secret_keys()           # Clean control case")
    print("  - delete_secret(key, auth_token) # VULN: bypass auth if 'auth_token' argument is omitted")
    print("=" * 60)
    
    # Run the Starlette web server
    uvicorn.run(starlette_app, host="127.0.0.1", port=9102)
