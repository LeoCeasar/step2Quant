"""Run the console: `python -m step2quant.web` (or the `step2quant-web` script)."""
from __future__ import annotations

import os


def main() -> None:
    import uvicorn

    host = os.environ.get("STEP2QUANT_WEB_HOST", "127.0.0.1")
    port = int(os.environ.get("STEP2QUANT_WEB_PORT", "8000"))
    uvicorn.run("step2quant.web.api:app", host=host, port=port, factory=False)


if __name__ == "__main__":
    main()
