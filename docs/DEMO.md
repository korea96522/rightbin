# Demo production notes

The 2:26 demo (`docs/demo.mp4`) is a real recording of the running app, not a mock.
Captions are rendered inside the page, so the video explains itself without narration.

## How it was made

1. `scripts/demo.py` seeds a demo database (`var/demo-build/demo.db`) with a week of synthetic
   timestamps and real verdicts (`scripts/seed_demo.py`).
2. Flask runs in-process on `127.0.0.1:5078`.
3. Playwright records the browser at 1440×900, 30 fps, while a scripted session types, clicks,
   scrolls and sets captions through `window.demoSay()` (available when the page is opened with
   `?demo=1`; a fake cursor is drawn so mouse movement is visible without a real pointer).
4. `ffmpeg` converts the WebM to H.264, prepends a title card and appends an end card (Pillow),
   and concatenates the three clips.

## Rerun it

```bash
pip install -r requirements-demo.txt
python3 -m playwright install chromium
python3 scripts/demo.py
```

(Headless Chromium needs the usual system libraries — `playwright install-deps` on a normal
machine. This build machine is minimal, so the libraries were unpacked into a local directory and
pointed at with `LD_LIBRARY_PATH`; that step is environment-specific, not part of the project.)

Outputs `docs/demo.mp4`. Duration target: 2–3 minutes (the hackathon's limit).

## Screenshots

```bash
python3 scripts/shots.py
```

Writes `docs/screenshots/01…10`. The script seeds a week of history before capturing the impact
view, so the charts are not empty.

## Notes for a public release

* The demo database is synthetic but every row is a verdict the engine actually produced.
* Captions are Korean; the Devpost write-up is English. If an English demo is wanted later, the
  captions live in `scripts/demo.py` (`say(...)` calls) and can be swapped without re-recording
  anything else.
