"""Offline synchronized replay. The only problem data are the two demo JSONs."""
import argparse
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT, SCALE = 1440, 1000, 2
GRID_X, GRID_Y, STEP, PANEL = 72, 212, 36, 720
BG, PAPER, INK, MUTED = "#F5F7F9", "#FFFFFF", "#12293D", "#455E73"
LINE, WALL, BLOCK = "#D0DCE4", "#293F52", "#30495E"
RED, GREEN = "#C9293F", "#007555"
COLORS = ("#195FC6", "#C35707", "#008270", "#803FB7", "#AD3169", "#626622")


def _available(*choices):
    for name in choices:
        try:
            ImageFont.truetype(name, 20)
            return name
        except OSError:
            pass
    return None


CJK = _available("msyh.ttc", "PingFang.ttc", "NotoSansCJK-Regular.ttc", "wqy-zenhei.ttc")
CJK_BOLD = _available("msyhbd.ttc", "NotoSansCJK-Bold.ttc") or CJK
LATIN = _available("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf")
LATIN_BOLD = _available("segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf") or LATIN


def lang(zh, en):
    return zh if CJK else en


@lru_cache(maxsize=64)
def font(size, bold, chinese):
    family = (CJK_BOLD if bold else CJK) if chinese else (LATIN_BOLD if bold else LATIN)
    if family:
        return ImageFont.truetype(family, size * SCALE)
    return ImageFont.load_default(size=size * SCALE)


def read_pair(case_id, directory):
    records = []
    for method in "AB":
        path = directory / f"{case_id}_{method}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data["case_id"], data["method"]) != (case_id, method):
            raise ValueError("trace identifiers disagree")
        if data["status"] not in {"ok", "conflict"} or len(data["paths"]) != len(data["missions"]):
            raise ValueError(f"{method} has no complete trace to replay")
        if (data["width"], data["height"]) != (17, 13):
            raise ValueError("expected the fixed 17 by 13 grid")
        records.append(data)
    a, b = records
    if any(a[k] != b[k] for k in ("missions", "free", "width", "height", "H")):
        raise ValueError("different inputs cannot be compared")
    if b["status"] != "ok" or b["conflicts"]:
        raise ValueError("coordinated trace failed review")
    return a, b


def wait_ticks(path):
    return [t for t, (u, v) in enumerate(zip(path, path[1:])) if u == v]


def costs(a, b):
    """Per-ID waits and extra moves, measured on recorded paths only."""
    values = []
    for ref, path in zip(a["paths"], b["paths"]):
        wait = len(wait_ticks(path))
        values.append((wait, len(path) - 1 - wait - (len(ref) - 1)))
    return values


def center(side, cell):
    x, y = cell
    return GRID_X + PANEL * side + STEP * x + STEP // 2, GRID_Y + STEP * y + STEP // 2


def positions(data, tick):
    return [tuple(p[min(tick, len(p) - 1)]) for p in data["paths"]]


