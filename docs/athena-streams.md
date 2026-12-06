# Athena optics and motion streams: notes on the changes

Draft branch `athena-streams`. It lets the Muse S Athena's other sensors reach the companion and
the recordings, next to the EEG, and fixes a sample-loss bug in live recordings. Nothing in the
tutor, study mode or the engagement score uses the new data yet.

## What changed

**The headset's other sensors are no longer dropped.** The vendored OpenMuse decoder
(`companion/device/athena_decode.py`) already parsed every sensor, but `browser.py` kept only
`["EEG"]`. Now:

| Stream   | Channels                                                   | Rate  | Units                                      |
| -------- | ---------------------------------------------------------- | ----- | ------------------------------------------ |
| `optics` | 16 with preset p1041 (`OPTICS_LO_NIR`, `OPTICS_RO_NIR`, …) | 64 Hz | arbitrary (the decoder's), fNIRS and PPG   |
| `motion` | `ACC_X/Y/Z`, `GYRO_X/Y/Z`                                  | 52 Hz | accelerometer in g, gyroscope in degrees/s |

The optics channel count depends on the headset preset (4, 8 or 16), so names and count are taken
from the first packet rather than hard-coded.

- `companion/device/backends.py`: `AuxStream(channels, srate)`. A backend may offer `aux` and
  `read_aux()`. `SimulatedBackend` streams made-up optics (a 1.1 Hz pulse on a steady level) and
  motion (a still head), so everything can be tried with `--simulate`.
- `companion/device/browser.py`: `BrowserHeadset` keeps OPTICS and ACCGYRO (`read_aux()`, `aux`),
  capped at 10 s if nothing reads them, like the EEG.
- `companion/device/manager.py`: `DeviceManager` keeps the last 180 s of each stream with arrival
  times. `streams()` lists what has arrived; `aux_since(name, seen)` returns the samples after the
  first `seen` since connecting. `GET /api/device` and `/ws/device` gain a `streams` field.
- `companion/session_record.py`: each recording folder now also holds `optics.csv` and
  `motion.csv` (`t` on the same clock as `eeg.csv`, one column per channel), `summary.json` gains
  `streams`, and `load_aux(path, name)` reads them back.

Backends without `read_aux` stream EEG exactly as before: today `MuseBackend` (the OpenMuse + LSL
path) and `RecordingBackend` (`--replay`, whose public Muse files hold EEG only), so `streams` stays
empty with those.

## Bug fix: live recordings lost about 5% of their EEG

A 12-second recording through the real app saved 2924 EEG rows where 3065 had arrived, and 3
timestamps ran backwards. The manager stamps each chunk backwards from when it arrived, and the
recorder asked for `samples_between(last pull, now)`, so the part of a chunk stamped before the
last pull was never written.

Fix: the recorder reads the EEG by sample count (`DeviceManager.eeg_count()` /
`eeg_since(seen)`), the same way it reads optics and motion, and a chunk that arrives in a burst is
stamped between the last sample and now so times never run backwards. The same check now saves
3067 of 3068 EEG rows, and every optics and motion sample. `window`, `eeg_between` and
`samples_between` are unchanged.

## Tests

9 new tests in `tests/test_browser_headset.py`, `tests/test_device_manager.py` and
`tests/test_session_record.py`: decoding optics and motion from OpenMuse's real p1041 packets,
reading by count with no skipped or repeated sample, the 180 s ring, a headset reconnecting
mid-recording, and a live recording that keeps every EEG sample. Full suite on the branch merged with `main` at 8f98e3c (#49–#52): 94 passed, 5 skipped (3 browser checks
that need Node Playwright, 2 that need `NEUROCHAT_BIRD_DATA`); `scripts/lint.sh` clean with ruff 0.17.6.

## How it relates to the engagement score

The engagement score is untouched. As a reminder of how it works (details in
[engagement.md](engagement.md)):

1. **Raw index.** The 4 EEG channels are band-passed 1–30 Hz with a 60 Hz notch, cut into 1 s
   epochs every 250 ms, and each epoch's FFT gives θ (4–7 Hz), α (7–11 Hz) and β (11–20 Hz) power.
   Epochs swinging more than 200 µV (blinks, jaw, movement) are dropped. Averaged over the last
   15 s and updated every second, engagement E = β / (α + θ), as in the NeuroChat paper.
2. **0–1 score.** E is scaled against the reader's own range, (E − E_min) / (E_max − E_min).
   With a calibration, E_min is the lowest score over about 2 minutes of relaxing and E_max the
   highest over about 2 minutes of a word-chain task. Without one, the range is the 5th–95th
   percentile of the last 3 minutes of this reading (after at least 30 s).
3. **Bands.** Under 0.3 is low, 0.3–0.6 moderate, 0.6 and up high. Each band adds instructions to
   Qwen's system prompt (shorter and story-like when low, more technical when high).
4. **Use.** The score only shapes how the tutor answers when the reader presses Explain or asks.
   It never prompts a question by itself, the reader never sees it, and the plain simulated
   headset's noise never reaches the tutor.

The motion stream is the first place this branch could help it: dropping EEG windows where the head
moved would make the score cleaner than the 200 µV threshold alone.

## Not done, and open

- `MuseBackend` (native Bluetooth through OpenMuse + LSL) still reads EEG only; OpenMuse wasn't
  installed where this was built, so its optics and motion stream names weren't checked.
- Nothing consumes the new streams. Possible next steps, each needing real recordings first:
  motion-based artifact rejection, PPG heart rate and HRV for break cues, fNIRS "effort" per
  paragraph.
- Optics and motion aren't in `.graph/SPEC.md`. Recording them is cheap and changes nothing for the
  reader, so the suggestion is to record them now (in time for the Phase 2 recording) and decide on
  using them after the Phase 1 go/stop.
- The edits touch files owned by `graph` (interim, `companion/device/`) and `reading-signals`
  (`companion/session_record.py`); requests are in their inboxes under `.graph/inbox/`.
