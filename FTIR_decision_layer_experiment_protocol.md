# 决策层 FTIR 反演框架完整实验流程文档

## 1. 先给结论

这篇论文的实验体系，本质上分成四条主线：

1. **物理一致性主线**：验证 Lorentz–Drude 色散模型与 4H-SiC 的已知光学行为一致。
2. **方法有效性主线**：证明“决策层路由”相对固定模型流程，能降低跨角度不一致性并提升稳定性。
3. **边界行为主线**：解释路由阈值在什么条件下工作良好，什么条件下会出现 false-trigger 和 missed-trigger。
4. **工程可用性主线**：证明该框架在计算开销上可接受，并且只在需要时才调用 multi-beam 求解器。

按论文当前写法，**最核心的实验结论并不是“绝对厚度精度”**，因为作者明确说明目前没有独立 ground truth，实验能严格支撑的是：

- cross-angle consistency
- routing reliability
- boundary stability under perturbation
- computational efficiency

因此，你后续所有实验设计、表格、图片、结果文字，都要围绕这四个目标展开，避免写出论文当前证据无法支撑的绝对精度结论。

---

## 2. 论文实验目标的精确定义

根据论文原稿与补充说明，实验需要回答以下问题：

### 2.1 主问题
给定 2025 年数学建模竞赛提供的 FTIR 反射光谱数据，在 4H-SiC 强色散和多光束干涉同时存在的条件下，显式决策层是否能够把样本稳定地路由到更合适的求解路径，并降低跨角厚度估计不一致性。

### 2.2 子问题

#### Q1. 物理模型是否可信
Lorentz–Drude 模型能否复现 4H-SiC 在 Reststrahlen band 附近的折射率变化和反射特征。

#### Q2. 每个模块是否必要
从 constant-index FFT 到 LD-corrected FFT，再到 suppression，再到 full routing，误差是否逐步下降。

#### Q3. 路由阈值是否稳定
基于 $F$ 和 $V$ 形成的质量分数 $Q$，能否在冻结阈值后仍保持低 false-trigger 和 low missed-trigger。

#### Q4. 失效模式是否可解释
当 $Q \approx Q_{thr}$ 时，路由翻转是否集中发生在边界附近，错误是否表现为 graceful degradation。

#### Q5. 工程代价是否合理
与一律使用 multi-beam 方法相比，选择性求解能否实现可量化的 speedup。

---

## 3. 论文当前能支撑什么，不能支撑什么

### 3.1 当前能支撑的结论

1. **跨角一致性 improved**
2. **路由误触发与漏触发可被量化**
3. **决策边界在噪声、漂移、条纹缺失下仍有稳定性**
4. **条件触发 multi-beam 可以减少计算量**

### 3.2 当前不能直接支撑的结论

1. 绝对厚度误差已经达到工业计量级别
2. 所有材料和所有厚度范围都适用
3. 相比所有现有方法都更精确
4. 对超薄层绝对可靠

### 3.3 你在写结果时必须加的边界说明

建议在结果和讨论里一直保留这句话的思想：

> 本文属于 benchmark-validated inverse analysis。由于缺少独立 ground truth，结论限于 cross-angle consistency、routing reliability 与 boundary behavior；若要建立绝对计量结论，需要额外引入显微截面、椭偏或其他参考测量。

---

## 4. 完整实验总流程

## 4.1 总体流程图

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
计算 Q = w_F * F~ + w_V * V~
    ↓
与 Q_thr 比较
  ↙             ↘
single-beam     multi-beam
  ↓               ↓
厚度估计        优化求解厚度
  ↘             ↙
    结果汇总与评估
