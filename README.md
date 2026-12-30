# ZGAO-1 · 复杂街区中的多无人机自主导航

**Autonomous Multi-UAV Navigation in Cluttered Urban Environments**  
选题前预研 v0.1 · 二维离线仿真 · Python 3.10+ · CPU

四架无人机从街区两侧进入同一条窄街。各自走最短路时，0 号和 1 号在第 8 拍同时进入 (8, 6)。按机号依次预约路径后，1、2、3 号分别等了 5、5、10 拍，2 和 3 号各多飞 2 格，最后一架在第 34 拍抵达。

![N-4-X-0 同步回放，左侧为独立最短路的冲突轨迹，右侧为按机号协调的无冲突轨迹](artifacts/comparison.gif)

[离线 GIF](artifacts/comparison.gif) · [实验报告](runs/v01/report.md) · [逐例结果](runs/v01/summary.csv) · [原始计时](runs/v01/raw.csv) · [核心版本](releases/ZGAO-1-core-v0.1-m6.zip)

## 固定优先级解决了多少冲突

在同一地图、同一有序起终点、同一时限下，共比较 90 对任务。独立检查器逐拍复核所有完整轨迹。只有全员按时抵达、动作合法且没有顶点或换边冲突，才记为全队成功。

| 方法 | 全队成功 | 有冲突的任务 | 顶点次数 | 换边次数 | 单例规划耗时中位数 |
|---|---:|---:|---:|---:|---:|
| A · Independent A* | 24/90 | 66 | 480 | 35 | 0.171 ms |
| B · Prioritized Planning + Space-Time A* | 90/90 | 0 | 0 | 0 | 0.831 ms |

**A 原有冲突的 66 例，B 全部通过。** 在这 66 例中，相对单机最短路下界，额外移动、总等待和末达时间增量的中位数分别为 **2 格、3 拍、1 拍**。全部 90 例对应的中位数为 0 格、1 拍、0 拍。两法都成功的 24 例才可直接比较可执行方案。

窄街六机对向的 5 例中，总等待中位数达到 51 拍，末达时间比下界多 19 拍。每种地图、机数和方向只测 5 组固定位置，且不同机数组共享部分任务。这些数字只描述本次测试集。

## 为什么有解也会失败

[批次外用例 C5](artifacts/C5_B.json) 只有一条走廊和一个侧格。两机要交换左右两端。

```text
L — C — R
    |
    P
```

0 号先选 L–C–R。第 1 拍 C 已被占，1 号只能等在 R。第 2 拍留在 R 会同格，进入 C 又会换边，所以 B 返回 `no_plan` 并保留 0 号的路径。若手写 0 号 L–C–P–C–R、1 号 R–R–C–L，则两机都能通过。[手写解已通过独立验轨](tests/test_validate.py)。固定顺序会错过可行解，也不保证全局最优。

## 实验约定

- 固定输入为 3 张 17×13 地图 × 2/4/6 架 × 同向或对向 × 5 组位置。预检用串行见证证明每个输入可行，规划器只使用地图和有序任务。
- 左上角为 (0,0)，向右和向下为正。每拍走一格或原地等候，首次到达即停留，最晚可在第 144 拍到达。允许跟随，禁止同格和反向换边。
- A 使用二维 A*。B 按输入 ID 依序在 (x,y,t) 搜索，预约完整路径和终点。两法均使用曼哈顿距离，以 (g+h, h, 入队序号) 打破平局，先右、下、左、上，B 最后考虑等待。
- D 统计移动格数，W 统计抵达前等待拍数，T 为全队最晚首次到达拍。补齐帧不计入 D 或 W。每条完整记录均复核 D + W 等于各机到达拍之和。
- 计时只包含单进程规划及预约。每例每法预热 1 次，交替先后顺序跑 3 次，先取逐例中位数，再取 90 例的中位数。硬件及输入摘要见[批次清单](runs/v01/manifest.json)。

## 本地复现

从项目根目录运行，使用普通 Python，保持断言开启。算法、验轨、批跑和报告只依赖标准库。回放用 Pillow，Windows 优先使用微软雅黑，缺少中文字体时使用英文。发布内容已含原始轨迹、GIF、正式批次 `runs/v01` 和独立复现批次 `runs/repro`。

下面以 Windows PowerShell 为例。每次批跑都必须选择尚不存在的目录，避免覆盖历史结果。仓库中的验收批次使用 `runs/repro`，再次复现请使用下面的新目录。

```powershell
python -m venv .venv-repro
$py = ".\.venv-repro\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py checks/preflight.py
& $py -m unittest discover -s tests -v
& $py -m src.independent
& $py -m src.demo --case N-2-X-0 --methods A B
& $py -m src.demo --case N-4-X-0 --methods A B
& $py -m src.demo --case C2 --methods A B
& $py -m src.demo --case C5 --methods A B
& $py -m src.render --case N-4-X-0
& $py -m unittest tests.test_render -v
& $py -m src.benchmark --repeat 3 --out runs/repro-local
& $py -m src.report --run runs/repro-local
& $py -m checks.compare runs/v01 runs/repro-local
```

在已激活的虚拟环境中，可将 `& $py` 写为 `python`。首次正式批跑使用 `python -m src.benchmark --repeat 3 --out runs/v01` 和 `python -m src.report --run runs/v01`。仓库已附这个批次，直接检查两份发布数据可运行 `python -m checks.compare runs/v01 runs/repro`。

预检应显示 90 组任务、360 条可达单机路线和 90 组串行见证。两个发布批次各有 540 条计时和 180 条去重记录。对比程序检查输入和代码摘要、原始行、轨迹字节、状态、非计时指标、报告及核心存档。耗时和机器信息可随环境变化。若出现断言或校验失败，保留原批次和日志，定位后另开目录重跑。

## 一分钟演示

| 时间 | 演示要点 |
|---|---|
| 0–10 秒 | 说明固定地图、四机对向、同一高度和一格宽通道。 |
| 10–25 秒 | 播放左侧 A，在 t=8 指出 0、1 号同格，再看 t=9 红框内两次换边。 |
| 25–45 秒 | 对照右侧 B 的等待双环和逐机代价。说明总等待 20 拍，最后到达为第 34 拍。 |
| 45–60 秒 | 报告 66/66 的冲突转换结果，再用 C5 解释先手堵路。 |

## 范围和记录

本项目仅验证同高度、已知静态栅格中的离散路径。尚未验证连续运动、真实机体间距、传感误差、未知动态障碍或实机安全。后续范围待与导师确认。预研约定与测试结果均不代表导师承诺。

- [研究边界与两篇方法资料](TARGET.md) · [任务清单](TODO.md) · [逐项验收记录](DONE.md)
- [核心版本校验值](releases/ZGAO-1-core-v0.1-m6.zip.sha256) · [复现报告](runs/repro/report.md) · [复现核验日志](evidence/M10.txt)
