"""One timeline for the locker demo, shared by the GLB exporter and the Blender render.

All positions in mm, world frame of the at-locker scene: locker face is the plane x = 0, the drone
holds at scene['hold_xyz_mm'] facing +x. Angles in degrees. Pitch is nose-down positive.
"""
import json, math
import numpy as np

G = 9806.65          # mm/s^2
DUR = 32.0
FPS = 30

def min_jerk(t, t0, t1, a, b):
    """Position, velocity, acceleration of a minimum-jerk move from a to b between t0 and t1."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if t <= t0:
        return a, 0 * a, 0 * a
    if t >= t1:
        return b, 0 * b, 0 * b
    T = t1 - t0; s = (t - t0) / T
    p = 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5
    v = (30 * s ** 2 - 60 * s ** 3 + 30 * s ** 4) / T
    acc = (60 * s - 180 * s ** 2 + 120 * s ** 3) / T ** 2
    d = b - a
    return a + p * d, v * d, acc * d

class Timeline:
    def __init__(self, scene_json):
        sc = json.load(open(scene_json))
        self.sc = sc
        self.kind = sc["kind"]
        self.H = np.array(sc["hold_xyz_mm"], float)
        k = 1.0 if self.kind.startswith("quad") else 1.35
        self.P0 = self.H + np.array([-6500, -900, 1900]) * k
        self.P_back = self.H + np.array([-1100, 0, 0]) * k
        self.P_up = self.P_back + np.array([-300, 0, 900])
        self.P_far = self.P_up + np.array([-6500, 500, 1500]) * k
        t = [d for d in sc["doors"] if d["target"]][0]
        self.door = t
        self.cap = [
            (0.0, 4.5, f"Meituan-Drop {'quad 550' if self.kind.startswith('quad') else 'octo 1.2 m'}: flying in to the East Gate pickup locker"),
            (4.5, 9.0, "Slowing down: it leans back to brake (lean angle follows the deceleration)"),
            (9.0, 11.0, f"Holds {sc['stand_off_mm']:.0f} mm from the locker face, lined up with box 7-2"),
            (11.0, 13.5, "Order code entered: the 300 mm door pops open toward the drone"),
            (13.5, 17.0, f"Prop tips stay {sc['clearance_mm']:.0f} mm clear of the open door"),
            (17.0, 21.0, f"Rod mount left empty (rod being redesigned): it would need to reach {sc['reach_needed_mm']:.0f} mm; the ordered rod is 900 mm"),
            (21.0, 24.0, "Backs away from the door first, then turns"),
            (24.0, 28.0, "Climbs and turns for home"),
            (28.0, 32.0, "Open question: the door is left open. Who closes it?"),
        ]

    def door_angle(self, t):
        if t < 11.0:
            return 0.0
        s = min(1.0, (t - 11.0) / 1.4)
        # spring pop: fast start, small overshoot, settle at 90 deg
        return 90.0 * (1 - math.exp(-5 * s) * math.cos(4.2 * s)) / (1 - math.exp(-5) * math.cos(4.2))

    def pose(self, t):
        """Returns position (mm), yaw, pitch, roll (deg)."""
        wob = np.array([4 * math.sin(1.3 * t), 5 * math.sin(0.9 * t + 1), 3 * math.sin(1.7 * t + 2)])
        yaw = 0.0
        if t < 9.0:
            p, v, a = min_jerk(t, 0.0, 9.0, self.P0, self.H)
            p = p + wob * min(1, t / 9)
        elif t < 21.0:
            p, v, a = self.H + wob, np.zeros(3), np.zeros(3)
            a = np.array([-4 * 1.3 ** 2 * math.sin(1.3 * t), -5 * 0.81 * math.sin(0.9 * t + 1), 0])
        elif t < 24.0:
            p, v, a = min_jerk(t, 21.0, 24.0, self.H, self.P_back)
            p = p + wob
        elif t < 28.0:
            p, v, a = min_jerk(t, 24.0, 28.0, self.P_back, self.P_up)
            p = p + wob
            yaw = 180.0 * float(min_jerk(t, 24.0, 28.0, [0], [1])[0][0])
        else:
            p, v, a = min_jerk(t, 28.0, 32.0 + 3.0, self.P_up, self.P_far)
            yaw = 180.0
        # lean follows the horizontal acceleration expressed in the body frame
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        ab = np.array([c * a[0] + s * a[1], -s * a[0] + c * a[1]])
        pitch = math.degrees(math.atan2(ab[0], G)) + 0.4 * math.sin(2.1 * t)
        roll = -math.degrees(math.atan2(ab[1], G)) + 0.4 * math.sin(1.7 * t + 0.5)
        return p, yaw, pitch, roll

    def prop_angle(self, t, direction):
        return direction * 360.0 * 21.0 * t          # 21 rev/s shown (real hover is ~100 rev/s)

    def caption(self, t):
        for a, b, txt in self.cap:
            if a <= t < b:
                return txt
        return ""

    def camera(self, t):
        """Camera position and look-at point (mm)."""
        k = 1.0 if self.kind.startswith("quad") else 1.4
        H = self.H
        keys = [
            (0.0, self.P0 + np.array([-2600, -3200, 900]) * k, self.P0 * 0.7 + H * 0.3),
            (6.0, H + np.array([-3000, -3300, 1300]) * k, H + np.array([-400, 0, 0]) * k),
            (11.0, np.array([H[0] - 1300 * k, H[1] - 2500 * k, H[2] + 750]), np.array([H[0] * 0.35, H[1] + 120, H[2] - 60])),
            (16.0, np.array([H[0] * 0.40, H[1] - 1500 * k, H[2] + 2200 * k]), np.array([H[0] * 0.40, H[1], H[2] - 80])),
            (20.5, np.array([H[0] - 1700 * k, H[1] - 3000 * k, H[2] + 900]), np.array([H[0] * 0.6, H[1] + 100, H[2] - 100])),
            (26.0, H + np.array([-2600, -3800, 1600]) * k, self.P_up),
            (32.0, H + np.array([-4200, -4200, 2600]) * k, self.P_far * 0.5 + self.P_up * 0.5),
        ]
        for (t0, c0, l0), (t1, c1, l1) in zip(keys[:-1], keys[1:]):
            if t0 <= t <= t1:
                s = (t - t0) / (t1 - t0); s = s * s * (3 - 2 * s)
                return c0 + s * (c1 - c0), l0 + s * (l1 - l0)
        return keys[-1][1], keys[-1][2]
