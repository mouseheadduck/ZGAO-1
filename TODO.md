# TODO ｜ZGAO-1 执行清单

**从 M1 开始。先完成可验证的规划器，再做展示。**  
[目标与约束](TARGET.md) · [交接记录](DONE.md) · [输入检查脚本](checks/preflight.py)

每次开工先查 DONE 的当前状态，再读 TARGET，执行本页最早未通过项。一次只处理一项，验证通过后再勾选，并写入命令、实测和证据。修复同一问题两次仍失败，先缩到最小反例。以下除输入检查脚本外均为拟建文件或拟定命令。

| 阶段 | 任务 | 预算 | 结束时应该能看到 |
|---|---|---:|---|
| 第 1 次 | M1–M3 | 3 h 15 min | 独立检查器能抓错，单机最短距离与 BFS 一致 |
| 第 2 次 | M4–M6 | 4 h 30 min | 一对原始与协调轨迹，含可复现的失败原因 |
| 第 3 次 | M7–M8 | 2 h 15 min | 离线演示和完整原始结果 |
| 第 4 次 | M9–M10 | 2 h | 配对统计、局限、可复现交付 |

总预算 12 小时，另外最多 2 小时修错。允许将一次拆成多个工作段。以验收结果决定是否进入下一步。

## 1　先写判定标准与单机搜索

