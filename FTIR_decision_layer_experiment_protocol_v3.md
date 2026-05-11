# 决策层 FTIR 反演框架完整实验流程文档 v3（整合增强版）

## 1. 先给结论

这篇论文的实验体系，核心不是证明“绝对厚度已经达到工业计量级”，而是严格证明以下四类结论：

1. **物理一致性**  
   Lorentz–Drude 色散建模、Reststrahlen 抑制、k-space 重采样与 FFT 特征提取构成了合理的物理与信号处理基础。

2. **方法有效性**  
   决策层 routing 相比固定流程，能够降低 4H-SiC 在 10°/15° 双角条件下的 thickness inconsistency，并减少不必要的 multi-beam 求解。

3. **边界行为可解释**  
   routing threshold 附近的 false-trigger 与 missed-trigger 可以被显式量化，失效集中出现在边界附近，并呈现 **graceful degradation**。

4. **工程收益可量化**  
   与 **always multi-beam** 相比，decision-layer routing 应在接近甚至达到相当精度的同时显著减少 runtime，形成更优的 accuracy-efficiency tradeoff。

这意味着后续所有实验、表格、图片、结果文字，都应围绕以下四个目标组织：

- cross-angle consistency
- routing reliability
- boundary stability under perturbation
- computational efficiency

---

## 2. 本版文档相对前两版新增和整合了什么

这份 v3 文档把前两版内容全部并入，并进一步补强 reviewer 最容易质疑的两点：

### 2.1 重复次数进一步提升
上一版建议的主实验为：

$$
N_{total} = 5 \times 5 \times 3 = 75
$$

其中分别对应：

- 随机噪声种子数 $N_{noise}=5$
- synthetic split 重复数 $N_{split}=5$
- percentile normalization 方案数 $N_{norm}=3$

这已经比单次 calibration 强很多，但 reviewer 仍可能希望看到更多重复。因此本版建议：

- **主文默认主实验**：$5 \times 5 \times 3 = 75$
- **更强主文或附录扩展版**：$7 \times 5 \times 4 = 140$
- **高算力附录版**：$10 \times 5 \times 4 = 200$

建议在附录明确说明：

> 若计算预算允许，可将 repeated calibration-evaluation pipeline 扩展到更多随机噪声种子与更多 normalization 组合；本文主文给出的是一个在计算成本与统计稳定性之间折中的默认协议。

### 2.2 参数扫描加入默认范围外极端情况
上一版已经覆盖关键参数，但 reviewer 还可能追问：

- 是否只在“作者事先知道有利”的参数邻域成立
- 极端或不常见设置下是否会直接崩溃
- graceful degradation 是否只是一句口头声明

因此本版要求敏感性分析分成两层：

1. **主文常规范围**  
   展示方法在合理工程区间内稳定。

2. **附录极端范围**  
   故意把参数推到默认范围之外，展示：
   - 性能可能下降
   - 边界可能变差
   - 但系统不会无解释地完全失控
   - degradation 呈现可解释趋势

这类结果对 reviewer 很关键，因为它证明方法不是 fragile tuning trick。

---

## 3. 论文当前能支撑什么，不能支撑什么

## 3.1 当前能严格支撑的结论

1. 决策层 routing 能改善 **cross-angle consistency**
2. false-trigger / missed-trigger 可以被显式量化
3. 边界在噪声、漂移、条纹缺失条件下具有一定稳定性
4. 条件触发 multi-beam 能减少不必要计算

## 3.2 当前不能直接声称的结论

1. 已达到工业计量级绝对精度
2. 对所有材料、所有仪器、所有厚度范围天然适用
3. 在所有条件下都优于 all-in multi-beam
4. 对超薄层或极端异常谱线始终可靠

## 3.3 结果和讨论里必须保留的边界说明

建议全文持续维持以下限制性表述逻辑：

> 本文属于 benchmark-validated inverse analysis。由于缺少独立 ground truth，结论应限于 cross-angle consistency、routing reliability、boundary behavior 与 runtime efficiency。若要建立绝对计量准确性，需要额外引入截面显微测量、椭偏、profilometer 或其他参考测量。

