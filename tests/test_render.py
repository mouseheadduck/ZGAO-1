"""Read back the actual N-4-X-0 GIF and compare it to both archived traces."""
import json
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

if find_spec("PIL"):
    from PIL import Image, ImageColor

    from src.render import COLORS, RED, costs, read_pair

ARTIFACTS = Path("artifacts")
CASE = "N-4-X-0"


def nearby(rgb, ref):
    return max(abs(c - target) for c, target in zip(rgb, ref)) < 30


@unittest.skipUnless(find_spec("PIL"), "install Pillow for replay checks")
class ReplayTests(unittest.TestCase):
    def test_per_agent_costs(self):
        a, b = read_pair(CASE, ARTIFACTS)
        self.assertEqual(costs(a, b), [(0, 0), (5, 0), (5, 2), (10, 2)])
        self.assertEqual(sum(w for w, _ in costs(a, b)), b["W"])
        self.assertEqual(sum(d for _, d in costs(a, b)), b["D"] - a["D"])

    def test_reject_unpaired_inputs(self):
        a, b = read_pair(CASE, ARTIFACTS)
        b["missions"].reverse()
        with TemporaryDirectory() as tmp:
            for item in (a, b):
                name = Path(tmp) / f"{CASE}_{item['method']}.json"
                name.write_text(json.dumps(item), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "different inputs"):
                read_pair(CASE, Path(tmp))

    def test_actual_gif_positions_and_timing(self):
        a, b = read_pair(CASE, ARTIFACTS)
        focus = a["conflicts"][0]["t"]
        self.assertEqual(focus, 8)
        checked = rings = 0
        with Image.open(ARTIFACTS / "comparison.gif") as image:
            self.assertEqual(image.size, (1440, 1000))
            self.assertEqual(image.n_frames, 1 + max(a["T"], b["T"]))
            self.assertEqual(image.info["loop"], 0)
            for tick in range(image.n_frames):
                image.seek(tick)
                rgb = image.convert("RGB")
                if tick == focus:
                    self.assertEqual(image.info["duration"], 4000)
                elif tick == b["T"]:
                    self.assertEqual(image.info["duration"], 5000)
                for side, record in enumerate((a, b)):
                    for agent, path in enumerate(record["paths"]):
                        x, y = path[min(tick, len(path) - 1)]
                        # Read the cell interior, independent of renderer placement code.
                        cx, cy = 90 + side * 720 + x * 36, 230 + y * 36
                        color = ImageColor.getrgb(COLORS[agent])
                        area = rgb.crop((cx - 14, cy - 13, cx + 15, cy + 14))
                        count = sum(n for n, v in area.getcolors(1024) if nearby(v, color))
                        self.assertGreater(count, 100, (tick, side, agent, x, y))
                        checked += 1
                        if side and tick + 1 < len(path) and path[tick] == path[tick + 1]:
                            ring = [(cx + dx, cy + dy) for dx, dy in
                                    ((0, -16), (0, 16), (16, 0), (-16, 0))]
                            self.assertGreaterEqual(
                                sum(nearby(rgb.getpixel(p), color) for p in ring), 2)
                            rings += 1
                for event in a["conflicts"]:
                    if tick != event["t"]:
                        continue
                    cell = event["cell"] or event["edge"][0]
                    x, y = cell
                    outline = rgb.crop((71 + x * 36, 211 + y * 36, 110 + x * 36, 250 + y * 36))
                    red = ImageColor.getrgb(RED)
                    self.assertGreater(sum(n for n, v in outline.getcolors(2048)
                                           if nearby(v, red)), 40)
        self.assertEqual((checked, rings), (280, b["W"]))
        print(f"GIF: {checked} recorded positions, {rings} waiting rings, "
              f"{len(a['conflicts'])} conflict marks verified")
