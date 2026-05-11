# 决策层 FTIR 反演框架实验方案修订版

## 1. 本次修订的核心结论

这版修订专门补强四个 reviewer 很容易质疑的点：

1. **结果是否偶然**
   仅做一次 synthetic calibration、一次噪声采样、一次 percentile normalization，统计说服力偏弱。必须引入重复实验，报告 **mean ± std**。

2. **参数是否脆弱**
   阈值 $Q_{thr}$、权重 $w_F/w_V$、suppression mask 的 $\sigma$ 等关键参数，不能只给默认值，至少要有一个小节做敏感性分析。

3. **decision-layer 是否真的优于 always multi-beam**
   如果论文要强调工程优势，只和 single-beam 或 stepwise ablation 对比还不够，必须补一个 **always multi-beam baseline**。

4. **工程收益是否可量化**
   需要把 **full multi-beam** 和 **routing** 的精度与 runtime 放在同一张表或同一张图中，明确展示“精度几乎不损失，时间显著下降”或者“精度更好且时间更低”的证据。

因此，修订后的实验体系不再只是：

- forward model sanity check
- ablation
- boundary behavior
- benchmark summary

还必须扩展为：

- **重复性与稳健性统计**
- **关键超参数敏感性分析**
- **routing vs always multi-beam 工程对比**
- **多随机条件下的一致性验证**

---

## 2. 为什么这四项必须补

### 2.1 重复实验是为了防止“偶然幸运 split”

当前论文的阈值来自 synthetic calibration split，若只在单一 synthetic split 上确定阈值，再在 benchmark 上报告一次结果，reviewer 很容易提出三类质疑：

1. synthetic split 是否碰巧有利于当前阈值。
2. percentile normalization 的选择是否碰巧把 $F$ 和 $V$ 拉到了有利范围。
3. 随机噪声样本是否刚好让边界行为更稳定。

所以必须把 calibration 过程扩展为多次重复，并报告：

- $Q_{thr}$ 的波动范围
- false-trigger / missed-trigger 的均值与方差
- benchmark cross-angle consistency 的均值与方差
- runtime 的均值与方差

### 2.2 参数敏感性是为了防止“方法只在默认参数有效”

如果论文里只写：

- $w_F = w_V = 0.5$
- suppression mask $\sigma = 10$
- percentile normalization 使用 $(P_5, P_{95})$

但没有展示轻微变化后方法是否仍稳定，reviewer 会怀疑：

- 路由边界是否极度依赖某组手工参数
- 方法是否需要 dataset-specific 调参
- 工程落地时是否难以迁移到其他材料或仪器

### 2.3 always multi-beam 是必须出现的工程对照

你论文现在的叙事核心是：

> 不是所有 spectrum 都值得走 multi-beam optimization，decision-layer 的作用在于按 fringe quality 做有条件路由。

既然如此，reviewer 会自然追问：

> 那为什么不直接对所有样本都用 full multi-beam？

如果你没有这个 baseline，文章的工程优势主张就缺一块最关键的证据。

### 2.4 精度和 runtime 必须并列展示

如果只展示精度而不展示时间，decision-layer 的工程优势不充分。
如果只展示时间而不展示精度，reviewer 会担心你只是“省时间但牺牲精度”。

所以必须把这两者放在同一套实验中，形成完整论证：

- **single-beam**：最快，但精度不足
- **always multi-beam**：最慢，理论上更充分
- **routing**：接近 multi-beam 的精度，但显著更快

---

## 3. 修订后的完整实验主线

修订后，整篇实验应分成七条主线：

1. **Forward-model sanity check**
2. **Stepwise ablation**
3. **Routing boundary and failure-mode analysis**
4. **Reproducibility under repeated random conditions**
5. **Sensitivity analysis of routing parameters**
6. **Routing vs always multi-beam engineering comparison**
7. **Final benchmark summary with mean ± std**

其中新增的第 4、5、6 条，是本次修订的重点。

---

## 4. 新增实验一：重复实验与 mean ± std 统计

## 4.1 实验目标

证明以下结论不是单次试验偶然得到的：

1. routing 的 cross-angle consistency 改进具有重复性。
2. false-trigger / missed-trigger 不是个别噪声样本造成的偶然结果。
3. 阈值冻结之后，在多次 synthetic calibration 变化下仍能稳定泛化。

## 4.2 需要重复的三个随机源

### 随机源 A：synthetic noise realization

对相同的 synthetic forward model 参数，每次重新采样：