---

## 4. 论文实验目标的精确定义

## 4.1 主问题
给定 2025 数学建模竞赛提供的 FTIR reflectance benchmark，在 4H-SiC 强色散与 multi-beam Fabry–Pérot 干涉同时存在的条件下，显式 decision-layer 能否把样本稳定路由到更合适的 inversion path，并减少跨角不一致性。

## 4.2 子问题

### Q1. 物理基础是否可信
Lorentz–Drude 模型能否复现 4H-SiC 在 Reststrahlen band 附近的折射率与反射行为。

### Q2. 每个模块是否必要
从 constant-index FFT 到 LD-corrected FFT，再到 suppression，再到 full routing，误差是否逐步下降。

### Q3. 阈值是否稳定
基于 $F$ 和 $V$ 构成的质量分数 $Q$，在 synthetic split 上校准后冻结，是否还能在 benchmark 上保持低 FP / FN。

### Q4. 边界失效是否可解释
当 $Q \approx Q_{thr}$ 时，路由翻转是否集中在边界附近，且误差表现为 graceful degradation。

### Q5. 工程代价是否合理
与一律使用 full multi-beam 求解相比，routing 是否能显著省时，同时保持接近的精度。

### Q6. 结果是否偶然
在多随机噪声、多 synthetic split、多 normalization 条件下，结论是否依旧稳定。

### Q7. 方法是否脆弱
在阈值、权重、suppression bandwidth、normalization 甚至更极端设置下，方法是否仍保持可解释的性能退化。

---

## 5. 总体实验流程

## 5.1 主流程图

```text
真实 benchmark 数据
    ↓
预处理
    ↓
Lorentz–Drude 色散校正
    ↓
重采样到均匀 k-space
    ↓
FFT 提取候选厚度 + 特征 F, V
    ↓
percentile normalization
    ↓
Q = w_F * F~ + w_V * V~
    ↓
与冻结的 Q_thr 比较
  ↙             ↘
single-beam     multi-beam
  ↓               ↓
厚度估计        非线性优化厚度
  ↘             ↙
  跨角一致性 / 路由指标 / runtime 汇总
```

## 5.2 正确的执行顺序

### 阶段 A：整理真实 benchmark 数据  
### 阶段 B：生成 synthetic calibration 数据  
### 阶段 C：验证 forward model  
### 阶段 D：构建四个消融配置  
### 阶段 E：仅在 synthetic split 上校准阈值  
### 阶段 F：冻结阈值后在 benchmark 上评估  
### 阶段 G：分析边界行为与失效模式  
### 阶段 H：做 repeated experiments、sensitivity、always multi-beam 对照  
### 阶段 I：整理 mean ± std、图表与附录扩展

必须强调两条纪律：

1. **阈值只能在 synthetic calibration split 上确定**
2. **不能看完 benchmark 再回头改阈值**

---

## 6. 所需实验数据清单

## 6.1 必需数据

### 数据 1：真实 benchmark FTIR 光谱
- 来源：2025 National College Students Mathematical Modeling Competition FTIR reflectance dataset
- 材料：
  - 4H-SiC wafers
  - Si reference samples
- 入射角：
  - 10°
  - 15°
- 波数范围：
  - 400–4000 cm$^{-1}$

### 数据 2：synthetic calibration 数据
用于 threshold calibration，不得与 benchmark 混用。

建议 synthetic 数据覆盖：
- 厚度范围：5–50 $\mu$m
- 不同 noise levels
- 不同 baseline drift
- 不同 fringe visibility
- 不同 reflectivity contrast
- 不同 interference strengths

### 数据 3：literature optical reference
用于 sanity check：
- 4H-SiC optical constants / dielectric reference
- TO / LO phonon 附近的 literature behavior
- 可对比的 ellipsometry 或 optical constant reference

## 6.2 建议补充数据
若要把论文推向更强的实验说服力，可补：
- 独立 thickness reference
- 同一样品重复测量数据
- 不同厚度区间分层样本

---

## 7. 数据组织、复现与日志记录