class Canvas:
    def __init__(self):
        self.image = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), BG)
        self.draw = ImageDraw.Draw(self.image)

    def label(self, x, y, value, size, color=INK, bold=False, anchor="lm", limit=None):
        text = str(value)
        chinese = any("\u4e00" <= ch <= "\u9fff" for ch in text)
        face = font(size, bold, chinese)
        if limit:
            while self.draw.textlength(text, font=face) > limit * SCALE and size > 12:
                size -= 1
                face = font(size, bold, chinese)
        self.draw.text((x * SCALE, y * SCALE), text, font=face, fill=color, anchor=anchor)

    def box(self, x, y, w, h, fill, radius=0, stroke=None, width=1):
        rect = (x * SCALE, y * SCALE, (x + w) * SCALE - 1, (y + h) * SCALE - 1)
        self.draw.rounded_rectangle(rect, radius * SCALE, fill, stroke, width * SCALE)

    def dot(self, x, y, r, color, edge=None, width=1):
        self.draw.ellipse(((x - r) * SCALE, (y - r) * SCALE,
                           (x + r) * SCALE, (y + r) * SCALE),
                          color, edge, width * SCALE)

    def line(self, points, color, width=1):
        self.draw.line([(x * SCALE, y * SCALE) for x, y in points],
                       fill=color, width=width * SCALE, joint="curve")

    def finish(self):
        return self.image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def header(c, a, b, t):
    end = max(a["T"], b["T"])
    c.label(48, 34, f"ZGAO-1    /    {a['case_id']}    /    2D simulation", 20, MUTED, True)
    kind, _, mode, _ = a["case_id"].split("-")
    place = {"S": "稀疏", "D": "密集", "N": "窄街"}[kind]
    direction = "对向" if mode == "X" else "同向"
    en = "Opposing traffic" if mode == "X" else "One-way traffic"
    c.label(46, 82, lang(place + direction + "通行", en), 39, INK, True, limit=305)
    c.dot(374, 82, 10, MUTED)
    c.label(393, 81, lang("位置", "UAV"), 18, MUTED)
    c.dot(469, 82, 10, PAPER, MUTED, 2)
    c.label(488, 81, lang("目标", "Goal"), 18, MUTED)
    c.label(604, 81, lang("双环表示等待", "Ring = wait"), 18, MUTED, anchor="mm")
    c.label(751, 62, f"t = {t:02d}", 37, INK, True)
    c.label(870, 66, f"/ {end}", 23, MUTED, True)
    x0, x1, y = 958, 1388, 62
    c.line([(x0, y), (x1, y)], LINE, 5)
    pos = lambda v: x0 + round((x1 - x0) * v / max(1, end))
    c.line([(x0, y), (pos(t), y)], INK, 5)
    for v in range(0, end + 1, 2):
        c.dot(pos(v), y, 3, MUTED)
    if a["conflicts"]:
        at = a["conflicts"][0]["t"]
        c.dot(pos(at), y, 7, RED)
        c.label(pos(at), y - 27, lang(f"首次冲突  {at}", f"First conflict  {at}"),
                17, RED, True, "mm")
    c.dot(pos(t), y, 10, INK, PAPER, 2)
    c.label(x0, y + 25, "0", 17, MUTED, anchor="mm")
    c.label(x1, y + 25, end, 17, MUTED, anchor="mm")
    c.line([(48, 120), (1392, 120)], LINE, 2)

def draw_grid(c, side, data, tick):
    left = GRID_X + PANEL * side
    free = set(map(tuple, data["free"]))
    points = positions(data, tick)
    events = [e for e in data["conflicts"] if e["t"] == tick]
    for x in range(17):
        cx, _ = center(side, (x, 0))
        c.label(cx, GRID_Y - 16, x, 15, MUTED, False, "mm")
    for y in range(13):
        _, cy = center(side, (0, y))
        c.label(left - 19, cy, y, 15, MUTED, False, "mm")
    c.box(left - 1, GRID_Y - 1, 17 * STEP + 2, 13 * STEP + 2, LINE)
    for y in range(13):
        for x in range(17):
            xx, yy = left + STEP * x, GRID_Y + STEP * y
            if (x, y) in free:
                c.box(xx + 0.5, yy + 0.5, STEP - 1, STEP - 1, PAPER)
            else:
                c.box(xx, yy, STEP, STEP, WALL)
                c.box(xx + 1, yy + 1, STEP - 2, STEP - 2, BLOCK)
    # Concise, tick-aligned trails. No interpolation or offset of coordinates.
    for i, path in enumerate(data["paths"]):
        portion = path[max(0, tick - 4):tick + 1]
        if len(portion) >= 2:
            c.line([center(side, point) for point in portion], COLORS[i], 4)
    for i, (_, goal) in enumerate(data["missions"]):
        if tuple(goal) not in points:
            x, y = center(side, goal)
            c.dot(x, y, 12, PAPER, COLORS[i], 2)
            c.label(x, y - 1, i, 15, COLORS[i], True, "mm")

    for event in events:
        if event["kind"] == "vertex":
            x, y = center(side, event["cell"])
            c.box(x - 20, y - 20, 40, 40, "#FFE4E6", 6, RED, 3)
        else:
            (x1, y1), (x2, y2) = [center(side, p) for p in event["edge"]]
            c.box(min(x1, x2) - 18, min(y1, y2) - 18,
                  abs(x1 - x2) + 36, abs(y1 - y2) + 36, "#FFE4E6", 5, RED, 3)

    for cell in dict.fromkeys(points):
        ids = [i for i, p in enumerate(points) if p == cell]
        x, y = center(side, cell)
        if len(ids) == 2:
            for j, i in enumerate(ids):
                mid = x - 8 + j * 16
                c.box(mid - 8, y - 13, 16, 26, COLORS[i], 4)
                c.label(mid, y - 1, i, 16, PAPER, True, "mm")
        elif len(ids) > 2:
            c.dot(x, y, 15, RED)
            c.label(x, y - 1, "/".join(map(str, ids)), 16, PAPER, True, "mm", 28)
        else:
            i = ids[0]
            waiting = tick in wait_ticks(data["paths"][i])
            if waiting:
                c.dot(x, y, 17, PAPER, COLORS[i], 2)
            c.dot(x, y, 13 if waiting else 15, COLORS[i], PAPER, 1)
            c.label(x, y - 1, i, 18, PAPER, True, "mm")
    return events


