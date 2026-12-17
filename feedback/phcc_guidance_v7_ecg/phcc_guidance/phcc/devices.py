"""Medical device interfaces. Only the ECG device is sketched here; the pulse oximeter and BP monitor come later.

Nothing in this file talks to real hardware yet. NullEcg means "no device connected" and the saved record says so.
SimulatedEcg is for TESTING the saved-data format only: everything it produces is labelled simulated.
"""
import math

import numpy as np


class NullEcg:
    name, simulated = "none", False

    def connected(self) -> bool:
        return False

    def leads_connected(self) -> dict:
        return {}

    def recent(self, seconds: float):
        return None


class SimulatedEcg:
    """Generates a plausible-looking 3-lead trace (72 beats per minute). NOT a measurement."""
    name, simulated = "simulated", True
    rate_hz = 250

    def connected(self) -> bool:
        return True

    def leads_connected(self) -> dict:
        return {"RA": True, "LA": True, "LL": True}

    def recent(self, seconds: float) -> dict:
        t = np.arange(0, seconds, 1 / self.rate_hz)
        beat = 60.0 / 72
        phase = (t % beat) / beat
        g = lambda c, w, a: a * np.exp(-((phase - c) ** 2) / (2 * w ** 2))
        lead2 = g(0.16, 0.025, 0.12) + g(0.37, 0.008, -0.12) + g(0.40, 0.010, 1.0) + g(0.43, 0.010, -0.2) + g(0.65, 0.05, 0.25)
        lead2 = lead2 + np.random.default_rng(0).normal(0, 0.01, len(t))
        lead1 = 0.6 * lead2
        return {"sample_rate_hz": self.rate_hz, "units": "mV (simulated)", "duration_s": seconds,
                "leads": {"I": [round(float(x), 4) for x in lead1], "II": [round(float(x), 4) for x in lead2],
                          "III": [round(float(x), 4) for x in lead2 - lead1]}}


def make_ecg(cfg):
    return SimulatedEcg() if cfg.use_simulated_ecg else NullEcg()
