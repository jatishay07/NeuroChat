import asyncio

import numpy as np
import pytest

from companion.device import BackendError
from companion.device import DeviceManager
from companion.device import manager as manager_mod
from companion.device import SimulatedBackend


def run(coro):
    return asyncio.run(coro)


async def wait_for(pred, timeout=4.0):
    end = asyncio.get_running_loop().time() + timeout
    while not pred():
        if asyncio.get_running_loop().time() > end:
            raise AssertionError("condition not met in time")
        await asyncio.sleep(0.05)


def test_scan_connect_stream_and_disconnect():
    async def go():
        m = DeviceManager(SimulatedBackend())
        devices = await m.scan(timeout=0.1)
        assert [d.address for d in devices] == ["SIM-0001"]
        await m.connect("SIM-0001")
        await wait_for(lambda: m.state == "streaming")
        await wait_for(lambda: "unknown" not in m.quality)
        assert m.quality == ["good"] * 4
        assert m.measured_srate == pytest.approx(256, rel=0.15)
        assert m.window(1.0).shape == (4, 256)
        await m.disconnect()
        assert m.state == "idle" and m.device is None

    run(go())


def test_flat_sensor_is_reported():
    async def go():
        m = DeviceManager(SimulatedBackend(bad_channel="AF8"))
        await m.scan(timeout=0.1)
        await m.connect("SIM-0001")
        await wait_for(lambda: "unknown" not in m.quality)
        assert m.quality == ["good", "good", "flat", "good"]
        await m.disconnect()

    run(go())


def test_connect_to_unknown_address_sets_error():
    async def go():
        m = DeviceManager(SimulatedBackend())
        with pytest.raises(BackendError):
            await m.connect("NOPE")
        assert m.state == "error" and "NOPE" in m.error

    run(go())


class DyingBackend(SimulatedBackend):
    """Streams briefly, then goes silent, like a headset walking out of range."""

    def read(self):
        data = super().read()
        if self._sent > 64:
            return np.empty((4, 0))
        return data


def test_lost_signal_is_detected(monkeypatch):
    monkeypatch.setattr(manager_mod, "STALL_SECONDS", 0.5)

    async def go():
        m = DeviceManager(DyingBackend())
        await m.scan(timeout=0.1)
        await m.connect("SIM-0001")
        await wait_for(lambda: m.state == "error")
        assert "Lost the headset signal" in m.error

    run(go())


def test_subscribers_get_status_updates():
    async def go():
        m = DeviceManager(SimulatedBackend())
        q = m.subscribe()
        assert (await q.get())["state"] == "idle"
        await m.scan(timeout=0.1)
        states = []
        while not q.empty():
            states.append((await q.get())["state"])
        assert states[:2] == ["scanning", "idle"]

    run(go())


def test_eeg_between_returns_samples_from_a_time_span():
    async def go():
        import time

        m = DeviceManager(SimulatedBackend())
        await m.scan(timeout=0.1)
        await m.connect("SIM-0001")
        await wait_for(lambda: m.state == "streaming")
        t0 = time.monotonic()
        await asyncio.sleep(1.0)
        t1 = time.monotonic()
        span = m.eeg_between(t0, t1)
        assert (
            span.shape[0] == 4 and 128 < span.shape[1] < 384
        )  # about 1 s at 256 Hz
        assert m.eeg_between(t1 + 10, t1 + 20).shape[1] == 0
        await m.disconnect()

    run(go())


