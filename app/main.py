from __future__ import annotations

import os

import uvicorn
from dotenv import load_dotenv

from app.config import PROJECT_ROOT


def main() -> None:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    uvicorn.run(
        "app.api.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=False,
    )


if __name__ == "__main__":
    main()