- Poisson noise
- Gaussian noise
- baseline drift 系数
- fringe degradation pattern

### 随机源 B：synthetic calibration split

对 synthetic 数据进行多次重新划分，例如：

- calibration-train
- calibration-val
- stress-test split

每一次 split 都独立确定阈值 $Q_{thr}$，然后冻结后再跑 benchmark。

### 随机源 C：percentile normalization choice

对 $F$ 和 $V$ 的归一化边界做多组设定，例如：

- $(P_1, P_{99})$
- $(P_5, P_{95})$
- $(P_{10}, P_{90})$

这一步很关键，因为 $Q$ 本身依赖归一化尺度，如果只用一组 percentile，reviewer 会质疑边界是否被人为塑造。

---

## 4.3 推荐的重复实验协议

建议最少做 **3 × 5 × 3** 的组合，若算力允许，推荐 **5 × 5 × 3**：

- 随机噪声种子数：$N_{noise} = 5$
- synthetic split 重复数：$N_{split} = 5$
- percentile normalization 方案数：$N_{norm} = 3$

则总实验次数：

$$
N_{total} = N_{noise} \times N_{split} \times N_{norm}
$$

推荐主实验：

$$
N_{total} = 5 \times 5 \times 3 = 75
$$

这 75 次实验每次都执行完整流程：

1. 生成 synthetic calibration 数据
2. 划分 calibration split
3. 计算 $F, V$
4. 在当前 percentile normalization 下得到 $\tilde F, \tilde V$
5. 计算 $Q$
6. 通过代价敏感准则确定 $Q_{thr}$
7. 冻结阈值
8. 在 benchmark 上运行 routing
9. 记录各项指标

---

## 4.4 每次重复实验要保存的指标

### calibration 阶段指标

- 最优阈值 $Q_{thr}$
- calibration 上的 $P_{FP}$
- calibration 上的 $P_{FN}$
- cost value $C(Q_{thr})$
- 路由到 multi-beam 的比例

### benchmark 阶段指标

- 4H-SiC 的 cross-angle consistency
- Si reference 的 cross-angle consistency
- inter-method deviation
- false-trigger rate
- missed-trigger rate
- single-beam 平均耗时
- multi-beam 平均耗时
- routing 平均耗时
- 相对 always multi-beam 的 speedup

---

## 4.5 最终统计方式

对每个主指标都报告：

$$
\text{mean} \pm \text{std}
$$

必要时补充：

- median
- IQR
- min / max

建议主文中至少给出：

- mean ± std

附录中补：

- boxplot
- violin plot
- full seed-wise table

---

## 4.6 结果表建议

### 表 A：重复实验总体统计表

| Metric | Routing | Always Multi-beam | Single-beam |
|---|---:|---:|---:|
| Cross-angle consistency on 4H-SiC (%) | mean ± std | mean ± std | mean ± std |
| Cross-angle consistency on Si (%) | mean ± std | mean ± std | mean ± std |
| Inter-method deviation (%) | mean ± std | N/A | N/A |
| False-trigger rate (%) | mean ± std | N/A | N/A |
| Missed-trigger rate (%) | mean ± std | N/A | N/A |
| Runtime per spectrum (s) | mean ± std | mean ± std | mean ± std |
| Speedup vs always multi-beam (×) | mean ± std | 1.0 | > 1 |

### 表 B：阈值稳定性统计表

| Normalization | $Q_{thr}$ mean ± std | $P_{FP}$ mean ± std | $P_{FN}$ mean ± std |
|---|---:|---:|---:|
| $(P_1,P_{99})$ |  |  |  |
| $(P_5,P_{95})$ |  |  |  |
| $(P_{10},P_{90})$ |  |  |  |

---

## 4.7 对应图片建议

### 图 A：跨重复实验的主指标箱线图

横轴：方法

- single-beam
- always multi-beam
- routing

纵轴：

- 4H-SiC cross-angle consistency

用途：展示 routing 不是一次幸运结果，而是在多次重复中整体更稳。

### 图 B：阈值 $Q_{thr}$ 的分布图

横轴：不同 normalization 方案

纵轴：每次实验得到的 $Q_{thr}$

用途：展示阈值虽有波动，但落在较窄区间，说明 decision boundary 有稳定性。

---

## 5. 新增实验二：关键参数敏感性分析

## 5.1 实验目标

证明 routing 并不依赖单一精调参数，而是在合理邻域内具有稳健性。

## 5.2 必做参数

至少分析以下三类参数：

### 参数 1：阈值 $Q_{thr}$