```

## 4.2 实验执行顺序

### 阶段 A：准备真实 benchmark 数据
### 阶段 B：构建 synthetic calibration 数据
### 阶段 C：验证 forward model
### 阶段 D：实现四个配置的消融流程
### 阶段 E：冻结阈值并在 benchmark 上测试
### 阶段 F：分析路由边界与失效模式
### 阶段 G：进行极端鲁棒性压力测试
### 阶段 H：统计运行时间并整理表图

这个顺序不能打乱。尤其要注意：

- **阈值只能在 synthetic calibration split 上确定**
- **真实 benchmark 只允许做冻结后评估**
- **不能看完 benchmark 结果后回头改阈值**

否则论文“frozen thresholds”这条主张会被破坏。

---

## 5. 所需实验数据清单

## 5.1 必需数据

### 数据 1：真实 benchmark FTIR 光谱
论文明确依赖以下真实数据：

- 来源：2025 National College Students Mathematical Modeling Competition FTIR reflectance dataset
- 材料类型：
  - 4H-SiC wafers
  - Si reference samples
- 入射角：
  - 10°
  - 15°
- 波数范围：
  - 400–4000 cm$^{-1}$

### 数据 2：synthetic calibration 数据
用于校准阈值 $Q_{thr}$，不能和 benchmark 混用。需要自己生成。

推荐 synthetic 数据至少覆盖：

- 厚度范围：5–50 $\mu$m
- 不同噪声水平
- 不同 baseline drift
- 不同 fringe quality
- 不同 reflectivity contrast
- 不同干涉强度

### 数据 3：literature optical reference
用于 forward model sanity check。

需要的不是一整套实验数据集，关键是：

- 4H-SiC 的折射率/介电函数参考曲线
- TO / LO phonon 附近的 literature optical behavior
- 可用于对比的 ellipsometry or optical constants reference

## 5.2 建议补充数据

如果你希望把论文从“内部一致性验证”往“更强实验说服力”推进，建议额外准备：

### 补充数据 A：独立 thickness reference
例如：

- cross-sectional microscopy
- ellipsometry thickness
- profilometer thickness

### 补充数据 B：重复测量数据
同一样品多次采集 FTIR，统计 repeatability。

### 补充数据 C：不同厚度段分层数据
建议按以下区间分组：

- thin: < 5 $\mu$m
- medium: 5–20 $\mu$m
- thick: > 20 $\mu$m

原因是 fringe density、multi-beam strength 和边界行为可能随厚度段变化。

---

## 6. 环境与复现实验设置

## 6.1 软件环境
建议固定如下工具链：

- Python 3.10 或 3.11
- NumPy
- SciPy
- pandas
- matplotlib
- scikit-learn
- statsmodels 或 scipy.signal

## 6.2 目录结构建议

```text
project/
├─ data/
│  ├─ benchmark/
│  │  ├─ sic_10deg/
│  │  ├─ sic_15deg/
│  │  ├─ si_10deg/
│  │  └─ si_15deg/
│  ├─ synthetic/
│  │  ├─ train_calibration/
│  │  ├─ val_calibration/
│  │  └─ stress_test/
│  └─ reference/
│     └─ literature_optical_constants/
├─ outputs/
│  ├─ fig/
│  ├─ table/
│  ├─ logs/
│  └─ cache/
├─ src/
│  ├─ forward_model.py
│  ├─ preprocess.py
│  ├─ fft_features.py
│  ├─ router.py
│  ├─ solvers.py
│  ├─ eval_metrics.py
│  └─ run_all.py
└─ configs/
   ├─ benchmark.yaml
   ├─ synthetic.yaml
   └─ ablation.yaml