def test_eeg_is_read_by_count_and_times_never_run_backwards(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(manager_mod.time, "monotonic", lambda: clock[0])
    m = DeviceManager(SimulatedBackend())
    assert m.eeg_count() == 0 and m.eeg_since()[1].shape == (4, 0)
    sent = 0
    for step, n in ((0.1, 26), (0.1, 25), (0.05, 100), (0.1, 26)):  # a burst
        clock[0] += step
        m._append(np.tile(np.arange(sent, sent + n, dtype=float), (4, 1)))
        sent += n
    assert m.eeg_count() == sent
    times, eeg = m.eeg_since(26)
    assert list(eeg[0]) == list(range(26, sent))
    assert times[-1] == clock[0] and (np.diff(times) > 0).all()
    assert m.eeg_since(sent)[0].size == 0


class CountingBackend(SimulatedBackend):
    """Its optics count up, so a repeated or skipped sample shows."""

    def read_aux(self):
        out = super().read_aux()
        if "optics" in out:
            n = out["optics"].shape[1]
            first = self._aux_sent["optics"] - n
            out["optics"] = np.tile(
                np.arange(first, first + n, dtype=float), (16, 1)
            )
        return out


def test_other_sensors_are_kept_and_read_by_count():
    async def go():
        m = DeviceManager(CountingBackend())
        assert m.streams() == {} and m.status()["streams"] == {}
        await m.scan(timeout=0.1)
        await m.connect("SIM-0001")
        await wait_for(lambda: len(m.streams()) == 2)
        info = m.streams()
        assert len(info["optics"]["channels"]) == 16
        assert info["optics"]["srate"] == 64.0
        assert info["motion"]["channels"][:3] == ["ACC_X", "ACC_Y", "ACC_Z"]
        assert info["motion"]["srate"] == 52.0
        # Read the way the recorder does: whatever is new since the last count.
        seen, got = 0, []
        for _ in range(8):
            await asyncio.sleep(0.13)  # out of step with the 0.1 s poll
            times, data = m.aux_since("optics", seen)
            assert data.shape == (16, len(times))
            assert (np.diff(times) > 0).all()
            seen += len(times)
            got.append(data[0])
        values = np.concatenate(got)
        assert len(values) > 40  # about 1 s at 64 Hz
        assert values[0] == 0 and (np.diff(values) == 1).all()
        assert seen == m.streams()["optics"]["samples"]
        assert m.status()["streams"]["motion"]["samples"] > 20
        # A still head: gravity on Z.
        _, motion = m.aux_since("motion")
        assert motion[2].mean() == pytest.approx(1.0, abs=0.01)
        assert m.aux_since("nothing")[0].size == 0
        await m.disconnect()
        assert m.status()["streams"] == {}
        # A new connection starts counting again.
        await m.connect("SIM-0001")
        await wait_for(lambda: "optics" in m.streams())
        assert m.streams()["optics"]["samples"] < seen
        await m.disconnect()

    run(go())


def test_other_sensors_hold_only_the_last_buffer(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(manager_mod.time, "monotonic", lambda: clock[0])
    ring = manager_mod._Ring(SimulatedBackend.aux["motion"])
    n = 52
    for i in range(200):  # more than the 180 s buffer
        clock[0] += 1.0
        ring.append(np.tile(np.arange(i * n, (i + 1) * n, dtype=float), (6, 1)))
    assert ring.total == 200 * n
    times, data = ring.since(0)
    assert data.shape == (6, 180 * n) and data[0, -1] == 200 * n - 1
    times, data = ring.since(200 * n - 10)
    assert list(data[0]) == list(range(200 * n - 10, 200 * n))
    assert times[-1] == 1200.0 and (np.diff(times) > 0).all()
    assert ring.since(200 * n)[0].size == 0
    # A burst (3 s of samples 0.5 s after the last) keeps times increasing.
    clock[0] += 0.5
    ring.append(np.zeros((6, 3 * n)))
    times, _ = ring.since(200 * n - 10)
    assert times[-1] == 1200.5 and (np.diff(times) > 0).all()


class EegOnlyBackend(SimulatedBackend):
    read_aux = None  # like a backend written before the other sensors


def test_a_backend_with_only_eeg_still_streams():
    async def go():
        m = DeviceManager(EegOnlyBackend())
        await m.scan(timeout=0.1)
        await m.connect("SIM-0001")
        await wait_for(lambda: m.state == "streaming")
        await asyncio.sleep(0.3)
        assert m.streams() == {} and m.status()["streams"] == {}
        await m.disconnect()

    run(go())