## 7.1 推荐目录结构

```text
project/
├─ data/
│  ├─ benchmark/
│  │  ├─ sic_10deg/
│  │  ├─ sic_15deg/
│  │  ├─ si_10deg/
│  │  └─ si_15deg/
│  ├─ synthetic/
│  │  ├─ calibration_train/
│  │  ├─ calibration_val/
│  │  └─ stress_test/
│  └─ reference/
├─ outputs/
│  ├─ figs/
│  ├─ tables/
│  ├─ logs/
│  ├─ seedwise_csv/
│  └─ checkpoints/
├─ src/
│  ├─ forward_model.py
│  ├─ preprocess.py
│  ├─ fft_features.py
│  ├─ router.py
│  ├─ solvers.py
│  ├─ eval_metrics.py
│  ├─ repeated_runs.py
│  └─ run_all.py
└─ configs/
   ├─ benchmark.yaml
   ├─ synthetic.yaml
   ├─ ablation.yaml
   ├─ sensitivity.yaml
   └─ stress.yaml
```

## 7.2 建议固定的默认参数
第一版主实验建议固定：

- Reststrahlen 中心：$\nu_{RS} \approx 797$ cm$^{-1}$
- suppression bandwidth：$\sigma = 10$ cm$^{-1}$
- $w_F = w_V = 0.5$
- normalization：$(P_5, P_{95})$
- optimizer：L-BFGS-B
- multi-beam 初值：$d_0 = d_{single}$

## 7.3 每次实验必须记录的元信息
每条 run 至少保存：

- run_id
- noise_seed
- split_seed
- normalization scheme
- $w_F, w_V$
- $\sigma$
- calibrated $Q_{thr}$
- optimizer settings
- benchmark metrics
- runtime metrics
- routed-to-multi fraction

---

## 8. 核心公式与指标定义

## 8.1 质量分数

$$
Q = w_F \tilde{F} + w_V \tilde{V}, \qquad w_F + w_V = 1
$$

其中：

$$
\tilde{F} = \mathrm{clip}\left(\frac{F - P_a(F)}{P_b(F)-P_a(F)}, 0, 1\right), \qquad
\tilde{V} = \mathrm{clip}\left(\frac{V - P_a(V)}{P_b(V)-P_a(V)}, 0, 1\right)
$$

默认可取 $(a,b)=(5,95)$。

## 8.2 routing 决策规则

$$
\mathrm{route}(Q)=
\begin{cases}
\text{single-beam}, & Q < Q_{thr} \\
\text{multi-beam}, & Q \ge Q_{thr}
\end{cases}
$$

## 8.3 代价敏感阈值选择

$$
C(Q_{thr}) = \lambda_{FP} P_{FP}(Q_{thr}) + \lambda_{FN} P_{FN}(Q_{thr})
$$

$$
Q_{thr}^{*} = \arg\min_t C(t)
$$

## 8.4 cross-angle consistency

$$
E_{angle} =
\frac{|d_{10^\circ}-d_{15^\circ}|}{(d_{10^\circ}+d_{15^\circ})/2} \times 100\%
$$

## 8.5 方法间偏差

$$
\Delta_{method} =
\frac{|d_{single}-d_{multi}|}{(d_{single}+d_{multi})/2} \times 100\%
$$

## 8.6 重复实验总次数

$$
N_{total} = N_{noise} \times N_{split} \times N_{norm}
$$

默认主实验：

$$
N_{total} = 5 \times 5 \times 3 = 75
$$

扩展附录版：

$$
N_{total} = 7 \times 5 \times 4 = 140
\quad \text{或} \quad
10 \times 5 \times 4 = 200
$$

---

## 9. 阶段 A：真实 benchmark 数据整理

## 9.1 每条真实光谱至少保存
- sample_id
- material_type
- incident_angle
- wavenumber array
- reflectance array

## 9.2 配对规则
跨角一致性实验必须按样品配对：
- 同一样品必须具有 10° 与 15° 两条谱
- 配对失败的样本单独记录，不进入主一致性统计