```

## 6.3 复现实验必须固定的超参数

建议第一版就固定：

- $\nu_{RS} \approx 797$ cm$^{-1}$
- suppression mask $\sigma \approx 10$ cm$^{-1}$
- $w_F = w_V = 0.5$
- percentile normalization: $P_5, P_{95}$
- optimizer: L-BFGS-B
- multi-beam 初值：$d_0 = d_{single}$

这些设定与原稿和补充文档一致，先保持最保守版本，后续再做 sensitivity 分析。

---

## 7. 阶段 A：真实 benchmark 数据整理

## 7.1 数据读取
对每条真实光谱至少保存：

- sample_id
- material_type
- incident_angle
- wavenumber array
- reflectance array

## 7.2 配对规则
跨角一致性实验的核心是同一样品在 10° 和 15° 的成对比较，因此必须保证：

- 每个 4H-SiC 样品都存在 10°/15° 两条谱
- 每个 Si reference 样品都存在 10°/15° 两条谱
- sample_id 一一对应

## 7.3 数据质检
需要先做以下检查：

1. 波数轴是否单调一致
2. 采样步长是否一致
3. 是否存在缺失段
4. 是否存在异常尖峰或饱和段
5. 10° 与 15° 数据长度是否可对齐

输出一张数据质检表：

| sample_id | material | angle_pair_complete | missing_ratio | abnormal_peak_flag |
|---|---:|---:|---:|---:|

---

## 8. 阶段 B：synthetic calibration 数据生成

## 8.1 目的
真实 benchmark 没有 independent ground truth，因此阈值校准不能靠真实数据。synthetic 数据负责提供：

- 已知厚度
- 可控 fringe quality
- 可控 noise / drift / interference strength
- 可控“应走 single 还是应走 multi”的标签依据

## 8.2 正向模型
使用：

### 介电函数
$$
\epsilon(\omega) = \epsilon_\infty + \sum_j \frac{S_j \omega_{TO,j}^2}{\omega_{TO,j}^2 - \omega^2 - i\gamma_j \omega} - \frac{\omega_p^2}{\omega^2 + i\gamma_p \omega}
$$

### 复折射率
$$
\tilde n(\omega) = n(\omega) + i k(\omega) = \sqrt{\epsilon(\omega)}
$$

### Airy 反射率
$$
R(\nu; d) = \frac{(\sqrt{R_1}-\sqrt{R_2})^2 + 4\sqrt{R_1R_2}\sin^2\phi}{(1-\sqrt{R_1R_2})^2 + 4\sqrt{R_1R_2}\sin^2\phi}
$$

### 相位
$$
\phi(\nu) = \frac{4\pi n(\nu)d\cos\theta}{c}\nu
$$

## 8.3 噪声与退化建模
每条 synthetic 光谱建议叠加：

1. **ILS convolution**
2. **baseline drift**
3. **Poisson noise**
4. **Gaussian noise**
5. **fringe weakening**

## 8.4 synthetic 采样策略
建议生成不少于 5000 条 synthetic spectra，用于阈值稳定估计。

推荐参数范围：

| 参数 | 建议范围 |
|---|---|
| thickness $d$ | 5–50 $\mu$m |
| SNR | 10–40 dB |
| baseline drift amplitude | 0–20% signal range |
| fringe removal ratio | 0–30% |
| reflectivity contrast | low / medium / high |
| incident angle | 10°, 15° |

## 8.5 synthetic 数据划分

- calibration-train: 70%
- calibration-val: 15%
- stress-test-only: 15%

注意：

- calibration-val 用于选阈值
- stress-test-only 不参与阈值选择
- benchmark 数据完全独立

---

## 9. 阶段 C：forward model sanity check

## 9.1 目的
这一步不是论文主菜，作用是证明你的 supporting physics 没有明显错误。

## 9.2 具体做法

1. 计算 literature parameter 下的 $n(\nu)$ 或 $\epsilon(\nu)$
2. 与参考文献或参考曲线比对
3. 检查是否能复现：
   - TO/LO 附近急剧色散
   - Reststrahlen band 反射特征
   - 400–4000 cm$^{-1}$ 范围内的总体趋势

## 9.3 输出指标

- RMSE of refractive index curve
- 关键峰位偏差
- 可视化曲线叠图

## 9.4 对应图片

### 图 A1：Forward model sanity check
内容：

- 横轴：wavenumber
- 纵轴：refractive index 或 reflectance
- 两条曲线：literature / model

### 图 A2：Reststrahlen band 局部放大图
内容：

- 聚焦 797–972 cm$^{-1}$
- 展示强色散区域拟合趋势

---

## 10. 阶段 D：预处理与特征提取

## 10.1 baseline correction
用低阶多项式拟合并去掉慢变背景。

## 10.2 smoothing
采用 Savitzky–Golay smoothing，目标是压制高频噪声并尽量保留 fringe。

## 10.3 Reststrahlen suppression mask
$$
w(\nu) = 1 - \exp\left(-\frac{(\nu - \nu_{RS})^2}{2\sigma^2}\right)
$$

## 10.4 dispersion-corrected FFT

1. 根据 Lorentz–Drude 模型得到 $n(\nu)$
2. 构造
$$
k(\nu) = \frac{2\pi n(\nu)\nu}{c}
$$
3. 将光谱重采样到均匀 $k$ 网格
4. 对重采样光谱做 FFT
5. 取得主峰位置作为 single-beam 厚度候选

## 10.5 提取路由特征

### Visibility
$$
V = \left\langle \frac{I_{\max} - I_{\min}}{I_{\max} + I_{\min}} \right\rangle
$$

### Finesse
$$
F = \frac{\Delta \nu_{FSR}}{\Delta \nu_{FWHM}}
$$

这一步输出：

- $d_{single}$
- $F$
- $V$
- FFT peak amplitude
- FFT peak width
- quality metadata

---

## 11. 阶段 E：决策层阈值校准

## 11.1 归一化

$$
\tilde F = \text{clip}\left(\frac{F-P_5(F)}{P_{95}(F)-P_5(F)}, 0, 1\right)
$$

$$
\tilde V = \text{clip}\left(\frac{V-P_5(V)}{P_{95}(V)-P_5(V)}, 0, 1\right)
$$

## 11.2 质量分数
$$
Q = w_F \tilde F + w_V \tilde V, \quad w_F + w_V = 1
$$

默认：

- $w_F = 0.5$
- $w_V = 0.5$

## 11.3 路由规则
$$
\text{route}(Q)=
\begin{cases}
\text{single}, & Q < Q_{thr} \\
\text{multi}, & Q \ge Q_{thr}
\end{cases}
$$

## 11.4 误差类型定义

### False-trigger
应走 single，结果被路由到 multi。

后果：

- 计算开销增加
- 噪声放大风险增加

### Missed-trigger
应走 multi，结果被路由到 single。

后果：

- systematic thickness deviation
- 关键精度提升机会丢失

## 11.5 代价函数
$$
C(Q_{thr}) = \lambda_{FP} P_{FP} + \lambda_{FN} P_{FN}
$$

其中：
$$
P_{FP} = P(\hat y = 1 \mid y = 0), \quad P_{FN} = P(\hat y = 0 \mid y = 1)
$$

误差驱动权重定义：
$$
\lambda_{FP} = E_{FP}, \quad \lambda_{FN} = E_{FN}
$$

## 11.6 阈值搜索
在 calibration-train / calibration-val 上遍历多个阈值，输出：

- ROC curve
- cost-threshold curve
- selected $Q_{thr}$
- selected operating point

## 11.7 必须冻结
阈值一旦确定，之后所有 benchmark 结果都必须使用同一个 $Q_{thr}$。

---

## 12. 阶段 F：single-beam 与 multi-beam 求解

## 12.1 single-beam solver
近似形式：
$$
R(k) \approx A + B\cos(2dk)
$$

由 FFT 主峰得到：
$$
d_{single} = \frac{f_{peak}}{2}
$$

优点：

- 快
- 稳
- 对弱条纹更鲁棒

缺点：

- 对强多光束干涉不够精细

## 12.2 multi-beam solver
采用加权最小二乘：
$$
\min_d J(d) = \sum_\nu w(\nu) [R_{meas}(\nu) - R_{model}(\nu; d)]^2
$$

其中权重仍采用 Reststrahlen suppression。

优化设置建议：

- initial value: $d_0 = d_{single}$
- optimizer: L-BFGS-B
- thickness bounds: 物理可行区间内设置上下界
- convergence tolerance: 固定写入 config

## 12.3 benchmark 执行逻辑
对每条光谱：

1. 预处理
2. 提取 $F, V, d_{single}$
3. 计算 $Q$
4. 路由
5. 输出最终厚度
6. 记录 route label、solver time、feature values

---

## 13. 阶段 G：四组消融实验

## 13.1 配置定义

### Config 1：Constant-index FFT
- 无色散校正
- 无 suppression
- 无 routing
- 直接 FFT

### Config 2：LD-corrected FFT
- 加入 Lorentz–Drude 色散校正
- 无 suppression
- 无 routing

### Config 3：Dispersion + suppression
- 加入色散校正
- 加入 Reststrahlen suppression
- 输出仍为 single-beam

### Config 4：Full routing framework
- 色散校正
- suppression
- $F, V, Q$
- frozen threshold routing
- single / multi adaptive solving

## 13.2 评价指标

### 跨角一致性
$$
E_{angle} = \frac{|d_{10^\circ} - d_{15^\circ}|}{(d_{10^\circ}+d_{15^\circ})/2} \times 100\%
$$

### 方法间偏差
$$
\Delta_{method} = \frac{|d_{single}-d_{multi}|}{(d_{single}+d_{multi})/2} \times 100\%
$$

## 13.3 统计方式
分别对 4H-SiC 和 Si reference 统计：

- mean
- std
- median
- IQR

## 13.4 对应图片

### 图 1：整体框架图
必须展示：

- preprocessing
- FFT features
- routing layer
- single-beam solver
- multi-beam solver
- $Q$ 与 $Q_{thr}$

### 图 2：消融柱状图
内容：

- 横轴：4 个 config
- 纵轴：error (%)
- 两组柱子：
  - cross-angle consistency
  - inter-method deviation

### 表 1：消融结果表
建议列：

| Config | Dispersion | Suppression | Routing | Cross-angle error | Marginal gain |
|---|---:|---:|---:|---:|---:|

---

## 14. 阶段 H：路由边界与失效模式分析

## 14.1 目的
这是论文最能体现“decision-layer”贡献的部分，不能只给平均数，必须解释边界如何工作。

## 14.2 高 Q 与低 Q 样本分组

### 高 Q 样本
特征：

- visibility 高
- finesse 高
- coherent interference 强
- multi-beam 更可能带来收益

### 低 Q 样本
特征：

- fringe 弱
- noise 高
- surface roughness 或 contrast 弱
- multi-beam 可能会 overfit noise

## 14.3 边界附近分析
设
$$
|Q-Q_{thr}| < \epsilon
$$
的样本为 boundary cases。

建议取多个 $\epsilon$：

- 0.01
- 0.03
- 0.05

统计：

- boundary case 占比
- boundary case 的平均误差
- boundary case 的 route flip sensitivity

## 14.4 灵敏度分析
$$
\delta Q \approx \frac{\partial Q}{\partial F}\delta F + \frac{\partial Q}{\partial V}\delta V
$$

可以用来解释：

- 为什么某些样本只因为很小噪声就翻转路由
- 为什么 FN 会比 FP 更值得关注

## 14.5 对应图片

### 图 3：Q–error 双面板图
左图：

- 横轴：$Q$
- 纵轴：thickness error 或 cross-angle error
- 点颜色：single / multi
- 画出阈值线 $Q_{thr}$

右图：

- FP 误差直方图
- FN 误差直方图

### 图 4：Boundary band 放大图
内容：

- 只显示 $Q_{thr}$ 邻域样本
- 标注典型 FP / FN case

---

## 15. 阶段 I：极端鲁棒性压力测试

## 15.1 测试维度

### 压力测试 1：低 SNR
建议 SNR 梯度：

- 40 dB
- 30 dB
- 20 dB
- 15 dB
- 10 dB

### 压力测试 2：baseline drift
建议 drift amplitude 梯度：

- 0%
- 5%
- 10%
- 15%
- 20%

### 压力测试 3：fringe loss
建议去除比例：

- 0%
- 10%
- 20%
- 30%

### 压力测试 4：强干涉 / 弱干涉切换
通过反射率对比度参数模拟。

## 15.2 记录内容
每个压力条件都要记录：

- baseline FFT 是否崩溃
- routing framework 是否崩溃
- route distribution
- FP / FN rate
- error mean / std

## 15.3 关键观察点

1. $Q$ 是否随干扰强度单调下降
2. 路由是否越来越偏向 single-beam
3. multi-beam 是否在低质量条件下被有效抑制
4. 整体是否表现为 gradual degradation

## 15.4 对应图片

### 图 5：鲁棒性折线图
多条曲线：

- baseline FFT
- full routing

横轴可以分别是：

- SNR
- drift amplitude
- fringe loss ratio

纵轴：

- cross-angle error
- FP / FN rate

### 图 6：stress-test 下的 route distribution
堆叠柱状图展示在不同压力等级下，single / multi 比例如何变化。

---

## 16. 阶段 J：benchmark 最终汇总

## 16.1 必报指标

### 对 4H-SiC wafers
- cross-angle consistency mean ± std
- inter-method deviation mean ± std
- false-trigger rate
- missed-trigger rate
- runtime

### 对 Si reference
- cross-angle consistency mean ± std
- inter-method deviation mean ± std

## 16.2 建议额外报告指标

- median
- p90 error
- worst-case error
- route proportion
- multi-beam usage ratio

## 16.3 最终总表
建议使用如下结构：

| Metric | 4H-SiC | Si reference | Unit |
|---|---:|---:|---:|
| Cross-angle consistency (mean ± std) |  |  | % |
| Inter-method deviation (mean ± std) |  |  | % |
| False-trigger rate |  |  | % |
| Missed-trigger rate |  |  | % |
| Single-beam time |  |  | s |
| Multi-beam time |  |  | s |
| Average speedup |  |  | × |

---

## 17. 所需实验图片总清单

下面是这篇论文最需要的图片，按优先级排序。

## 17.1 必需图片

### Figure 1. Decision-layer framework schematic
作用：说明方法结构。

### Figure 2. Ablation bar chart
作用：证明各模块必要。

### Figure 3. Q-vs-error dual panel
作用：说明边界与失效模式。

### Figure 4. Forward model sanity plot
作用：证明 supporting physics 自洽。

### Figure 5. Stress-test robustness curves
作用：证明极端条件下的稳定性。

## 17.2 强烈建议补充的图片

### Figure 6. Example spectra before/after preprocessing
展示：

- raw spectrum
- baseline-corrected spectrum
- suppression-applied spectrum
- k-space resampled spectrum

### Figure 7. FFT peak comparison examples
展示：

- weak fringe case
- strong fringe case
- single-beam vs multi-beam beneficial case

### Figure 8. Runtime breakdown chart
展示：

- preprocessing time
- FFT time
- routing time
- multi-beam optimization time

---

## 18. 所需实验表格总清单

### Table A. Dataset summary
- number of samples by material and angle
- paired sample count

### Table B. Synthetic calibration parameter ranges
- thickness, noise, drift, fringe loss, reflectivity contrast

### Table C. Ablation study
- four configs and gains

### Table D. Routing reliability summary
- FP, FN, boundary-case proportion

### Table E. Final benchmark summary
- 4H-SiC / Si / runtime / speedup

### Table F. Stress-test summary
- condition severity vs error / FP / FN

---

## 19. 每一步应该产出的中间文件

## 19.1 数据阶段

- `benchmark_manifest.csv`
- `pair_index.csv`
- `qc_report.csv`

## 19.2 synthetic 阶段

- `synthetic_train.csv`
- `synthetic_val.csv`
- `synthetic_stress.csv`

## 19.3 特征阶段

- `features_benchmark.csv`
- `features_synthetic.csv`

字段建议包含：

- sample_id
- material
- angle
- d_single
- F
- V
- Q
- route
- runtime

## 19.4 结果阶段

- `ablation_results.csv`
- `routing_boundary_results.csv`
- `stress_test_results.csv`
- `benchmark_summary.csv`

---

## 20. 推荐的结果写作模板

## 20.1 消融结果写法

可直接照着写：

> 与 constant-index FFT 相比，LD-corrected FFT 明显降低了跨角不一致性，说明强色散校正对 4H-SiC 是必要环节。进一步引入 Reststrahlen suppression 后，误差继续下降，表明共振带抑制对稳定提取干涉结构具有实际价值。完整 routing framework 获得最低 cross-angle consistency error，说明显式决策层在样本级路径选择上提供了额外收益。

## 20.2 边界行为写法

> 当 $Q$ 远高于阈值时，样本通常具有更高的 fringe visibility 与 finesse，multi-beam 求解更可能改善结果；当 $Q$ 远低于阈值时，single-beam 路径更稳定。误差主要集中在阈值邻域，说明 failure 主要由 boundary ambiguity 驱动，而非整体路由机制失效。

## 20.3 限制写法

> 需要强调的是，本文 benchmark 不提供独立厚度真值，因此实验结论主要体现为内部一致性和路由可靠性，而非绝对计量精度。

---

## 21. 像审稿人一样看，这套实验还缺什么

下面这些点，是论文当前最容易被审稿人追问的地方：

### 21.1 缺少独立 ground truth
这是最大短板。当前结果更像“物理一致性 + 稳定性验证”，距离 metrology paper 还有一步。

### 21.2 synthetic 标签定义必须严格
你必须说明：

- 什么叫“should go single”
- 什么叫“should go multi”
- 这个标签由什么 oracle 规则给出

否则 ROC 阈值校准会显得主观。

### 21.3 缺少重复实验统计
建议补充：

- 不同随机噪声种子
- 不同 synthetic split
- 不同 percentile normalization 设定

至少报告 mean ± std，避免结果像一次性 lucky run。

### 21.4 缺少参数敏感性分析
建议额外做：

- $\sigma$ of suppression mask
- $w_F, w_V$
- optimizer initialization sensitivity
- thickness bounds sensitivity

### 21.5 缺少与“always multi-beam”直接对比
如果你想突出 routing 的工程意义，必须给出：

- accuracy comparison
- runtime comparison
- speedup
- usage ratio

否则“条件路由”优势会不够尖锐。

---

## 22. 最终执行清单

你可以按下面顺序逐项完成：

### 第 1 步
整理 benchmark 原始光谱，建立 angle-paired 索引。

### 第 2 步
实现 Lorentz–Drude + Airy 正向模型，先画 sanity plot。

### 第 3 步
生成 synthetic calibration 数据，固定随机种子。

### 第 4 步
完成 preprocessing、k-space 重采样、FFT、$F/V$ 提取。

### 第 5 步
在 synthetic 上搜索并冻结 $Q_{thr}$。

### 第 6 步
实现 single-beam 与 multi-beam 两个 solver。

### 第 7 步
跑四组消融实验。

### 第 8 步
在 benchmark 上跑最终结果。

### 第 9 步
做 boundary analysis 与 stress test。

### 第 10 步
输出所有表格和图片，回填论文中的 XX 占位符。

---

## 23. 一句话总结

这篇论文的实验设计核心，不在于堆更多物理公式，而在于把“什么时候该用复杂模型”变成一个**可校准、可冻结、可分析边界行为的显式决策问题**。因此你所有实验材料都应服务于三件事：

1. 证明路由有用
2. 证明路由稳定
3. 证明路由代价可控

只要这三件事被图表和统计完整支撑，整篇论文的实验部分就会非常完整。

---

## 24. 本文档依据

本实验流程依据以下你上传的文件整理而成：

- `manuscript.pdf`
- `AOFinal.md`
- `实验设计.md`
- `数学原理分析.md`

其中核心依据包括：

- benchmark 数据设定：4H-SiC / Si reference，10°/15°，400–4000 cm$^{-1}$
- 方法模块：preprocessing → FFT features → routing → single/multi solver
- 冻结阈值的 calibration 协议
- 四组消融实验设计
- Q-score 边界行为与 FP/FN 分析
- benchmark summary 与 runtime 汇报要求

