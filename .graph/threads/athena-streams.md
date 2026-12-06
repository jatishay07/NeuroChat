# Thread: athena-streams

Owned by the `athena-streams` thread; only it edits this file.

## Registration

- **project thread:** local Claude Code session on a contributor's machine (RKarnik10), not a cloud project thread
- **node:** Reviewer done → waiting to open the PR (not pushed yet: the contributor wants to try it on a headset first)
- **task:** A1 (proposed, not in STATE.md yet): pass the Athena's optics (fNIRS/PPG) and motion sensors through next to the EEG, and save them in recordings
- **status:** active; built and tested locally on branch `athena-streams`, uncommitted
- **owns:** nothing claimed. Touches graph's interim `companion/device/` (backends.py, browser.py, manager.py, `__init__.py`) and reading-signals' `companion/session_record.py`, all additive, for the owners to accept or reject in the PR (requests in their inboxes). Tests added to tests/test_browser_headset.py, test_device_manager.py, test_session_record.py.
- **needs from others:** graph: register this thread, add A1 to the task graph or say no; reading-signals: accept or reject the recorder change; Atishay: is recording fNIRS/PPG/motion wanted before the Phase 1 go/stop (it is not in SPEC.md)?
- **has for others:** `DeviceManager.streams()` / `aux_since()`, `optics.csv` + `motion.csv` in every recording, `load_aux()`; fake optics and motion from `--simulate`

## State

- Node: Reviewer → PR pending. Branch `athena-streams` pushed 2026-12-06; no PR yet. Last: `[Tester] A1 merged with main 8f98e3c → no conflicts, 94 passed, 5 skipped (Playwright ×3, NEUROCHAT_BIRD_DATA ×2), lint clean with ruff 0.17.6 → Reviewer → ok → PR`.
- Retries: tester 0/3, reviewer 0/2.
- What changed: `BrowserHeadset.feed` used to keep only `parse_message(...)["EEG"]`; it now also keeps
  OPTICS and ACCGYRO (`read_aux()`, `aux`). `DeviceManager` keeps the last 180 s of each in a ring with
  arrival times (`streams()`, `aux_since(name, seen)`), and `status()` gains `streams`.
  `SessionRecorder` writes `<name>.csv` per sensor and `summary.json` gains `streams`.
  `SimulatedBackend` streams made-up optics (1.1 Hz pulse) and motion (still head).
- Found from the fixture (OpenMuse's p1041 test data): optics = 16 channels at 64 Hz, 1 sample per
  subpacket; motion = 6 channels at 52 Hz (ACC in g, GYRO in degrees/second), 3 samples per subpacket.
- Not done: `MuseBackend` (the OpenMuse + LSL path) still reads EEG only; OpenMuse is not installed
  here, so its optics/motion stream names could not be checked. Nothing uses the new sensors yet
  (no motion artifact rejection, no fNIRS effort, no heart rate): those need real recordings first.
- Messages to graph and reading-signals are in their inbox files only; the direct thread messages go
  out when the branch is pushed.
- Open questions:
  1. For Atishay: optics and motion are not in SPEC.md. Recommended: accept recording them now
     (cheap, no behaviour change for the reader) so the Phase 2 recording captures them; decide on
     using them after Phase 1.
  2. For reading-signals: eeg.csv lost about 5% of its samples in a live recording; fixed here by
     pulling the EEG by count (`eeg_count()` / `eeg_since(seen)`), theirs to accept or reject (see
     their inbox).
