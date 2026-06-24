from __future__ import annotations

import json
import queue
import random
import threading
import time
from dataclasses import asdict, dataclass
from typing import Iterator, Optional

try:
    import serial  # type: ignore
except Exception:  # pragma: no cover
    serial = None


@dataclass(frozen=True)
class TurbiditySample:
    ts: float
    ms: int
    count: int
    window_ms: int
    rate_hz: float
    quality: str

    def to_json(self) -> str:
        return json.dumps(asdict(self), separators=(",", ":"))


class SampleStream:
    def __init__(self) -> None:
        self._q: "queue.Queue[TurbiditySample]" = queue.Queue(maxsize=5000)
        self._latest: Optional[TurbiditySample] = None

    def push(self, sample: TurbiditySample) -> None:
        self._latest = sample
        try:
            self._q.put_nowait(sample)
        except queue.Full:
            # drop oldest by clearing a little
            for _ in range(50):
                try:
                    self._q.get_nowait()
                except queue.Empty:
                    break
            try:
                self._q.put_nowait(sample)
            except queue.Full:
                pass

    def latest(self) -> Optional[TurbiditySample]:
        return self._latest

    def iter_samples(self) -> Iterator[TurbiditySample]:
        while True:
            yield self._q.get()


def parse_turb_line(line: str) -> Optional[tuple[int, int, int, float]]:
    # Expected: TURB,<ms>,<count>,<window_ms>,<rate_hz>
    line = line.strip()
    if not line or not line.startswith("TURB,"):
        return None
    parts = line.split(",")
    if len(parts) < 5:
        return None
    try:
        ms = int(float(parts[1]))
        count = int(float(parts[2]))
        window_ms = int(float(parts[3]))
        rate_hz = float(parts[4])
    except ValueError:
        return None
    return ms, count, window_ms, rate_hz


def start_serial_thread(
    *,
    port: str,
    baud: int,
    window_ms_hint: int,
    classify_fn,
    out: SampleStream,
) -> threading.Thread:
    if serial is None:
        raise RuntimeError("pyserial is not available. Install backend/requirements.txt.")

    def run() -> None:
        while True:
            try:
                with serial.Serial(port, baud, timeout=1) as ser:  # type: ignore[attr-defined]
                    ser.reset_input_buffer()
                    while True:
                        raw = ser.readline()
                        if not raw:
                            continue
                        try:
                            line = raw.decode("utf-8", errors="ignore")
                        except Exception:
                            continue
                        parsed = parse_turb_line(line)
                        if not parsed:
                            continue
                        ms, count, window_ms, rate_hz = parsed
                        sample = TurbiditySample(
                            ts=time.time(),
                            ms=ms,
                            count=count,
                            window_ms=window_ms or window_ms_hint,
                            rate_hz=rate_hz,
                            quality=classify_fn(rate_hz),
                        )
                        out.push(sample)
            except Exception:
                time.sleep(1.0)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t


def start_simulator_thread(
    *,
    window_ms: int,
    classify_fn,
    out: SampleStream,
) -> threading.Thread:
    def run() -> None:
        base = 2.0
        drift = 0.0
        while True:
            drift += random.uniform(-0.2, 0.2)
            drift = max(-2.0, min(25.0, drift))
            rate_hz = max(0.0, base + drift + random.uniform(-0.3, 0.3))
            count = int(rate_hz * (window_ms / 1000.0))
            sample = TurbiditySample(
                ts=time.time(),
                ms=int((time.time() * 1000) % 2_000_000_000),
                count=count,
                window_ms=window_ms,
                rate_hz=rate_hz,
                quality=classify_fn(rate_hz),
            )
            out.push(sample)
            time.sleep(window_ms / 1000.0)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t