- [x] **M1 · 30 min ｜固定输入与接口**　在解压后的项目根目录用 Python 3.10+ 运行 `python checks/preflight.py`，对照 DONE。新建 `src/__init__.py`、`tests/__init__.py`、`checks/__init__.py` 与 `src/cases.py`。只从预检模块取 `cases()` 和 `HORIZON`。另建下方微型用例。统一 `plan(free, missions, H)` 输入，返回逐机点列、首个失败 ID 和原因。验收 90 个唯一 ID、360 条任务、坐标方向正确。不得修改其他课题的目录。 [PASS](DONE.md#m1)
- [x] **M2 · 75 min ｜独立验轨**　写 `src/validate.py` 和 `tests/test_validate.py`。先用手写轨迹逐一验证 C1–C5，另测越界、跳格、穿墙、缺机、目标错误、到达后离开、等候、三机同格、同向跟随、重复起点。报告首个冲突类型、时刻、机对和格或边。验收 `python -m unittest tests.test_validate -v` 全过。 [PASS](DONE.md#m2)
- [x] **M3 · 90 min ｜空间 A***　写 `src/astar.py` 和 `tests/test_astar.py`。验证起终点相同返回单点，完全隔离返回无路，平局可复现。用独立 BFS 校验全部 360 条单机任务的每条最短距离，用 M2 检查每条轨迹。距离汇总对照 DONE。验收 `python -m unittest tests.test_astar -v`，360 条全部一致。 [PASS](DONE.md#m3)

## 2　实现核心算法，到此先存档

- [x] **M4 · 60 min ｜未协调基线 A**　写 `src/independent.py` 和 `tests/test_independent.py`。统一从第 0 拍出发，完整保留冲突轨迹。C1 恰在 t=2 同格一次，C2 恰有一次换边，C3 在补齐终点后发生冲突。保存 `artifacts/cross_A.json`。验收 `python -m unittest tests.test_independent -v`。 [PASS](DONE.md#m4)
- [x] **M5 · 90 min ｜时空 A* 与预约表**　写 `src/spacetime.py` 和 `tests/test_spacetime.py`。分别测试目的格被占、反向边被占、原地等待、同格不同时间可重访、未来穿越终点、恰好 H 到达与 H+1 超限。无预约时到达拍等于 M3 最短距离。C3 低优先级机首次到达必须是 t=3。验收 `python -m unittest tests.test_spacetime -v`。 [PASS](DONE.md#m5)
- [x] **M6 · 120 min ｜完整协调器 B**　写 `src/prioritized.py`、`src/demo.py` 和 `tests/test_prioritized.py`。按 ID 预约，失败保留原因。C1、C3、C4 应通过，C2、C5 按预期返回无方案。对 `N-2-X-0` 和 `N-4-X-0` 跑 A、B，输出 `artifacts/<case_id>_<method>.json`，含地图、任务、轨迹、状态、冲突清单和 D/W/T。两例均须看到 A 冲突、B 全员合法到达且无冲突。验收全量单测和下方两条 demo 命令。立即保存核心版本，记录实测，未通过前不做界面。 [PASS](DONE.md#m6)

```powershell
python -m unittest discover -s tests -v
python -m src.demo --case N-2-X-0 --methods A B
python -m src.demo --case N-4-X-0 --methods A B
```

### 五个手算用例

以下只开放列出的格子，未画出的格子均不可走。先写预期，不能根据程序输出来改答案。除特别说明外按列出顺序规划。

| 用例 | 开放格与任务 | 必须观察到的现象 |
|---|---|---|
| C1 十字路口 | 5×5 仅 x=2 或 y=2 通行。0 号 (0,2)→(4,2)，1 号 (2,0)→(2,4) | A 在 (2,2) 顶点冲突，D=8、W=0、T=4。B 让 1 号等 1 拍，D=8、W=1、T=5 |
| C2 换位 | 仅 (0,0)、(1,0)，两机互换 | A 无同格但首拍换边。B 的 1 号无路 |
| C3 提前占终点 | y=0 且 x=0…4，另开 (2,1)。0 号 (0,0)→(4,0)，1 号 (2,1)→(2,0) | A 的 1 号在 t=1 到达，t=2 被穿越。B 必须等 2 拍再进目标，t=3 到达 |
| C4 无干扰 | 3×2 全通行，两机各沿一行从 x=0 到 x=2 | 两法均 D=4、W=0、T=2，冲突为零 |
| C5 有解但先手堵路 | L=(0,0)，C=(1,0)，R=(2,0)，P=(1,1)。0 号 L→R，1 号 R→L | 固定优先级先走 L-C-R，1 号无路。手写解 0 号 L-C-P-C-R，1 号 R-R-C-L，验轨应通过。记录为方法局限 |

## 3　做一次能讲清楚的对照

- [x] **M7 · 75 min ｜同场景回放**　`python -m src.render --case N-4-X-0` 只读取 M6 的 JSON。并排显示 A、B，相同坐标、颜色、时间轴和机号。停在首次冲突，标出格子或边，注明 A 为冲突轨迹。右侧指出实际让行或绕行者，结束显示到达数、D/W/T、冲突数及“2D simulation”。验收 `artifacts/comparison.gif` 或同一张 PNG 的冲突前、冲突时、抵达三列。渲染到时即用 PNG。禁止重算、美化或手改路线。 [PASS](DONE.md#m7)
- [x] **M8 · 60 min ｜冻结后批跑**　`python -m src.benchmark --repeat 3 --out runs/v01`。固定输入和代码版本，交替 A/B 先后次序，单独预热，重建预约表。每对输入两法均跑，写 `raw.csv`、`manifest.json`、逐例轨迹和失败原因。清单记版本、Python、操作系统、CPU、H、顺序及预检结果。验收 90 对、180 个唯一方法记录、540 条计时行。失败也逐次留行，指标不适用写 NA，禁止失败重抽。 [PASS](DONE.md#m8)

最低原始表字段如下。重复执行时另建批次目录，不能覆盖旧结果。

```text
case_id,map,n,mode,row_set,method,repeat,status,failed_id,reason,vertex,swap,D,W,T,plan_ms,trace_path
```

## 4　复现、解释、停止

- [x] **M9 · 75 min ｜结论与反例**　`python -m src.report --run runs/v01`。去重三次重复，只将计时取中位数。生成 `summary.csv` 和 `report.md`。检查四格表和为 90、每组 5 例、B 的完整路径全部通过独立复核、距离下界和等待恒等式成立。列出一例成功和一例失败，若 B 在 90 例均成功，用 C5 并注明它在批次外。对照 A 的冲突方案时只作下界解释。 [PASS](DONE.md#m9)
- [x] **M10 · 45 min ｜干净环境复现**　写 `README.md`、`requirements.txt`，列明安装、预检、单测、演示、批跑与报告命令。从新环境按原顺序跑一遍，结果放 `runs/repro`。与 v01 对照，除时钟、路径前缀和环境元数据外，状态、轨迹及指标一致。检查图片与 JSON 对齐。记录版本、限制与下一步。验收通过即停，不自动推送或联系导师。 [PASS](DONE.md#m10)

**一分钟讲解顺序**　前 10 秒交代任务和假设，接着 15 秒展示基线的首次冲突，再用 20 秒解释等待或绕行，最后 15 秒展示真实统计和 C5。若模型未通过，明确展示失败位置。

## 范围变更

新想法只登记在 DONE 的“暂缓项”。发现输入或检查器错误，先保存最小反例和旧批次，再修正、更新版本并重跑受影响的两法。遇到耗时压力先取消动图和排版。不能删掉冲突检查、失败样例、固定输入或复现要求。
