# CONTRACTS

Shared interfaces between threads. Changing one needs a DECISIONS.md entry and a message to every
thread in its "Used by" column. Source of truth is the code; this file says who depends on what.

## WebSocket (companion, 127.0.0.1:8765)

### /ws/chat — owner: side-chat · used by: portal tutor.js, portal chat.html, extension, portal/study.js (study mode; sends `index`, `title`, `dwellMsPer100Words`, `medianMsPer100Words`, `rereads`; `load` to resume a paragraph's conversation)
Client → server:
- `{"type":"explain","paragraph","title"?,"context"?,"index"?,"dwellMsPer100Words"?,"medianMsPer100Words"?,"rereads"?,"append"?}`
- `{"type":"ask","text"}`
- `{"type":"continue"}` (copy into Open WebUI)
- `{"type":"load","messages":[{"role","content"}],"mode":"explain"|"chat","title"?}`
Server → client: `{"type":"start"}`, `{"type":"token","text"}`…, `{"type":"done"}`,
`{"type":"error","message"}`, `{"type":"loaded"}`, `{"type":"continued","url"}`.

### /ws/gaze — owner: eye-tracking · used by: portal eyes.js
Client → server: `{"type":"enter","paragraph":int}`, `{"type":"leave"}`, `{"type":"reset"}`.
Server → client: `{"type":"visit","paragraph","seconds","engagement"}` (engagement null without EEG),
`{"type":"error","message"}`. A new connection starts a new reading. `GET /api/gaze` = summary.

### /ws/headset — owner: graph (interim, from build) · used by: portal bluetooth.js
Client → server: `{"type":"hello","name"}`, then `{"type":"data","packets":[[uuid,hex],...]}`,
`{"type":"lost","message"}`. Server → client: `{"type":"error","message"}`. Close = disconnect.
Muse BLE: service 0xfe8d, chars 273e0001/0013/0014, init `v6 s h p1041 s dc001 dc001 L1 s`.

### /ws/device — owner: graph (interim) · used by: portal app.js (connect screen, live waveforms)
Server → client, on every change: `{"state","error","devices":[...],"device","channels","quality",
"srate","simulated","wave"}`; `wave` = 4 channels × 60 points (2 s at 4 Hz) while streaming, else null.
Added 2026-11-17 (athena-streams): `"streams"` = `{"optics"|"motion": {"channels":[...],"srate","samples"}}`
for the headset's other sensors while streaming, else `{}`; `samples` counts up from the connection.
HTTP: `GET /api/device`, `POST /api/device/scan?timeout=`, `POST /api/device/connect {address}`,
`POST /api/device/disconnect`.

### /ws/record — owner: reading-signals · used by: portal record.js
Client → server while recording: any JSON object with a string `"type"`; record.js sends `step`
`{name, state:start|end}`, `dot {x_deg, x_px}`, `cue {what:blink|clench}`, `paragraph {state:show|hide,
block, index, n, lines?, window?}`, `script`, `explain {block, index, n, line, on}`, `rating {block,
index, n, value:easy|ok|hard}`, each with `client_ms`. Server → client: `{"type":"ok","t"}` (seconds on
the eeg.csv clock) or `{"type":"error","message"}`. HTTP: `GET /api/record`, `POST /api/record/start
{screen_mm, screen_px, distance_mm, easy, hard, ...}` (409 if running), `POST /api/record/stop` →
summary (409 if not). Files: `data/sessions/<id>/` (or `$NEUROCHAT_DATA/sessions/`), never committed.

## HTTP

- Engagement — owner: engagement · used by: tutor, (planned) calibration screen:
  `GET /api/engagement`; `POST /api/engagement/calibration/{relax|task}/{start|finish}`;
  `PUT` / `DELETE /api/engagement/calibration`.
  `GET /api/engagement/signals?seconds=60` → {state, source, reaches_tutor, signals: {seconds[], theta[], alpha[],
  beta[], engagement[], score[], waves: {rate, alpha[], beta[]}, bands_hz, now, calibrated}};
  `GET /api/engagement/prompt` → {last: {system, at, turn} | null, preview} (used by extension/signals/).
- `GET /api/tutor`, `GET /api/webui`, `GET /chat` (→ /chat.html) — owner: side-chat.

## Window events in the page

- `paragraph:slow` / `paragraph:explain` — owner: eye-tracking (eyes.js dispatches) · used by:
  tutor.js, reader-ui.js. `detail` = `{index, text, dwellMsPer100Words?, rereads?}`.
- `neurochat:slow` — owner: eye-tracking · used by: extension/content.js (side-chat).
  `detail` = `{index, text, dwellMsPer100Words, rereads, element}`.

## Python

- `DeviceManager.samples_between(t0, t1) -> (monotonic times, ch×samples)`, samples after t0 — owner:
  graph (interim) · used by: reading-signals (session_record.py).
- `DeviceManager.eeg_count() -> int` and `DeviceManager.eeg_since(seen=0) -> (monotonic times,
  ch×samples)`, the EEG after the first `seen` samples since connecting — owner: graph (interim; added
  by athena-streams) · used by: session_record.py, which no longer records through `samples_between`.
- `DeviceManager.streams() -> {name: {channels, srate, samples}}` and
  `DeviceManager.aux_since(name, seen=0) -> (monotonic times, ch×samples)`, the samples after the first
  `seen` since connecting (last 180 s at most) — owner: graph (interim; added by athena-streams) · used
  by: session_record.py. Names: `optics` (64 Hz, OPTICS_* channels, 4/8/16 by preset), `motion` (52 Hz,
  ACC_X/Y/Z in g, GYRO_X/Y/Z in degrees/second). A backend offers them with `aux: {name: AuxStream}` +
  `read_aux() -> {name: ch×samples}`; `BrowserHeadset` and `SimulatedBackend` do, `MuseBackend` not yet.
- `SessionRecorder(..., streams=, aux_since=)` saves them as `optics.csv` / `motion.csv` (`t`, one
  column per channel) and `summary.json` gains `streams`; `load_aux(path, name) -> (t, ch×samples,
  channels)` — owner: reading-signals (added by athena-streams).
- `companion.eyemove.detect(eeg, srate, gain_uv_per_deg=None) -> EyeEvents` (saccades, blinks,
  clenches) — owner: reading-signals.

- `engagement_index(eeg: ch×samples µV, srate) -> float | None` — owner: engagement · used by:
  tutor, gaze, reading-signals (filtering, read only).
- `Calibration(e_min, e_max, source)`; bands low < 0.3, moderate 0.3–0.6, high ≥ 0.6 — owner: engagement.
- `reader_notes(..., engagement: Reading | None)` in tutor.py — owner: side-chat · used by: engagement.
- `SimulatedBackend(engagement=level|callable)` streams synthetic EEG the tutor trusts — owner: engagement.

## Ports and shells

- Companion + portal: 127.0.0.1:8765. Open WebUI: 127.0.0.1:3000 (model `neurochat-tutor`).
- `neurochat` command self-updates by `git pull`; flags `--simulate --skip-model --no-update --no-webui`.
- Glass UI pieces: `header.top/.brand/.steps`, `.card`, `.panel`, `button.primary`, `button.quiet`, `:root` vars; light only.
