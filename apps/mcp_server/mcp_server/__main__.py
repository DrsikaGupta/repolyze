from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run("apps.mcp_server.mcp_server.app:app", host="127.0.0.1", port=7337, reload=True)


if __name__ == "__main__":
    main()