虽然主协议中 $Q_{thr}$ 由 calibration 自动确定，但 sensitivity analysis 必须额外测试在阈值附近偏移时，系统性能如何变化。

推荐测试：

$$
Q_{thr}^* + \Delta, \quad \Delta \in \{-0.10,-0.05,0,+0.05,+0.10\}
$$

其中 $Q_{thr}^*$ 为 calibration 得到的最优阈值。

### 参数 2：权重 $w_F, w_V$

推荐扫描：

- $(0.2, 0.8)$
- $(0.4, 0.6)$
- $(0.5, 0.5)$
- $(0.6, 0.4)$
- $(0.8, 0.2)$

目的：检验结果是否严重依赖“结构清晰度”与“对比度”之间的手工平衡。

### 参数 3：suppression mask 的 $\sigma$

推荐测试：

$$
\sigma \in \{5, 10, 15, 20\}\;\text{cm}^{-1}
$$

目的：检验 Reststrahlen 区域抑制宽度变化是否会明显改变 thickness estimation 与路由边界。

---

## 5.3 建议补做参数

### 参数 4：percentile normalization 边界

- $(P_1, P_{99})$
- $(P_5, P_{95})$
- $(P_{10}, P_{90})$
- $(P_{20}, P_{80})$

### 参数 5：代价权重比 $\lambda_{FN}/\lambda_{FP}$

推荐测试：

- 1:1
- 2:1
- 3:1
- data-driven ratio

因为 missed-trigger 在你这篇文章里通常比 false-trigger 更关键，这组实验能更清楚地展示 routing 的 design preference。

### 参数 6：multi-beam 优化迭代上限或容差

工程上很有价值，因为 runtime 和精度会一起变化。

---

## 5.4 参数敏感性实验设计原则

每次只改变一个参数，其他参数固定为默认值：

- $w_F = w_V = 0.5$
- $\sigma = 10$
- normalization = $(P_5, P_{95})$
- optimization method = L-BFGS-B

同时每组参数建议仍保留 **多随机种子重复**，最终报告 mean ± std，而不是单次曲线。

---

## 5.5 需要观察的指标

每组参数都至少观察：

- 4H-SiC cross-angle consistency
- Si cross-angle consistency
- false-trigger rate
- missed-trigger rate
- routing ratio to multi-beam
- runtime per spectrum

其中最关键的是看是否出现以下情况：

1. 轻微参数变化导致性能剧烈震荡。
2. 某参数改善精度但显著恶化 runtime。
3. 参数变化导致 missed-trigger 急剧上升。

---

## 5.6 推荐图表

### 图 C：阈值敏感性曲线

横轴：$\Delta Q_{thr}$

纵轴：

- cross-angle consistency
- false-trigger rate
- missed-trigger rate

建议拆成三张小图，避免信息挤压。

### 图 D：$w_F/w_V$ 扫描图

横轴：$w_F$

纵轴：主指标 mean ± std

预期：中间区域较稳定，极端偏向 $F$ 或 $V$ 时性能变差。

### 图 E：$\sigma$ 敏感性柱状图

横轴：$\sigma$

纵轴：

- 4H-SiC cross-angle consistency
- runtime

用途：说明 suppression 太窄或太宽都可能影响性能，但方法在一个合理范围内稳定。

### 表 C：参数敏感性汇总表

| Parameter | Setting | Cross-angle consistency (%) | FP (%) | FN (%) | Runtime (s) |
|---|---|---:|---:|---:|---:|
| $Q_{thr}$ shift | -0.10 | mean ± std | mean ± std | mean ± std | mean ± std |
|  | -0.05 |  |  |  |  |
|  | 0 |  |  |  |  |
|  | +0.05 |  |  |  |  |
|  | +0.10 |  |  |  |  |
| $w_F,w_V$ | (0.2,0.8) |  |  |  |  |
|  | (0.5,0.5) |  |  |  |  |
|  | (0.8,0.2) |  |  |  |  |
| $\sigma$ | 5 |  |  |  |  |
|  | 10 |  |  |  |  |
|  | 15 |  |  |  |  |
|  | 20 |  |  |  |  |

---

## 6. 新增实验三：补上 always multi-beam baseline

## 6.1 为什么必须有这一基线

论文方法的主要叙事是：

- fringe 质量高时，用 multi-beam 才值得
- fringe 质量低时，single-beam 更稳且更省算力
- routing 正是为了在两者之间做合理切换

那么必须回答：

> 与“所有样本都做 multi-beam 优化”相比，routing 到底带来了什么？

