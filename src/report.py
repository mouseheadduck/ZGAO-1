"""Audit a frozen batch, deduplicate repeats and write the paired report."""
import argparse
import csv
import io
import json
from collections import Counter, defaultdict
from itertools import product
from math import isfinite
from pathlib import Path
from statistics import median

from .astar import astar
from .benchmark import (FIELDS, RESULT_FIELDS, ROOT, VERSION, input_hash,
                        sha, source_hashes)
from .cases import HORIZON, Plan, cases, get_case
from .trace import make_trace
from .validate import validate


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def recheck(data, name, method, free, missions):
    """Replay route geometry and conflicts. Do not rely on a saved success flag."""
    paths = data["paths"]
    failed = data["failed_id"]
    if len(paths) == len(missions):
        check = validate(free, missions, paths, HORIZON)
        require(check.status in ("ok", "conflict"), f"{name} {method}: {check.reason}")
        require(method != "B" or check.status == "ok", f"{name}: conflicting B output")
        require(failed is None and data["reason"] is None, f"{name}: complete with failure flag")
        require(check.D + check.W == sum(check.arrivals), f"{name}: D + W")
    else:
        require(type(failed) is int and failed == len(paths) < len(missions)
                and data["reason"], f"{name}: incomplete output with no valid failure")
        if paths:
            prefix = validate(free, missions[:failed], paths, HORIZON)
            require(prefix.status == "ok" or (method == "A" and prefix.status == "conflict"),
                    f"{name}: invalid prefix")
    rebuilt = make_trace(name, method, free, missions, HORIZON,
                         Plan(paths, failed, data["reason"]))
    require(json.loads(json.dumps(rebuilt)) == data, f"{name} {method}: trace fields disagree")
    return data


