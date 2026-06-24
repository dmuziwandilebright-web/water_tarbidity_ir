# Digital Turbidity Monitoring (IR + LM393 + Web Dashboard)

Low-cost relative turbidity monitoring using an IR LM393 digital comparator module. The Arduino converts the digital pulse stream into a time-based “turbidity score” (pulse rate), a Python backend reads serial data, and a browser dashboard visualizes it live.

## 1) Hardware (typical)

- Arduino Uno
- IR LM393 comparator module (digital output `DO`)
- Water container (measurements are relative; keep geometry consistent)

Suggested wiring (adjust for your module):

- LM393 `VCC` → Arduino `5V`
- LM393 `GND` → Arduino `GND`
- LM393 `DO`  → Arduino `D2` (interrupt-capable)

Place emitter/receiver at ~90° to the water surface/beam path as you described, and keep distance/angle consistent during calibration.

## 2) Arduino firmware

Open `arduino/turbidity_counter/turbidity_counter.ino` in the Arduino IDE and upload.

The Arduino prints one CSV line per measurement window:

`TURB,<ms>,<count>,<window_ms>,<rate_hz>`

## 3) Python backend + dashboard

From `backend/`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py --port /dev/ttyACM0
```

Then open:

- `http://127.0.0.1:8000`

Notes:

- Set Arduino Serial Monitor (or any serial tool) to **115200 baud**. If you see random symbols like `P�P�Q�...`, the baud rate is wrong.
- Only one program can use the serial port at a time: **close Serial Monitor** before starting the Python backend.
- If you run from the repo root, use `python3 backend/app.py ...` (not `python app.py ...`).

### Options

- `--port`: serial device (e.g. `/dev/ttyACM0`, `/dev/ttyUSB0`, `COM3`)
- `--baud`: default `115200`
- `--window`: expected Arduino window (ms). Used for display only.
- `--simulate`: run without hardware (generates fake data)

## 4) Calibration (quick workflow)

Edit thresholds in `backend/calibration.py`:

- Collect a few minutes with **clear water** → note typical `rate_hz`
- Repeat with **moderately turbid** and **dirty**
- Set boundaries so categories match your samples

This project is intended for **relative turbidity trends**, not absolute NTU.