def caption(data, tick, events, side):
    if events:
        event = events[0]
        if event["kind"] == "vertex":
            x, y = event["cell"]
            i, j = event["agents"]
            first = event == data["conflicts"][0]
            title = lang("首次冲突", "First conflict") if first else lang("同格冲突", "Vertex")
            return f"{title}   /   " + lang(f"{i}、{j} 号同占 ({x}, {y})",
                                          f"IDs {i} and {j} share ({x}, {y})")
        swaps = lang("、", ", ").join(
            str(e["agents"][0]) + lang(" 与 ", " and ") + str(e["agents"][1])
            for e in events if e["kind"] == "swap")
        return lang(f"换边冲突   /   {swaps}   沿红框内的边交换位置",
                    f"Swap on marked edges   /   {swaps}")
    if tick >= data["T"]:
        if data["conflicts"]:
            return lang("均已抵达，但轨迹存在冲突，不能执行", "All arrived, but paths conflict")
        last = [str(i) for i, t in enumerate(data["arrivals"]) if t == data["T"]]
        who = ", ".join(last)
        return lang(f"全部抵达   /   {who} 号最后到达，t = {data['T']}",
                    f"All arrived   /   last ID {who} at t = {data['T']}")
    if side == 0:
        if data["conflicts"] and tick > data["conflicts"][0]["t"]:
            return lang("继续回放原始冲突轨迹，仅供诊断", "Diagnostic replay of conflicting paths")
        return lang("各机沿单机最短路同时出发", "Independent shortest paths from t = 0")
    waiting = [str(i) for i, p in enumerate(data["paths"]) if tick in wait_ticks(p)]
    if waiting:
        return lang(f"{'、'.join(waiting)} 号正在原地等待",
                    f"Waiting this tick   /   ID {', '.join(waiting)}")
    return lang("按机号依次预约，先到达的飞机留在终点",
                "Fixed priority. Arrivals stay at their goals.")