def audit(run):
    manifest = read_json(run / "manifest.json")
    fixtures = list(cases())
    names = [item[0] for item in fixtures]
    require(manifest["state"] == "complete" and not manifest["issues"], "unresolved batch")
    require(manifest["version"] == VERSION and manifest["H"] == HORIZON
            and manifest["repeat"] == 3 and manifest["warmups_per_case_method"] == 1,
            "protocol mismatch")
    require(manifest["case_ids"] == names and manifest["input_sha256"] == input_hash(fixtures),
            "input mismatch")
    require(manifest["source_sha256"] == source_hashes(), "frozen source mismatch")
    require(sha(run / "raw.csv") == manifest["raw_sha256"], "raw.csv digest mismatch")
    with (run / "raw.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        require(tuple(reader.fieldnames) == FIELDS, "raw.csv schema mismatch")
        raw = list(reader)
    require(len(raw) == manifest["timed_rows"] == 540, "expected 540 timed rows")
    require(manifest["pairs"] == 90 and manifest["unique_records"] == 180, "batch counts")

    groups = defaultdict(list)
    for idx, row in enumerate(raw):
        name = names[idx // 6]
        method = "ABBA"[idx % 4]
        require((row["case_id"], row["method"], row["repeat"], row["position"]) ==
                (name, method, str(idx // 2 % 3 + 1), str(idx % 2 + 1)), f"row {idx}: order")
        require([row[k] for k in ("map", "n", "mode", "row_set")] == name.split("-"),
                f"row {idx}: input")
        require(isfinite(float(row["plan_ms"])) and float(row["plan_ms"]) >= 0,
                f"row {idx}: invalid time")
        groups[name, method].append(row)
    require(len(groups) == 180, "not 180 unique method records")

    summary, traces = [], {}
    for name, free, missions in fixtures:
        # M3 was checked against independent BFS on every individual mission.
        shortest = [len(astar(free, s, g)) - 1 for s, g in missions]
        for method in "AB":
            observations = groups[name, method]
            require(len(observations) == 3, f"{name} {method}: missing repeat")
            fixed = [k for k in FIELDS if k not in ("repeat", "position", "plan_ms")]
            item = {k: observations[0][k] for k in fixed}
            require(all(all(r[k] == item[k] for k in fixed) for r in observations),
                    f"{name} {method}: inconsistent repeats")
            require(item["trace_path"] == f"traces/{name}_{method}.json", f"{name}: trace ID")
            path = run / item["trace_path"]
            require(sha(path) == item["trace_sha256"], f"{name} {method}: trace hash")
            trace = recheck(read_json(path), name, method, free, missions)
            traces[name, method] = trace
            for field in RESULT_FIELDS:
                value = trace[field]
                require(item[field] == ("NA" if value is None else str(value)),
                        f"{name} {method}: raw {field} disagrees with trace")
                item[field] = value
            item["plan_ms"] = median(float(r["plan_ms"]) for r in observations)
            item.update(shortest_sum=sum(shortest), shortest_max=max(shortest),
                        extra_D=None, extra_T=None)
            if trace["status"] in ("ok", "conflict"):
                for p, lower in zip(trace["paths"], shortest):
                    moves = sum(u != v for u, v in zip(p, p[1:]))
                    require(moves >= lower, f"{name}: violated distance lower bound")
                    if method == "A":
                        require(moves == len(p) - 1 == lower, f"{name}: nonshortest A")
                if method == "B":
                    item["extra_D"] = trace["D"] - sum(shortest)
                    item["extra_T"] = trace["T"] - max(shortest)
                    require(min(item["extra_D"], item["extra_T"], item["W"]) >= 0,
                            f"{name}: negative cost increment")
            summary.append(item)

    by_id = {(r["case_id"], r["method"]): r for r in summary}
    pairs = [(by_id[n, "A"], by_id[n, "B"]) for n in names]
    require(len(pairs) == 90 and sum(pair_counts(pairs)) == 90, "pairing error")
    expected = set(product("SDN", ("2", "4", "6"), "FX"))
    sizes = Counter((a["map"], a["n"], a["mode"]) for a, _ in pairs)
    require(set(sizes) == expected and set(sizes.values()) == {5}, "expected 18 groups of 5")
    return manifest, summary, pairs, traces


def pair_counts(pairs):
    counts = Counter((a["status"] == "ok", b["status"] == "ok") for a, b in pairs)
    return tuple(counts[key] for key in ((True, True), (True, False),
                                         (False, True), (False, False)))


def ratio(num, den):
    return f"{num}/{den}（{num / den:.1%}）" if den else "NA"


def mid(values, time=False):
    values = list(values)
    if not values:
        return "NA"
    value = median(values)
    return f"{value:.6f}" if time else f"{value:g}"


def b_costs(pairs):
    success = [b for _, b in pairs if b["status"] == "ok"]
    return (len(success), *(mid(b[field] for b in success) for field in ("extra_D", "W", "extra_T")))


def costs_text(pairs):
    _, d, w, t = b_costs(pairs)
    return f"额外移动 **{d} 格**，总等待 **{w} 拍**，末达时间增加 **{t} 拍**"


def summary_csv(summary):
    buffer = io.StringIO()
    headers = [k for k in FIELDS if k not in ("repeat", "position")]
    headers += ["shortest_sum", "shortest_max", "extra_D", "extra_T"]
    writer = csv.DictWriter(buffer, headers, lineterminator="\n")
    writer.writeheader()
    for item in summary:
        row = {k: "NA" if v is None else v for k, v in item.items()}
        row["plan_ms"] = f"{item['plan_ms']:.6f}"
        writer.writerow(row)
    return buffer.getvalue()

def case_notes(traces, pairs):
    name = "N-4-X-0"
    a, b = (traces[name, m] for m in "AB")
    first = a["conflicts"][0]
    who = "、".join(map(str, first["agents"]))
    x, y = first["cell"]
    lines = [
        f"## 窄街四机如何通过 · {name}",
        "",
        f"[A 原始轨迹](traces/{name}_A.json) 在第 **{first['t']}** 拍首次冲突，"
        f"{who} 号同时到达 **({x}, {y})**。全程有 {a['vertex']} 次顶点冲突、"
        f"{a['swap']} 次换边。单机最短距离之和为 {a['D']} 格，最长的一条为 {a['T']} 格。"
        "它们分别给出全队移动距离与末达时间的下界。",
        "",
        f"[B 协调轨迹](traces/{name}_B.json) 共移动 {b['D']} 格、等 {b['W']} 拍，"
        f"第 {b['T']} 拍全部到达。相对下界多移动 {b['D']-a['D']} 格，"
        f"末达时间多 {b['T']-a['T']} 拍。[同步回放](../../artifacts/comparison.gif)",
        "",
        "| 机号 | 最短距离 | B 移动 | B 多飞 | B 等待 | B 到达拍 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for i, (ref, path) in enumerate(zip(a["paths"], b["paths"])):
        d = sum(u != v for u, v in zip(path, path[1:]))
        w = len(path) - 1 - d
        lines.append(f"| {i} | {len(ref)-1} | {d} | {d-len(ref)+1} | {w} | {len(path)-1} |")
    lines += [
        "",
        f"逐机到达拍的和为 {sum(b['arrivals'])}，等于 {b['D']} + {b['W']}。"
        "等待可以同时发生，全队总等待与末达增量的单位相同，含义不同。",
        "",
    ]
    failures = [b for _, b in pairs if b["status"] != "ok"]
    if failures:
        item = failures[0]
        lines += ["## 固定优先级失败样例", "",
                  f"批内 [{item['case_id']}]({item['trace_path']}) 的 "
                  f"{item['failed_id']} 号失败。{item['reason']}。"
                  "预检已验证串行可行性。该顺序下的既有预约和时限限制了后续搜索。"]
    else:
        free, missions = get_case("C5")
        data = read_json(ROOT / "artifacts" / "C5_B.json")
        recheck(data, "C5", "B", free, missions)
        l, c, r, p = (0, 0), (1, 0), (2, 0), (1, 1)
        manual = ((l, c, p, c, r), (r, r, c, l))
        hand = validate(free, missions, manual, HORIZON)
        require(data["failed_id"] == 1 and data["paths"] == [[[0, 0], [1, 0], [2, 0]]]
                and hand.status == "ok", "C5 counterexample failed")
        lines += [
            "## 为什么仍可能失败 · C5 在 90 对之外",
            "",
            "开放格只有 L=(0,0)、C=(1,0)、R=(2,0) 和侧袋 P=(1,1)。"
            "0 号从 L 去 R，1 号从 R 去 L。"
            "[实际失败记录](../../artifacts/C5_B.json) 保留了 0 号的 L–C–R 和失败机号 1。",
            "",
            "第 1 拍，0 号占 C，1 号只能留在 R。下一拍 0 号进入 R，"
            "1 号若留在 R 会同格，若去 C 会与 0 号换边。它也无法从 R 直接进入 P。"
            "先手的最短路被固定后，1 号没有合法后继。",
            "",
            "| 手写可行解 | t=0 | t=1 | t=2 | t=3 | t=4 |",
            "|---|---|---|---|---|---|",
            "| 0 号 | L | C | P | C | R |",
            "| 1 号 | R | R | C | L | L（停留） |",
            "",
            f"独立验轨通过，D={hand.D}，W={hand.W}，T={hand.T}。"
            "0 号先进入侧袋，让 1 号穿过中心。最后一格停留只用于对齐。"
            "手写解证明任务可行，不参与算法计分，也不用于修补失败。",
        ]
    return lines


def report_text(manifest, pairs, traces):
    n = len(pairs)
    both, only_a, only_b, neither = pair_counts(pairs)
    common = [(a, b) for a, b in pairs if a["status"] == b["status"] == "ok"]
    conflicts = [(a, b) for a, b in pairs if a["status"] == "conflict"]
    repaired = [(a, b) for a, b in conflicts if b["status"] == "ok"]
    free_repair = [a["case_id"] for a, b in repaired if b["extra_D"] == b["W"] == 0]
    complete_b = [b for _, b in pairs if b["status"] == "ok"]
    lines = [
        "# ZGAO-1 · 从独立最短路到固定优先级协调",
        "",
        f"在 {n} 组固定任务中，A 有 **{len(conflicts)}** 组轨迹发生冲突。"
        f"切换到 B 后，其中 **{ratio(len(repaired),len(conflicts))}** 全员按时到达且无冲突。"
        f"在这 {len(repaired)} 例中，按中位数计，相对单机下界{costs_text(repaired)}。",
        "",
        "## 全队结果",
        "",
        "| 方法 | 成功率 | 有冲突 | 无方案 | 非法 | 异常 | 顶点次数 | 换边次数 | 规划中位数（ms） |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method, rows in zip("AB", zip(*pairs)):
        status = Counter(r["status"] for r in rows)
        full = [r for r in rows if r["status"] in ("ok", "conflict")]
        vertex = sum(r["vertex"] for r in full) if full else "NA"
        swap = sum(r["swap"] for r in full) if full else "NA"
        ms = mid((r["plan_ms"] for r in rows), time=True)
        lines.append(f"| {method} | {ratio(status['ok'],n)} | {status['conflict']} | "
                     f"{status['no_plan']} | {status['invalid']} | {status['error']} | "
                     f"{vertex} | {swap} | {ms} |")
    lines += [
        "",
        f"完整 B 轨迹独立复核 **{len(complete_b)}/{len(complete_b)}**，"
        "非法动作和残留冲突均为 0。冲突按无序机对和时刻统计，"
        "同一案例可多次冲突。换边计出发拍，允许跟随。无方案时冲突计数留空，仍计入成功率分母。",
        "",
        "| 两法都成功 | 仅 A 成功 | 仅 B 成功 | 都失败 | 合计 |",
        "|---:|---:|---:|---:|---:|",
        f"| {both} | {only_a} | {only_b} | {neither} | {sum(pair_counts(pairs))} |",
        "",
        "## 为协调付出的代价",
        "",
        "对每架飞机取经独立 BFS 校验的单机最短距离。ΔD 等于 B 的移动总格数减去这些距离之和，"
        "ΔT 等于 B 的末达拍减去这些距离的最大值。W 是首次到达前的总等待拍数。"
        "以下三列分别取中位数，按任务计算，先求差再汇总。",
        "",
        "| B 成功样本 | 样本数 | ΔD（格） | W（拍） | ΔT（拍） |",
        "|---|---:|---:|---:|---:|",
    ]
    samples = [("全部", pairs), ("A 冲突、B 成功", repaired)]
    for kind, title in zip("SDN", ("稀疏 S", "密集 D", "窄通道 N")):
        samples.append((title, [(a, b) for a, b in pairs if a["map"] == kind]))
    for title, sample in samples:
        count, d, w, t = b_costs(sample)
        lines.append(f"| {title} | {count} | {d} | {w} | {t} |")
    lines += [
        "",
        f"全部 B 成功案例中，{sum(r['extra_D'] > 0 for r in complete_b)} 例多飞，"
        f"{sum(r['W'] > 0 for r in complete_b)} 例发生等待，"
        f"{sum(r['extra_T'] > 0 for r in complete_b)} 例末达拍超过下界。三类可能重叠。",
        "",
        f"有 {len(free_repair)} 个原本冲突的案例改走等长路径就避开了冲突，"
        f"没有等待或额外移动，分别为{'、'.join(f'`{v}`' for v in free_repair)}。",
        "",
        f"只有两法都成功的 {len(common)} 例能直接比较可执行方案。"
        f"逐例计算 B−A，D、W、T 的差值中位数依次为 "
        + "、".join(mid(b[k] - a[k] for a, b in common) for k in ("D", "W", "T"))
        + "。A 有冲突时，只使用其单机距离下界和冲突诊断。",
        "",
        "## 18 个固定分组",
        "",
        "每行 5 组位置。F 为全员从左往右，X 为奇数机号反向。"
        "转为可行一列的分母为该行 A 冲突数，分母为零时记 NA。"
        "最后三列的样本数等于该行 B 成功数，数值为中位数。",
        "",
        "| 地图 | 机数 | 方向 | A 成功 | B 成功 | 转为可行 | ΔD | W | ΔT |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for kind, size, mode in product("SDN", ("2", "4", "6"), "FX"):
        group = [(a, b) for a, b in pairs if (a["map"], a["n"], a["mode"]) == (kind, size, mode)]
        a_ok = sum(a["status"] == "ok" for a, _ in group)
        bad = [b for a, b in group if a["status"] == "conflict"]
        converted = sum(b["status"] == "ok" for b in bad)
        fraction = f"{converted}/{len(bad)}" if bad else "NA"
        count, d, w, t = b_costs(group)
        lines.append(f"| {kind} | {size} | {mode} | {a_ok}/5 | {count}/5 | {fraction} "
                     f"| {d} | {w} | {t} |")
    narrow = [(a, b) for a, b in pairs if a["map"] == "N" and a["n"] == "6"]
    forward = [(a, b) for a, b in narrow if a["mode"] == "F"]
    opposing = [(a, b) for a, b in narrow if a["mode"] == "X"]
    lines += [
        "",
        "窄通道六机组可以看出总体中位数掩盖的差异。同向 5 例的中位数为"
        + costs_text(forward) + "。对向 5 例则为" + costs_text(opposing)
        + "。这两组复用相同起终点行号，结论限于这些固定任务。",
        "", *case_notes(traces, pairs), "",
        "## 复核口径和适用范围",
        "",
        f"- 版本 `{manifest['version']}`，核心 `{manifest['core_version']}`。"
        f"{manifest['cpu']}，{manifest['os']}，Python {manifest['python']}。"
        "地图 17×13，四邻域，动作代价均为 1。第 144 拍可到达，首次抵达后留在目标。",
        "- 每例每法单独预热一次，单进程交替 AB、BA。只计搜索和预约，排除文件、验轨和渲染。"
        "先取同例同法 3 次的中位毫秒，再取 90 个中位数的中位数。时钟受机器负载影响。",
        "- 校验全部 540 行的输入、顺序、摘要和重复一致性，独立重验完整轨迹、距离下界及 D + W = 各机到达拍之和。"
        "仅以 180 条唯一方法记录统计。批次未重抽，手算案例单列。"
        "预检给出 90 组串行可行轨迹，只用于确认输入有解。",
        "- 3 张已知静态合成地图共用 5 组位置，同组的机数取嵌套子集。"
        "结果只描述这些离散样例，不代表真实城市的成功概率。固定顺序不能保证找到所有可行解或全局最优。"
        "本次未验证机体间距、感知误差、未知动态障碍、连续运动或实机安全。",
        "",
        "[逐例中位数](summary.csv) · [原始计时](raw.csv) · [环境与代码摘要](manifest.json)"
        " · [研究约定](../../TARGET.md) · [复现步骤](../../README.md)",
    ]
    return "\n".join(lines) + "\n"


def report(run):
    manifest, summary, pairs, traces = audit(run)
    results = {"summary.csv": summary_csv(summary),
               "report.md": report_text(manifest, pairs, traces)}
    for name, content in results.items():
        target = run / name
        if target.exists():
            require(target.read_bytes() == content.encode("utf-8"), f"refusing to replace {target}")
        else:
            with target.open("x", encoding="utf-8", newline="\n") as file:
                file.write(content)
    print(f"PASS | {len(summary)} unique records | 18 groups x 5 | "
          f"both/A only/B only/neither={pair_counts(pairs)} | n, extra_D, W, extra_T={b_costs(pairs)}")
    print(f"{run.as_posix()}/summary.csv and report.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    report(parser.parse_args().run)