## 9.3 数据质量初筛
需检查：
- 波数轴是否一致
- reflectance 是否存在异常断点 / NaN
- 是否有明显饱和区或无效区
- 是否需要统一插值到公共波数网格

---

## 10. 阶段 B：synthetic calibration 数据生成

## 10.1 生成目标
synthetic 数据的作用不是“伪造 benchmark 成绩”，而是：
- 形成可控 fringe quality 分布
- 校准 $Q_{thr}$
- 观察边界行为
- 构造 stress test

## 10.2 每个 synthetic 样本的生成步骤
1. 采样厚度 $d \sim U(5, 50)\ \mu m$
2. 用 Lorentz–Drude 计算复介电函数与折射率
3. 用 Airy / Fabry–Pérot forward model 生成无噪声 reflectance
4. 施加 instrument line shape convolution
5. 叠加 baseline drift
6. 叠加 mixed Poisson-Gaussian noise
7. 可选：条纹缺失、局部模糊、contrast attenuation

## 10.3 synthetic split 建议
建议拆分为：
- calibration-train
- calibration-val
- stress-test

阈值只允许在 calibration split 上确定，stress-test 只能用于鲁棒性分析。

---

## 11. 阶段 C：forward-model sanity check

## 11.1 目的
证明 supporting physical model 至少是自洽的，而不是完全脱离 4H-SiC 物理行为。

## 11.2 建议输出
- literature refractive index vs model refractive index 曲线
- Reststrahlen band 附近 reflectance 形状对比
- TO / LO 附近的 characteristic features 对照

## 11.3 结果表述边界
这一节只应写成：
- literature consistency
- baseline physical plausibility

不应写成：
- 已经完成 metrology-grade absolute validation

---

## 12. 阶段 D：四组消融实验

## 12.1 四个 progressive configurations

1. **Constant-index FFT**
2. **LD-corrected FFT**
3. **Dispersion + suppression**
4. **Full routing framework**

## 12.2 每组都要输出的指标
- 4H-SiC cross-angle consistency
- Si reference cross-angle consistency
- 若可行：方法间偏差
- per-spectrum runtime

## 12.3 你真正要证明的逻辑
这组实验只回答一个问题：

> 每一个新增组件是否都带来可量化收益。

不要在这一节塞入过多 boundary 讨论，把角色保持单纯。

---

## 13. 阶段 E：阈值冻结后的 benchmark 正式评估

## 13.1 正式协议
每次 run 的 protocol 应严格为：

1. 生成 synthetic calibration data
2. 划分 calibration split
3. 计算 $F, V$
4. 归一化得到 $\tilde F, \tilde V$
5. 计算 $Q$
6. 通过 cost-sensitive 准则确定 $Q_{thr}$
7. 冻结阈值
8. 在 benchmark 上执行 routing
9. 记录所有指标

## 13.2 不允许的做法
- 看 benchmark 结果后回改 threshold
- 看 benchmark 结果后切换 normalization 方案
- 用 benchmark 标签信息倒逼 cost ratio

---

## 14. 阶段 F：路由边界与失效模式分析

## 14.1 目标
解释 routing 什么时候有效，什么时候失效，失效为何集中在边界附近。

## 14.2 必做分析

### 高 Q vs 低 Q
对比：
- 高 Q 光谱
- 低 Q 光谱
- 被路由到 multi-beam 与 single-beam 的代表样本

### false-trigger
本不该走 multi-beam 却被触发，表现为：
- 无明显精度收益
- 可能增大计算代价
- 在噪声区甚至可能过拟合

### missed-trigger
本应走 multi-beam 却被判为 single-beam，表现为：
- systematic deviation 增大
- 边界附近最常见

### boundary cases
分析满足：

$$
|Q - Q_{thr}| < \epsilon
$$

的样本分布与误差，建议取 $\epsilon = 0.05$ 或按分位数定义。

## 14.3 必画图
**Q-vs-error 双面板图**
- 左图：$Q$ vs error scatter
- 右图：FP/FN error distribution histogram

---

## 15. 阶段 G：极端鲁棒性压力测试

