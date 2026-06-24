from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from typing import AsyncIterator, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from calibration import DEFAULT_THRESHOLDS, classify
from serial_reader import SampleStream, start_serial_thread, start_simulator_thread


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def create_app(sample_stream: SampleStream) -> FastAPI:
    app = FastAPI(title="Turbidity Monitor", version="0.1.0")

    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "index.html"))

    @app.get("/api/thresholds")
    def thresholds() -> JSONResponse:
        return JSONResponse(
            {
                "clear_max_hz": DEFAULT_THRESHOLDS.clear_max_hz,
                "moderate_max_hz": DEFAULT_THRESHOLDS.moderate_max_hz,
            }
        )

    @app.get("/api/latest")
    def latest() -> JSONResponse:
        s = sample_stream.latest()
        if s is None:
            return JSONResponse({"ok": False, "sample": None})
        return JSONResponse({"ok": True, "sample": s.__dict__})

    @app.get("/events")
    async def events() -> StreamingResponse:
        async def gen() -> AsyncIterator[bytes]:
            loop = asyncio.get_running_loop()
            it = sample_stream.iter_samples()
            while True:
                sample = await loop.run_in_executor(None, next, it)
                yield f"data: {sample.to_json()}\n\n".encode("utf-8")

        return StreamingResponse(gen(), media_type="text/event-stream")

    return app


def main(argv: Optional[list[str]] = None) -> None:
    p = argparse.ArgumentParser(description="Turbidity serial reader + web dashboard")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port-http", type=int, default=8000)
    p.add_argument("--port", help="Serial port (e.g. /dev/ttyACM0, COM3)")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--window", type=int, default=1000, help="Expected Arduino window (ms)")
    p.add_argument("--simulate", action="store_true", help="Run without hardware")
    args = p.parse_args(argv)

    stream = SampleStream()

    if args.simulate:
        start_simulator_thread(window_ms=args.window, classify_fn=classify, out=stream)
    else:
        if not args.port:
            raise SystemExit("Missing --port (or use --simulate).")
        start_serial_thread(
            port=args.port,
            baud=args.baud,
            window_ms_hint=args.window,
            classify_fn=classify,
            out=stream,
        )

    app = create_app(stream)
    uvicorn.run(app, host=args.host, port=args.port_http, log_level="info")


if __name__ == "__main__":
    main()

