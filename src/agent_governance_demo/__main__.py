from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "agent_governance_demo.app:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "0") == "1",
    )


if __name__ == "__main__":
    main()