## 15.1 常规压力测试
至少覆盖：
- 低 SNR
- baseline drift
- fringe loss
- contrast attenuation

## 15.2 极端压力测试
为了回应 reviewer 对“范围是否太保守”的质疑，建议额外加入默认范围外条件：

### 极端噪声
- SNR 从 30 dB 降到 10 dB，再到 5 dB
- 观察 routing boundary 如何变化

### 极端 baseline distortion
- baseline 振幅上升到正常实验的 2–3 倍

### 极端 fringe loss
- 人工移除 30%、50%、70% 条纹信息

### 极端 suppression bandwidth
- $\sigma$ 小到 2 cm$^{-1}$
- $\sigma$ 大到 30 或 40 cm$^{-1}$

### 极端 normalization
- $(P_1, P_{99})$
- $(P_{25}, P_{75})$

### 极端权重
- $(w_F, w_V) = (0.95, 0.05)$
- $(w_F, w_V) = (0.05, 0.95)$

### 极端阈值偏移
- $Q_{thr}^{*} \pm 0.20$

## 15.3 这一节要证明什么
你不需要证明极端设置下性能仍然最优。你真正要证明的是：

1. 性能下降有规律
2. degradation 与参数或信号恶化方向一致
3. 边界恶化是可解释的
4. 不会出现无迹象的灾难性失控

这就是 reviewer 想看到的 **graceful degradation**。

---

## 16. 新增实验一：重复实验与 mean ± std 统计

## 16.1 目标
防止 reviewer 认为结果来自：
- 幸运 synthetic split
- 幸运 noise realization
- 幸运 normalization 选择

## 16.2 三类随机源

### 随机源 A：noise realization
每次重新采样：
- Poisson noise
- Gaussian noise
- baseline drift
- fringe degradation pattern

### 随机源 B：synthetic calibration split
每次重新划分：
- calibration-train
- calibration-val
- stress split

### 随机源 C：normalization choice
至少使用：
- $(P_1, P_{99})$
- $(P_5, P_{95})$
- $(P_{10}, P_{90})$

建议扩展附录时再加：
- $(P_{20}, P_{80})$

## 16.3 推荐重复协议

### 主文默认
$$
N_{noise}=5,\quad N_{split}=5,\quad N_{norm}=3
$$

$$
N_{total}=75
$$

### 附录增强版
$$
N_{noise}=7,\quad N_{split}=5,\quad N_{norm}=4
$$

$$
N_{total}=140
$$

### 高预算附录版
$$
N_{noise}=10,\quad N_{split}=5,\quad N_{norm}=4
$$

$$
N_{total}=200
$$

## 16.4 每次 run 必须记录的指标

### calibration 阶段
- 最优阈值 $Q_{thr}$
- $P_{FP}$
- $P_{FN}$
- cost value
- routed-to-multi fraction

### benchmark 阶段
- 4H-SiC consistency
- Si consistency
- inter-method deviation
- FP rate
- FN rate
- single / multi / routing runtime
- speedup vs always multi-beam

## 16.5 统计方式
主文至少报告：
- mean ± std

附录建议补：
- median
- IQR
- min / max
- seed-wise full table
- boxplot / violin plot

---

## 17. 新增实验二：关键参数敏感性分析

## 17.1 目标
证明方法不依赖单一“刚好有效”的手工参数。

## 17.2 主文常规范围

### 参数 1：阈值偏移
$$
Q_{thr}^{*} + \Delta,\quad \Delta \in \{-0.10,-0.05,0,+0.05,+0.10\}
$$

### 参数 2：权重 $w_F,w_V$
- $(0.2,0.8)$
- $(0.4,0.6)$
- $(0.5,0.5)$
- $(0.6,0.4)$
- $(0.8,0.2)$

### 参数 3：suppression bandwidth $\sigma$
$$
\sigma \in \{5,10,15,20\}\ \text{cm}^{-1}
$$

### 参数 4：normalization
- $(P_1,P_{99})$
- $(P_5,P_{95})$
- $(P_{10},P_{90})$
- $(P_{20},P_{80})$