因此，新增基线定义如下。

## 6.2 三种正式对照方法

### Baseline 1：Always Single-beam

所有 benchmark spectrum 一律走 single-beam analytical solver。

### Baseline 2：Always Multi-beam

所有 benchmark spectrum 一律走 multi-beam optimization，不经过 routing。

### Method：Decision-layer Routing

先计算 $Q$，再决定走 single-beam 还是 multi-beam。

---

## 6.3 这个对照的关键逻辑

这三者恰好对应不同工程哲学：

- **Always Single-beam**：最快，物理建模最简
- **Always Multi-beam**：最充分，计算最贵
- **Routing**：有条件地把算力投入到值得优化的样本上

如果 routing 真有工程价值，理想结果应接近以下格局：

1. 精度方面：
   
   $$
   \text{Routing} \approx \text{Always Multi-beam} \;\text{或优于它}
   $$

2. 速度方面：
   
   $$
   \text{Routing} \ll \text{Always Multi-beam}
   $$

3. 综合成本方面：
   routing 达到较优的 accuracy-runtime tradeoff。

---

## 6.4 必须报告的指标

### 精度相关

- 4H-SiC cross-angle consistency
- Si cross-angle consistency
- inter-method deviation
- boundary-case error

### 路由相关

- routed-to-multi-beam fraction
- false-trigger rate
- missed-trigger rate

### 工程相关

- average runtime per spectrum
- total runtime on benchmark set
- speedup vs always multi-beam
- 若可能，CPU/GPU utilization 或 optimization iteration count

---

## 6.5 推荐结果表

### 表 D：Routing vs Always Multi-beam 主表

| Method | 4H-SiC consistency (%) | Si consistency (%) | Runtime / spectrum (s) | Total runtime (s) | Speedup vs always multi-beam |
|---|---:|---:|---:|---:|---:|
| Always Single-beam | mean ± std | mean ± std | mean ± std | mean ± std | >1 |
| Always Multi-beam | mean ± std | mean ± std | mean ± std | mean ± std | 1.0 |
| Routing | mean ± std | mean ± std | mean ± std | mean ± std | mean ± std |

### 表 E：Routing 细节分解表

| Metric | Routing |
|---|---:|
| Routed to multi-beam (%) | mean ± std |
| Routed to single-beam (%) | mean ± std |
| False-trigger rate (%) | mean ± std |
| Missed-trigger rate (%) | mean ± std |
| Runtime saved vs always multi-beam (%) | mean ± std |

---

## 6.6 推荐图片

### 图 F：Accuracy-Runtime tradeoff 散点图

横轴：runtime per spectrum

纵轴：cross-angle consistency error

三组点：

- always single-beam
- always multi-beam
- routing

如果 routing 具有工程优势，它应位于 Pareto 更优的位置或更接近 Pareto front。

### 图 G：总耗时对比柱状图

横轴：方法

- always single-beam
- always multi-beam
- routing

纵轴：benchmark set 总耗时

### 图 H：精度与时间双轴图

左轴：cross-angle consistency

右轴：runtime

横轴：方法

用途：给审稿人一个一眼能看懂的工程结论。

---

## 7. 修订后的实验章节结构建议

建议把原实验章节修订为下面结构：

## 7.1 Forward Model Validation

内容保持简洁，仅作为物理 sanity check。

## 7.2 Stepwise Ablation Study

保留四个 progressive configuration：

1. constant-index FFT
2. LD-corrected FFT
3. dispersion + suppression
4. full routing framework

## 7.3 Reproducibility Across Random Conditions

新增本节，展示：

- 多随机噪声
- 多 synthetic split
- 多 normalization
- mean ± std

这是本次修订中最应该补到主文的部分之一。

## 7.4 Sensitivity Analysis of Routing Parameters

新增本节，展示：

- $Q_{thr}$ shift
- $w_F/w_V$
- $\sigma$
- 必要时加 cost ratio

## 7.5 Routing Boundary and Failure Modes

保留原本的 Q-vs-error 分析，但建议把图与统计写得更明确：

- boundary cases
- false-trigger / missed-trigger
- graceful degradation

## 7.6 Routing vs Always Multi-beam: Accuracy-Runtime Tradeoff

新增本节，是工程优势最关键的证据。

## 7.7 Final Benchmark Summary

最终表格统一报告 **mean ± std**，不要只报单一数字。

---

## 8. 修订后必须补画的图片清单

## 主文推荐至少新增 4 张图

### 新图 1：重复实验箱线图

