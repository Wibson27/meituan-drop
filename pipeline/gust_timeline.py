"""Timeline for the gust video (same interface as anim_timeline.Timeline): the drone holds at box 7-2 with the door open,
a gust from behind pushes it toward the door. Position and pitch come straight from gust_sim_<kind>.json (the wind.py model),
first with the default tune, then the tight tune. Sim time runs at half speed in the video."""
import json, math, os
import numpy as np

FPS = 30
SLOW = 0.5                       # sim seconds per video second
A0, A1 = 3.0, 13.0               # default-tune run in video time
B0, B1 = 14.5, 24.5              # tight-tune run
DUR = 28.0
HERE = os.path.dirname(os.path.abspath(__file__))

class Timeline:
    def __init__(self, scene_json):
        sc = json.load(open(scene_json)); self.sc = sc
        self.kind = sc["kind"]
        self.H = np.array(sc["hold_xyz_mm"], float)
        self.door = [d for d in sc["doors"] if d["target"]][0]
        g = json.load(open(os.path.join(HERE, f"gust_sim_{self.kind}.json"))); self.g = g
        self.runs = {k: {a: np.array(v) for a, v in r.items() if isinstance(v, list)} for k, r in g["runs"].items()}
        ra, rb = g["runs"]["default"], g["runs"]["tight"]
        U = g["gust_peak_ms"]
        self.cap = [
            (0.0, A0, f"Quad for the CNHL 8000 holding at box 7-2: front prop tips {g['clearance_mm']:.0f} mm from the open door"),
            (A0, A0 + 4.0, f"A {U:g} m/s gust from behind, rising over 1 s. Default tuning, like ArduPilot out of the box (half speed)"),
            (A0 + 4.0, A1, f"It drifts {ra['max_drift_mm']:.0f} mm toward the door: the prop passes the door edge by {ra['max_drift_mm'] - g['clearance_mm']:.0f} mm"),
            (A1, B0 + 3.0, "Same gust again, now with a tight position tune and 20 ms position data"),
            (B0 + 3.0, B1, f"It drifts {rb['max_drift_mm']:.0f} mm and leans harder against the gust: {g['clearance_mm'] - rb['max_drift_mm']:.0f} mm still clear"),
            (B1, DUR, "Default tune: a 2 m/s gust reaches the door. Tight tune: 4.5 m/s. Hence the wind rule and the tight tune"),
        ]

    def run_at(self, t):
        """(run name, sim time) for video time t."""
        if t < A1 + 0.5 * (B0 - A1) and t >= A0:
            return "default", min((t - A0) * SLOW, (A1 - A0) * SLOW)
        if t >= B0:
            return "tight", min((t - B0) * SLOW, (B1 - B0) * SLOW)
        return ("default", 0.0) if t < A0 else ("tight", 0.0)

    def sample(self, t, key):
        name, ts = self.run_at(t); r = self.runs[name]
        return float(np.interp(ts, r["t"], r[key]))

    def door_angle(self, t):
        return 90.0

    def pose(self, t):
        x = self.sample(t, "drift_mm"); z = self.sample(t, "dz_mm"); pitch = self.sample(t, "pitch_deg")
        return self.H + np.array([x, 0.0, z]), 0.0, pitch, 0.0

    def prop_angle(self, t, direction):
        return direction * 360.0 * 21.0 * t

    def caption(self, t):
        for a, b, txt in self.cap:
            if a <= t < b:
                return txt
        return ""

    def camera(self, t):
        P = np.array([-380.0, 330.0, 1340.0])            # between the front prop tip and the door's outer edge
        return P + np.array([-200.0, -150.0, 2050.0]), P + np.array([-200.0, 30.0, -40.0])
