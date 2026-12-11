import asyncio
import os
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv
from fastmcp import Client

os.umask(0o077)
load_dotenv(Path(__file__).with_name(".env"))

from kroger_mcp.server import create_server


async def main():
    async with Client(create_server()) as client:
        start = (await client.call_tool("start_authentication", {})).data
        if not start.get("auth_url"):
            raise SystemExit(start["message"])
        print("Open this link in your browser and sign in to Kroger:")
        print(start["auth_url"], flush=True)
        callback = getpass("Paste the full callback URL here: ").strip()
        result = (await client.call_tool(
            "complete_authentication", {"redirect_url": callback}
        )).data
        print(result["message"])
        return 0 if result.get("success") else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