def panel(c, data, side, tick):
    start = 48 + side * 704
    bad = bool(data["conflicts"])
    accent, tint = (RED, "#FDE6E9") if bad else (GREEN, "#DDF3EC")
    title = ["Independent A*", "Prioritized Planning + Space-Time A*"][side]
    c.box(start, 136, 40, 38, INK, 7)
    c.label(start + 20, 154, data["method"], 23, PAPER, True, "mm")
    c.label(start + 54, 154, title, 24, INK, True, limit=435)
    label = lang("冲突轨迹", "Conflicts") if bad else lang("无冲突", "Conflict-free")
    c.box(start + 510, 136, 130, 38, tint, 19)
    c.label(start + 575, 154, label, 19, accent, True, "mm", 117)
    events = draw_grid(c, side, data, tick)
    c.box(start, 698, 640, 53, tint, 7)
    c.label(start + 18, 723, caption(data, tick, events, side), 22, accent, True, limit=604)
    arrived = sum(v <= tick for v in data["arrivals"])
    metrics = [
        (lang("已抵达", "Arrived"), f"{arrived} / {len(data['paths'])}"),
        (lang("距离 D", "Moves D"), data["D"]), (lang("等待 W", "Waits W"), data["W"]),
        (lang("末达 T", "End T"), data["T"]),
        (lang("顶点 / 换边", "Vertex / swap"), f"{data['vertex']} / {data['swap']}"),
    ]
    c.label(start, 784, lang("当前", "Now"), 16, MUTED, True)
    c.label(start + 130, 784, lang("全程统计", "Full trace"), 16, MUTED, True)
    c.line([(start + 228, 786), (start + 640, 786)], LINE)
    for index, ((key, value), offset) in enumerate(zip(metrics, (0, 130, 248, 366, 497))):
        c.label(start + offset, 818, key, 19, MUTED)
        c.label(start + offset, 856, value, 32, accent if index == 4 else INK, True)
    c.line([(start + 104, 776), (start + 104, 875)], LINE, 2)


def frame(a, b, tick):
    canvas = Canvas()
    header(canvas, a, b, tick)
    canvas.line([(720, 138), (720, 876)], LINE, 2)
    for side, record in enumerate((a, b)):
        panel(canvas, record, side, tick)
    canvas.box(48, 900, 1344, 77, INK, 10)
    canvas.label(74, 937, lang("B 逐机代价", "B by ID"), 22, PAPER, True)
    canvas.label(222, 938, lang("相对单机最短路", "vs. shortest"), 18, "#C6D9EA")
    items = costs(a, b)
    span = 978 // len(items)
    for i, (wait, extra) in enumerate(items):
        x = 420 + i * span
        canvas.dot(x, 938, 16, COLORS[i], PAPER, 1)
        canvas.label(x, 937, i, 18, PAPER, True, "mm")
        desc = lang(f"等 {wait} 拍   +{extra} 格", f"Wait {wait}   +{extra} moves")
        canvas.label(x + 26, 937, desc, 21, PAPER, True, limit=span - 55)
    return canvas.finish()


def durations(a, b):
    times = [400] * (max(a["T"], b["T"]) + 1)
    times[0] = 1600
    for event in a["conflicts"]:
        times[event["t"]] = 1200
    if a["conflicts"]:
        times[a["conflicts"][0]["t"]] = 4000
    times[-1] = 5000
    return times


def render(case_id, directory=Path("artifacts")):
    a, b = read_pair(case_id, directory)
    times = durations(a, b)
    key_tick = a["conflicts"][0]["t"] if a["conflicts"] else 0
    key = frame(a, b, key_tick)
    # A common palette prevents colour changes between adjacent GIF frames.
    palette = key.quantize(colors=240, dither=Image.Dither.NONE)
    images = []
    for t in range(len(times)):
        view = key if t == key_tick else frame(a, b, t)
        images.append(view.quantize(palette=palette, dither=Image.Dither.NONE))
    path = directory / "comparison.gif"
    images[0].save(path, save_all=True, append_images=images[1:], duration=times,
                   disposal=1, loop=0, optimize=False)
    print(f"{path.as_posix()} | {len(images)} ticks | {sum(times)/1000:.1f}s | "
          f"focus t={key_tick} | waits/extra moves by ID: {costs(a, b)}")
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", required=True)
    args = parser.parse_args()
    if not args.case.replace("-", "").isalnum():
        parser.error("invalid case ID")
    render(args.case)