### 参数 5：代价权重比
- $1:1$
- $2:1$
- $3:1$
- data-driven ratio

## 17.3 附录极端范围
用于证明 graceful degradation：

### 极端阈值
$$
\Delta \in \{-0.20,-0.15,+0.15,+0.20\}
$$

### 极端权重
- $(0.95,0.05)$
- $(0.90,0.10)$
- $(0.10,0.90)$
- $(0.05,0.95)$

### 极端 $\sigma$
$$
\sigma \in \{2,30,40\}\ \text{cm}^{-1}
$$

### 极端 normalization
- $(P_{25},P_{75})$
- $(P_{0.5},P_{99.5})$（若样本量允许）

## 17.4 每组参数都要看的指标
- 4H-SiC consistency
- Si consistency
- FP
- FN
- routed-to-multi fraction
- runtime per spectrum

## 17.5 这一节的正确解读方式
如果极端参数让结果变差，这并不构成失败。正确的讨论应是：

- 哪些参数偏离会优先推高 FP
- 哪些偏离会优先推高 FN
- 哪些偏离主要影响 runtime
- 是否存在稳定 plateau
- 极端偏移时是否仍表现为可解释的 graceful degradation

---

## 18. 新增实验三：always multi-beam baseline

## 18.1 为什么必须有
如果文章要强调 decision-layer 的工程价值，就必须回答：

> 为什么不直接对所有样本都做 full multi-beam？

因此必须加入：

1. **Always Single-beam**
2. **Always Multi-beam**
3. **Decision-layer Routing**

## 18.2 三种方法的工程哲学
- Always Single-beam：最快，建模最简
- Always Multi-beam：物理更充分，最慢
- Routing：按样本质量有条件投入算力

## 18.3 理想结果格局
精度上：
$$
\text{Routing} \approx \text{Always Multi-beam}
\quad \text{或在部分噪声条件下优于它}
$$

效率上：
$$
\text{Routing} \ll \text{Always Multi-beam}
$$

## 18.4 必须报告的指标
- 4H-SiC consistency
- Si consistency
- inter-method deviation
- routed-to-multi fraction
- FP / FN
- runtime / spectrum
- benchmark total runtime
- speedup vs always multi-beam
- 可选：optimization iteration count

---

## 19. 全部正式实验清单

## 19.1 Exp-1：Forward-model sanity check
目的：验证 literature consistency。

## 19.2 Exp-2：Stepwise ablation
目的：验证模块必要性。

## 19.3 Exp-3：Routing boundary and failure modes
目的：解释路由边界、FP/FN 与 graceful degradation。

## 19.4 Exp-4：Reproducibility under repeated random conditions
目的：排除偶然性，报告 mean ± std。

## 19.5 Exp-5：Sensitivity analysis
目的：验证参数稳健性，补极端设置附录。

## 19.6 Exp-6：Routing vs always multi-beam
目的：展示 accuracy-runtime tradeoff。

## 19.7 Exp-7：Stress-test under extreme perturbations
目的：证明边界稳定性与可解释退化。

---

## 20. 必须产出的表格清单

## 表 1：Ablation 主表
| Configuration | 4H-SiC consistency (%) | Si consistency (%) | Runtime / spectrum (s) |
|---|---:|---:|---:|
| Constant-index FFT |  |  |  |
| LD-corrected FFT |  |  |  |
| Dispersion + suppression |  |  |  |
| Full routing |  |  |  |

## 表 2：重复实验总体统计表
| Metric | Routing | Always Multi-beam | Always Single-beam |
|---|---:|---:|---:|
| 4H-SiC consistency (%) | mean ± std | mean ± std | mean ± std |
| Si consistency (%) | mean ± std | mean ± std | mean ± std |
| Runtime / spectrum (s) | mean ± std | mean ± std | mean ± std |
| Total runtime (s) | mean ± std | mean ± std | mean ± std |
| Speedup vs always multi-beam | mean ± std | 1.0 | >1 |
| Routed-to-multi (%) | mean ± std | 100 | 0 |

