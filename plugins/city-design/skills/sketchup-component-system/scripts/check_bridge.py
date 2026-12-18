"""Read-only check of two measured, straight bridge-to-landing interfaces."""

import json
import math
from pathlib import Path
import sys


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("expected finite number")
    return x


def vector(obj, field, dim):
    values = obj[field]
    if not isinstance(values, list) or len(values) != dim:
        raise ValueError(field)
    return [number(v) for v in values]


def profile(obj):
    center = vector(obj, "center_mm", 3)
    a, b = vector(obj, "outward_xy", 2)
    length = math.hypot(a, b)
    width = number(obj["clear_width_mm"])
    if not math.isfinite(length) or length == 0 or width <= 0:
        raise ValueError("invalid direction or width")
    return center, (a / length, b / length), width


def check(data):
    if data["unit"] != "mm" or data["frame"] != "project_world":
        raise ValueError("use common project_world coordinates in mm")
    policy = data["criteria"]
    if not isinstance(policy["source"], str) or not policy["source"].strip():
        raise ValueError("missing project criteria source")
    xy, z, angle, width = [
        number(policy[n]) for n in ("max_xy_mm", "max_z_mm", "max_angle_deg", "min_clear_mm")
    ]
    if min(xy, z, angle) < 0 or angle >= 90 or width <= 0:
        raise ValueError("invalid criteria")
    if set(data["ends"]) != {"A", "B"}:
        raise ValueError("provide both ends A and B")
    results = {}
    for key in ("A", "B"):
        end = data["ends"][key]
        p, (a, b), w = profile(end["landing"])
        q, (c, d), u = profile(end["bridge"])
        dx, dy, dz = [number(y - x) for x, y in zip(p, q)]
        offset = -b * dx + a * dy
        parallel = -(a * c + b * d)
        turn = math.degrees(math.atan2(abs(a * d - b * c), parallel))
        half = u * abs(parallel) / 2
        overlap = max(0, min(w / 2, offset + half) - max(-w / 2, offset - half))
        gap = number(math.hypot(dx, dy))
        failures = [
            code
            for code, failed in (
                ("xy", gap > xy),
                ("z", abs(dz) > z),
                ("direction", turn > angle + 1e-10),
                ("projected_width", overlap + 1e-8 < width),
            )
            if failed
        ]
        results[key] = dict(
            xy_mm=gap, delta_z_mm=dz, angle_deg=turn, projected_clear_mm=overlap, failures=failures
        )
    failed = any(v["failures"] for v in results.values())
    return {
        "status": "MISMATCH" if failed else "WITHIN_INPUT_LIMITS",
        "ends": results,
        "scope": "Interface measurements only. Check actual solids, headroom, doors, rails and route separately.",
    }


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("usage: check_bridge.py input.json")
        result = check(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as e:
        print(json.dumps({"status": "UNRESOLVED", "reason": str(e)}))
        sys.exit(2)
    print(json.dumps(result, indent=2, allow_nan=False))
    sys.exit(int(result["status"] == "MISMATCH"))
