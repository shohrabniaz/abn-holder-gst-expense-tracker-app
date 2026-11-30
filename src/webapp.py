"""Launcher for the GST expense tracker web app.

Retained for backward compatibility with the documented ``python -m src.webapp``
entry point. It now serves the FastAPI application in :mod:`src.main` via
uvicorn. Prefer ``python -m src.cli serve`` for more options.
"""
from __future__ import annotations


def main(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    uvicorn.run("src.main:app", host=host, port=port)


if __name__ == "__main__":
    main()