## 表 3：阈值稳定性统计表
| Normalization | $Q_{thr}$ mean ± std | $P_{FP}$ mean ± std | $P_{FN}$ mean ± std |
|---|---:|---:|---:|
| $(P_1,P_{99})$ |  |  |  |
| $(P_5,P_{95})$ |  |  |  |
| $(P_{10},P_{90})$ |  |  |  |
| $(P_{20},P_{80})$ |  |  |  |

## 表 4：参数敏感性主表
| Parameter | Setting | 4H-SiC consistency (%) | FP (%) | FN (%) | Runtime (s) |
|---|---|---:|---:|---:|---:|
| $Q_{thr}$ shift | -0.10 |  |  |  |  |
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

## 表 5：附录极端参数表
| Parameter | Extreme setting | 4H-SiC consistency (%) | FP (%) | FN (%) | Runtime (s) | Interpretation |
|---|---|---:|---:|---:|---:|---|
| $Q_{thr}$ shift | -0.20 |  |  |  |  |  |
| $Q_{thr}$ shift | +0.20 |  |  |  |  |  |
| $w_F,w_V$ | (0.95,0.05) |  |  |  |  |  |
| $w_F,w_V$ | (0.05,0.95) |  |  |  |  |  |
| $\sigma$ | 2 |  |  |  |  |  |
| $\sigma$ | 40 |  |  |  |  |  |
| normalization | $(P_{25},P_{75})$ |  |  |  |  |  |

## 表 6：Routing vs Always Multi-beam 主对照表
| Method | 4H-SiC consistency (%) | Si consistency (%) | Runtime / spectrum (s) | Total runtime (s) | Speedup |
|---|---:|---:|---:|---:|---:|
| Always Single-beam | mean ± std | mean ± std | mean ± std | mean ± std | >1 |
| Always Multi-beam | mean ± std | mean ± std | mean ± std | mean ± std | 1.0 |
| Routing | mean ± std | mean ± std | mean ± std | mean ± std | mean ± std |

---

## 21. 必须产出的图片清单

## 图 1：Forward-model sanity check
- literature vs model optical constants / reflectance trend

## 图 2：Ablation bar chart
- 四个配置的 consistency 与 runtime 对比

## 图 3：Q-vs-error 双面板图
- 左：$Q$ vs error scatter
- 右：FP/FN error histogram

## 图 4：重复实验箱线图
- 三种方法在多次重复下的 4H-SiC consistency 分布

## 图 5：阈值分布图
- 不同 normalization 下 $Q_{thr}$ 的分布

## 图 6：阈值敏感性曲线
- $\Delta Q_{thr}$ 对 consistency / FP / FN 的影响

## 图 7：权重敏感性图
- $w_F$ 扫描下的主指标变化

## 图 8：$\sigma$ 敏感性图
- suppression bandwidth 对 consistency 与 runtime 的影响

## 图 9：Accuracy-Runtime tradeoff
- Always Single-beam / Always Multi-beam / Routing

## 图 10：极端设置 graceful degradation 图
- 将常规参数与极端参数下的 consistency、FP、FN 放在同一图中，展示退化趋势而非单点失败

---

## 22. 结果写作模板

## 22.1 重复实验模板
> To verify that the reported gains are not attributable to a fortunate synthetic split or a particular noise realization, we repeated the full calibration-evaluation pipeline across multiple random seeds, synthetic splits, and percentile-normalization schemes. The proposed routing framework consistently improved cross-angle consistency on the 4H-SiC benchmark, with all statistics reported as mean ± standard deviation over repeated trials. The limited variance across repetitions suggests that the observed boundary behavior is a stable property of the decision layer rather than an artifact of a single calibration instance.

## 22.2 参数敏感性模板
> We evaluated the sensitivity of the routing framework to key hyperparameters, including the threshold shift around the calibrated decision boundary, the weighting coefficients in the composite quality score, and the suppression-mask bandwidth. Across a broad range of practically reasonable settings, the framework preserved its main performance trend. Under deliberately extreme settings, performance degraded in a gradual and interpretable manner, providing evidence of graceful degradation rather than abrupt instability.

