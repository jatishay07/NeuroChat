"""A headset the browser connected with Web Bluetooth.

The portal talks to the Muse S Athena itself (Chrome and Edge can, on macOS,
Windows and Android) and forwards the raw Bluetooth packets over /ws/headset.
This decodes them with OpenMuse's parser: the EEG, and next to it the optics
(the fNIRS and PPG light channels) and the motion sensors. It's how the headset
works when the companion runs in Docker, which can't reach Bluetooth, and it
needs no OpenMuse, bleak or LSL install.
"""

from __future__ import annotations

from datetime import datetime
from datetime import UTC

import numpy as np

from .athena_decode import ACCGYRO_CHANNELS
from .athena_decode import parse_message
from .athena_decode import select_optics_channels
from .backends import AuxStream
from .backends import BackendError
from .backends import DeviceInfo
from .backends import EEG_CHANNELS
from .backends import EEG_SRATE
from .backends import MOTION_SRATE
from .backends import OPTICS_SRATE

# The Athena sends the 4 EEG sensors first, then aux channels.
N_EEG = len(EEG_CHANNELS)
PENDING_SECONDS = 10  # drop the oldest if nothing reads for this long
MAX_PENDING = int(EEG_SRATE * PENDING_SECONDS)
# The decoder's name for each of the other sensors → ours, and its rate.
AUX_SENSORS = {
    "OPTICS": ("optics", OPTICS_SRATE),
    "ACCGYRO": ("motion", MOTION_SRATE),
}


def _in_order(subpackets: list) -> list:
    return sorted(
        subpackets,
        key=lambda s: (
            s["pkt_time_raw"],
            s["pkt_index"],
            s["subpkt_index"] or 0,
        ),
    )


class BrowserHeadset:
    """Implements the Backend protocol for one Web Bluetooth session; the
    browser feeds it.
    """

    channels = EEG_CHANNELS
    srate = EEG_SRATE
    simulated = False

    def __init__(self):
        self._pending: list[np.ndarray] = []
        self._n_pending = 0
        # The other sensors, each listed when its first packet arrives: how
        # many optics channels there are depends on the headset's preset.
        self.aux: dict[str, AuxStream] = {}
        self._aux_pending: dict[str, list[np.ndarray]] = {}
        self.closed = False

    def feed(self, packets: list) -> None:
        """Decode [uuid, hex] pairs, one per Bluetooth notification, in arrival
        order.
        """
        ts = datetime.now(UTC).isoformat()
        for item in packets:
            try:
                uuid, hexdata = item
                parsed = parse_message(f"{ts}\t{uuid}\t{hexdata}")
            except (TypeError, ValueError):
                continue  # one bad packet shouldn't end the session
            for sub in _in_order(parsed["EEG"]):
                chunk = np.asarray(sub["data"], dtype=float)[
                    :, :N_EEG
                ].T  # channels × samples
                self._pending.append(chunk)
                self._n_pending += chunk.shape[1]
            for sensor, (name, srate) in AUX_SENSORS.items():
                for sub in _in_order(parsed[sensor]):
                    self._feed_aux(name, srate, sub["data"])
        while self._n_pending > MAX_PENDING and self._pending:
            self._n_pending -= self._pending.pop(0).shape[1]

    def _feed_aux(self, name: str, srate: float, data) -> None:
        chunk = np.asarray(data, dtype=float).T  # channels × samples
        stream = self.aux.get(name)
        if stream is None:
            channels = (
                select_optics_channels(len(chunk))
                if name == "optics"
                else ACCGYRO_CHANNELS
            )
            stream = self.aux[name] = AuxStream(tuple(channels), srate)
        if len(chunk) != len(stream.channels):
            return  # a different layout mid-session: keep the first
        pending = self._aux_pending.setdefault(name, [])
        pending.append(chunk)
        limit = srate * PENDING_SECONDS
        while sum(c.shape[1] for c in pending) > limit:
            pending.pop(0)

    async def scan(self, timeout: float) -> list[DeviceInfo]:
        return []

    async def connect(self, address: str) -> None:
        pass

    async def disconnect(self) -> None:
        self.closed = True

    def read(self) -> np.ndarray:
        if self.closed:
            raise BackendError("The browser lost the headset.")
        if not self._pending:
            return np.empty((N_EEG, 0))
        out = np.concatenate(self._pending, axis=1)
        self._pending, self._n_pending = [], 0
        return out

    def read_aux(self) -> dict[str, np.ndarray]:
        """New optics and motion samples since the last call, by sensor name,
        channels × samples.
        """
        out = {
            name: np.concatenate(chunks, axis=1)
            for name, chunks in self._aux_pending.items()
            if chunks
        }
        self._aux_pending = {}
        return out
