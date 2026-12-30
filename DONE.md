# DONE ｜ZGAO-1 预研记录与交接

**2026-12-30 · v0.1 · 6/10 · 0/90 对。**  
第二阶段 M4–M6 通过。核心版本为 [ZGAO-1-core-v0.1-m6.zip](releases/ZGAO-1-core-v0.1-m6.zip)，下一项为 M7。  
以下原始里程碑和占位表保留为开工记录。最新验收见 [M6](#m6)，逐项记录按时间追加。

## 已核实的准备工作

| 日期 | 项目 | 证据与结论 |
|---|---|---|
| 2026-12-30 | P0 任务边界 | 港大 `projectDetails-2026-27-ZGAO-1.pdf` 第 1 页项目要求与预期成果，第 2 页技能。选二维、集中式、离线仿真，见 [TARGET](TARGET.md) |
| 2026-12-30 | P1 对照设计 | 固定输入、两种方法、运动和冲突规则、失败分类、配对统计及预算。执行清单 M1–M10 已排定 |
| 2026-12-30 | P2 输入预检通过 | Windows，Python 3.10.11，标准库。[预检脚本](checks/preflight.py) 核查 90 个唯一场景、360 条单机任务，逐一验证 90 组串行可行轨迹。最晚完成 118 拍，H=144 |

在解压后的项目根目录运行 `python checks/preflight.py`。不使用 `-O`。已实测得到以下输出。

```text
INPUT PASS | 90 cases | 360 routes reachable | 90 serial witnesses
Max serial makespan: 118 ticks | horizon: 144
BFS totals by map for F (2/4/6): {'S': [158, 310, 460], 'D': [176, 346, 514], 'N': [188, 382, 578]}
No planner benchmark has been run by this script.
```

BFS 数字分别为每种地图下 2、4、6 机在 5 组 F 任务中的单机最短距离之和。X 只改变部分任务的起终方向，无向图距离相同。118 拍是这套串行示例的最大值，不能当作最优值或 B 的成绩。脚本中的串行方法只用于验证输入。正式检查器应独立编写，并覆盖有冲突和非法路径的情况。

## 里程碑

| 节点 | 当前状态 | 通过所需证据 |
|---|---|---|
| M1–M3 输入、验轨、最短路 | 未开始 | 负例定位正确，每条单机距离均与 BFS 一致 |
| M4–M6 核心算法 | 未开始 | 五个手算用例、两组窄街双方法输出和完整单测日志 |
| M7–M8 展示与批跑 | 未开始 | 同步回放、90 对任务、540 条原始计时记录 |
| M9–M10 分析与复现 | 未开始 | 四格表、失败分析、干净环境复现结果 |

## 每完成一项，复制后填写

```text
日期及任务编号 / 负责人 / 本项用时 / 累计用时
版本或 commit / 变更文件
实际运行的命令 / 输入 ID / 预期行为
实测结果 / 通过数及总数 / 证据路径
判定 PASS 或 BLOCKED / 限制与待查原因
下一项及第一条命令
```

只有 PASS 才勾选 TODO。发生回归时撤销相应勾选，保留原记录，追加修复依据。BLOCKED 要写明最小复现、已尝试办法和下一步。不得将写完代码、生成图片或预检通过计为正式算法验收。

## 正式结果占位

| 项目 | 实测 |
|---|---|
| 批次 / 版本 / 复现实验目录 | 待运行 |
| 两法都成功 / 仅 A / 仅 B / 都失败 | 待运行，四项之和应为 90 |
| A 有冲突且 B 成功 / A 有冲突 | 待运行 |
| B 完整输出中非法或有冲突的条数 | 待运行，验收要求为 0 |
| B 成功样本数与距离增量、等待、时长增量中位数 | 待运行 |
| A、B 规划耗时及统计口径 | 待运行 |
| 失败或反例 / 局限 / 一分钟演示路径 | 待运行 |

## 暂缓项

暂无新增项。只记录“想法、可能解决的问题、何时重评”。v0.1 结束前不转入开发。

<!-- accepted 2026-12-30T11:34:33+00:00 -->
### M1

**固定输入与接口 · PASS**  
2026-12-30 11:34:33 UTC · Codex · v0.1-m1 · 本项 0:02:09 · 累计 0:02:09

- 修改　`src/__init__.py`、`tests/__init__.py`、`checks/__init__.py`、`src/cases.py`、`tests/test_cases.py`，同步更新 `TODO.md`、`DONE.md` 和验收日志。
- 命令　`python --version`、`python checks/preflight.py`、`python -m unittest tests.test_cases -v`。
- 实测　Python 3.10.11，预检与 P2 逐项一致。90 个唯一 ID、360 条任务、90 组串行见证，最大 118 拍，H=144。3/3 测试通过，含方向、N-4-X-0、C1–C5 与失败前缀。 [Log](evidence/M1.txt)
- 问题与边界　预检不计作算法成绩。`checks/preflight.py` 保持原样，SHA-256 为 `8c2eb61c4841e0e2b00a2ee5c417abba531a77ab668afc13737d2e61e80c4402`。目录没有 Git 仓库，M6 将用本地 ZIP 和校验值存档。
- 后续　M2，`python -m unittest tests.test_validate -v`。

<!-- accepted 2026-12-30T11:36:20+00:00 -->
### M2

**独立验轨 · PASS**  
2026-12-30 11:36:20 UTC · Codex · v0.1-m2 · 本项 0:01:47 · 累计 0:03:56

- 修改　`src/validate.py`、`tests/test_validate.py`，同步更新 `TODO.md`、`DONE.md` 和验收日志。
- 命令　`python -m unittest tests.test_validate -v`（两次）。
- 实测　复测 12/12。C1 在 t=2 的 (2,2) 有 1 对顶点冲突，C2 在 t=0 有 1 对换边，C3 在 t=2 穿过已占领的终点。C4 和 C5 手写可行解通过。覆盖非法动作、重复端点、缺机、等待、跟随、三机同格与时限。 [Log](evidence/M2-2.txt)
- 问题与边界　[首测 11/12](evidence/M2.txt)。测试中将 C5 的手算距离误写为 5。按原路线 L-C-P-C-R 移动 4 次，R-R-C-L 移动 2 次、等 1 拍，故 D=6，W=1，T=4，6+1=4+3。已更正断言，未改场景、手写路径或计数规则。按 [Stern 等 §2](https://arxiv.org/abs/1906.08291) 区分跟随和换边，按 TARGET 采用首次到达即停留。
- 后续　M3，`python -m unittest tests.test_astar -v`。

<!-- accepted 2026-12-30T11:36:57+00:00 -->
### M3

**空间 A* · PASS**  
2026-12-30 11:36:57 UTC · Codex · v0.1-m3 · 本项 0:00:37 · 累计 0:04:33

- 修改　`src/astar.py`、`tests/test_astar.py`，同步更新 `TODO.md`、`DONE.md` 和验收日志。
- 命令　`python -m unittest tests.test_astar -v`。
- 实测　4/4 测试通过。固定 90 例中 360/360 条轨迹逐条等于独立 BFS 最短距离，均通过 M2，无等待。F 和 X 各自的 2/4/6 机汇总均为 S [158,310,460]、D [176,346,514]、N [188,382,578]，与 P2 一致。单点、不可达和平局顺序通过。 [Log](evidence/M3.txt)
- 问题与边界　BFS 只作测试参照。逐机最短不保证同步后无冲突。
- 后续　M4，`python -m unittest tests.test_independent -v`。

**第一阶段小结**　输入冻结，独立验轨覆盖正反例。单机距离下界已核实，尚未统计全队表现。

<!-- accepted 2026-12-30T11:38:33+00:00 -->
### M4

**未协调基线 A · PASS**  
2026-12-30 11:38:33 UTC · Codex · v0.1-m4 · 本项 0:01:36 · 累计 0:06:09

- 修改　`src/independent.py`、`src/trace.py`、`tests/test_independent.py`、[cross_A.json](artifacts/cross_A.json)，同步更新 `TODO.md`、`DONE.md` 和验收日志。
- 命令　`python -m unittest tests.test_independent -v`、`python -m src.independent`。
- 实测　6/6 测试通过。C1 顶点冲突 1 次，t=2，ID 0/1，(2,2)，D/W/T=8/0/4。C2 首拍换边 1 次、顶点 0 次。C3 的 1 号在 t=1 到达、t=2 被穿越。C4 无冲突，C5 同格 1 次。不可达前缀和无效输出分别判定。 [Log](evidence/M4.txt)
- 问题与边界　冲突路线保留作诊断和下界，不能当作可执行方案。无方案时不填写全队指标。
- 后续　M5，`python -m unittest tests.test_spacetime -v`。

<!-- accepted 2026-12-30T11:40:19+00:00 -->
### M5

**时空 A* 与预约表 · PASS**  
2026-12-30 11:40:19 UTC · Codex · v0.1-m5 · 本项 0:01:46 · 累计 0:07:55

- 修改　`src/spacetime.py`、`tests/test_spacetime.py`，同步更新 `TODO.md`、`DONE.md` 和验收日志。
- 命令　`python -m unittest tests.test_spacetime -v`（两次）。
- 实测　[首轮](evidence/M5.txt)及独立构造边界用例后的复测均为 10/10。空预约表下 360/360 到达拍与 M3 相同。C3 的 1 号先等 2 拍，t=3 首次进目标。验证起点、未来目标占用、换边、合法跟随、离开后重访和等待。第 144 拍可达，第 145 拍被拒。 [Log](evidence/M5-2.txt)
- 问题与边界　按 [Silver 2005 的 Cooperative A* 小节](https://studylib.net/doc/13705891/cooperative-pathfinding-david-silver) 核对时空状态和预约表。原出版链接未能直读，查阅同文镜像。时间上限、动作顺序与首次抵达规则遵循 TARGET。未改固定输入。
- 后续　M6，`python -m unittest discover -s tests -v`，随后运行两条指定 demo。

<!-- accepted 2026-12-30T11:41:42+00:00 -->
### M6

**完整协调器 B 与核心存档 · PASS**  
2026-12-30 11:41:42 UTC · Codex · v0.1-m6 · 本项 0:01:23 · 累计 0:09:18

- 修改　`src/prioritized.py`、`src/demo.py`、`tests/test_prioritized.py`、`artifacts/{N-2-X-0,N-4-X-0,C2,C5}_{A,B}.json`、`releases/` 核心 ZIP 与校验值。发布版 `evidence/M2.txt` 仅隐去本机目录，原失败日志保留在本地，同步更新 `TODO.md`、`DONE.md` 和验收日志。
- 命令　`python -m unittest discover -s tests -v`，`python -m src.demo --case N-2-X-0 --methods A B`、`python -m src.demo --case N-4-X-0 --methods A B`，同命令另跑 `C2`、`C5`。
- 实测　42/42 测试通过，四份窄街 JSON 重新读入独立验轨。N-2-X-0 的 A 有 1 次顶点冲突，D/W/T=32/0/16，B 通过 32/5/21。N-4-X-0 的 A 有 3 次顶点、2 次换边，76/0/22，B 通过 80/20/34，到达拍 16、21、29、34。两例首次冲突均为 ID 0/1 在 t=8 的 (8,6)。 [Log](evidence/M6.txt)
- 问题与边界　C1、C3、C4 通过。[C2](artifacts/C2_B.json) 和 [C5](artifacts/C5_B.json) 均在 1 号返回 no_plan，保留 0 号路径，团队指标为空。C5 的手写解已独立通过，固定顺序可能错过可行解。
- 后续　M7，`python -m src.render --case N-4-X-0`。

**第二阶段小结**　核心版本 `v0.1-m6` 固定两法与检查器，保留单测日志、窄街原始轨迹及失败前缀。存档校验值见 [SHA-256](releases/ZGAO-1-core-v0.1-m6.zip.sha256)。