## 22.3 always multi-beam 模板
> To clarify the engineering value of the decision layer, we compared the proposed routing strategy with two fixed-path baselines: always single-beam and always multi-beam inference. While always multi-beam offers a richer physical solver, it incurs substantially higher computational cost. The proposed routing framework retained comparable consistency while reducing average runtime by a substantial margin, demonstrating a more favorable accuracy-efficiency tradeoff.

---

## 23. 实施顺序建议

### 第一步：补 always multi-beam
这是工程论证最直接的一步，对代码改动最小。

### 第二步：补 repeated experiments
优先做：
- 5 个 noise seeds
- 5 个 split seeds
- 3 组 normalization

### 第三步：补常规范围 sensitivity
优先：
- $Q_{thr}$ shift
- $w_F/w_V$
- $\sigma$

### 第四步：补附录极端范围
加入：
- 极端阈值
- 极端权重
- 极端 $\sigma$
- 极端 normalization

### 第五步：统一输出 mean ± std 与附录 seed-wise 表
这样主文与附录逻辑完整。

---

## 24. 审稿人视角下的主要风险与应对

## 风险 1：重复次数仍不够
### 应对
主文给 $5 \times 5 \times 3$，附录明确说明可扩展到 140 或 200 次。

## 风险 2：参数扫描太窄
### 应对
主文展示常规范围，附录展示默认范围外极端设置。

## 风险 3：always multi-beam 精度略高
### 应对
诚实表述为更优的 accuracy-efficiency tradeoff，而不是绝对精度第一。

## 风险 4：某些 normalization 下优势减弱
### 应对
明确讨论主结论在哪些 normalization 下稳健，哪些属于极端设定。

## 风险 5：极端设置下性能下降
### 应对
把重点放在 **graceful degradation** 与可解释性，而不是要求在极端条件下保持最优。

---

## 25. 附录建议

附录建议至少加入以下四部分：

1. **Expanded repeated runs**  
   140 次或 200 次重复实验结果与完整 seed-wise CSV。

2. **Extreme-parameter appendix**  
   默认范围外阈值、权重、$\sigma$、normalization 的完整表格与图。

3. **Representative failure cases**  
   FP / FN 边界附近样本的具体光谱图、$Q$ 值、路径选择、误差变化。

4. **Compute-budget note**  
   说明为何主文选择 75 次重复作为默认协议，并给出更高预算下可扩展的配置。

---

## 26. 一个最小可执行的自动化实验伪代码

```python
for noise_seed in noise_seed_list:
    synthetic_data = generate_synthetic_data(noise_seed=noise_seed)

    for split_seed in split_seed_list:
        calib_train, calib_val, stress = split_synthetic_data(
            synthetic_data, split_seed=split_seed
        )

        for norm_scheme in normalization_list:
            F_train, V_train = extract_features(calib_train)
            Q_train = normalize_and_score(F_train, V_train, norm_scheme, wF, wV)
            Q_thr = calibrate_threshold(Q_train, calib_train.labels, lambda_fp, lambda_fn)

            # threshold frozen after calibration
            benchmark_result = run_benchmark(
                benchmark_data=benchmark_data,
                Q_thr=Q_thr,
                norm_scheme=norm_scheme,
                wF=wF,
                wV=wV,
                sigma=sigma,
                solver_mode="routing"
            )

            single_result = run_benchmark(..., solver_mode="always_single")
            multi_result  = run_benchmark(..., solver_mode="always_multi")

            save_run_metrics(
                noise_seed=noise_seed,
                split_seed=split_seed,
                norm_scheme=norm_scheme,
                Q_thr=Q_thr,
                routing_metrics=benchmark_result,
                single_metrics=single_result,
                multi_metrics=multi_result
            )
```

---

## 27. 最后给你的执行建议

如果你现在要把论文实验部分迅速提升一个层级，优先顺序应是：

1. **先补 routing vs always multi-beam**
2. **再补 repeated experiments mean ± std**
3. **再补参数敏感性**
4. **最后补附录极端参数与 graceful degradation**

按这个顺序推进，收益最大，也最符合 reviewer 的阅读路径。