内容：多次重复实验下三种方法的 cross-angle consistency 分布。

### 新图 2：阈值稳定性图

内容：不同 normalization 下 $Q_{thr}$ 的分布。

### 新图 3：参数敏感性图

内容：$Q_{thr}$ shift、$w_F/w_V$、$\sigma$ 对主指标的影响。

### 新图 4：accuracy-runtime tradeoff 图

内容：always single-beam、always multi-beam、routing 三者对比。

---

## 9. 修订后必须补的表格清单

### 主文至少新增 3 张表

#### 表 1：重复实验总体统计表
报告 mean ± std。

#### 表 2：参数敏感性汇总表
报告多个关键参数设置下的主指标。

#### 表 3：routing vs always multi-beam 主对照表
报告精度与 runtime。

---

## 10. 实施顺序建议

为了减少工作量，建议按下面顺序推进：

### 第一步
先补 **always multi-beam baseline**。

因为这一步最直接提升论文工程说服力，而且对现有代码改动最小，只需要把 routing 绕过即可。

### 第二步
补 **重复实验框架**。

优先固定三组 normalization，五个随机种子，三到五个 synthetic split。

### 第三步
补 **参数敏感性分析**。

建议优先分析：

- $Q_{thr}$ shift
- $w_F/w_V$
- $\sigma$

### 第四步
最后统一整理所有结果为 **mean ± std**，同步修改主文表格、图注、结果文字。

---

## 11. 结果写作模板

下面给出可直接写进论文的结果表述模板。

### 11.1 重复实验结果模板

> To verify that the observed gains are not attributable to a fortunate synthetic split or a particular noise realization, we repeated the full calibration-evaluation pipeline across multiple random noise seeds, synthetic splits, and percentile normalization schemes. The routing framework consistently improved cross-angle consistency on 4H-SiC benchmark spectra, with results reported as mean ± standard deviation over all repeated trials. The limited variance across repetitions indicates that the routing boundary is not an artifact of a single calibration instance, but a stable property of the proposed decision layer.

### 11.2 参数敏感性结果模板

> We further evaluated the sensitivity of the routing framework to key hyperparameters, including the decision threshold $Q_{thr}$, the weighting coefficients $(w_F, w_V)$ in the composite quality score, and the suppression-mask bandwidth $\sigma$. Across a broad range of practically reasonable settings, the framework preserved its main performance trend, indicating that the proposed routing strategy does not rely on fragile parameter tuning.

### 11.3 always multi-beam 对照模板

> To clarify the engineering value of the decision layer, we compared the proposed routing strategy against two fixed-path baselines: always single-beam and always multi-beam inference. While always multi-beam provides a physically richer solver, it incurs substantially higher computational cost. The proposed routing framework achieved comparable consistency to always multi-beam while reducing the average per-spectrum runtime by a substantial margin, demonstrating a superior accuracy-efficiency tradeoff.

---

## 12. 审稿人视角下的风险与应对

## 风险 1：重复次数不够

如果只做 3 次重复，reviewer 可能仍觉得偏少。

### 建议
主文先给 5 次种子 × 5 次 split × 3 次 normalization。
附录中说明若计算预算允许，可进一步扩展。

## 风险 2：参数扫描太窄

如果只扫描非常小范围，reviewer 会认为你刻意避开不利区间。

### 建议
保证每个参数至少覆盖一个“偏小”、一个“默认”、一个“偏大”设置。

## 风险 3：always multi-beam 精度优于 routing

这种情况不是灾难，但你必须诚实解释。

### 可接受表述
若 always multi-beam 略优于 routing，但 runtime 显著更高，你仍然可以把文章定位成：

- **工程上更可部署的近似最优策略**
- **accuracy-efficiency tradeoff 更优**

## 风险 4：routing 优势只在某些 normalization 下成立

这会削弱方法普适性。

### 建议
在文中明确：

- 主结论是否对 normalization 选择稳健
- 若某些极端 normalization 会破坏边界稳定性，要在讨论中说明原因

---

## 13. 最终建议

如果你现在只能优先补三项内容，我建议顺序如下：

1. **routing vs always multi-beam 主对照**
2. **多随机条件下的重复实验 mean ± std**
3. **$Q_{thr}$、$w_F/w_V$、$\sigma$ 的敏感性分析**

这是最符合审稿逻辑的补强顺序。

从审稿人视角看，这三项补完之后，论文会从“结构完整但实验略像单次演示”提升到“有重复性、有稳定性、有工程对照”的水平。

