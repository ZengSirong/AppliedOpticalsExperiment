# FTIR Decision-Layer Inversion Framework V3 Code Structure Blueprint

## 1. 结论与定位

这份文档给出一套**以 V3 实验协议为主线**的代码结构框架，目标是把你现有的实验文档落成一个可实现、可扩展、可复现实验的 Python 项目。

本框架的核心约束直接继承自 V3 协议：

1. 阈值 `Q_thr` 只能在 synthetic calibration split 上确定。
2. benchmark 评估阶段必须使用冻结阈值。
3. 主流程必须覆盖  
   `preprocess -> dispersion correction -> FFT features -> normalization -> routing -> single/multi solver -> metrics`
4. 工程上必须支持三类正式对照  
   `always single-beam`、`always multi-beam`、`decision-layer routing`
5. 统计上必须支持 repeated runs、sensitivity analysis、stress test、mean ± std 汇总。

因此，这份文档优先保证三件事：

- **主流程清楚**，每个模块都能映射到 V3 的实验阶段
- **接口清楚**，每个文件、类、函数都有明确输入、输出、职责
- **扩展点清楚**，后面补 baseline、附录实验、极端参数扫描时不用推翻主工程

---

## 2. 基于当前信息的最佳答案

在当前文档信息下，我建议你把项目实现成**“一层主干、两层扩展、统一配置驱动”**的结构。

### 2.1 一层主干
对应 V3 明确给出的 8 个核心文件：

- `forward_model.py`
- `preprocess.py`
- `fft_features.py`
- `router.py`
- `solvers.py`
- `eval_metrics.py`
- `repeated_runs.py`
- `run_all.py`

### 2.2 两层扩展
为了让代码真正可维护，还需要补两个工程层：

- **数据与配置层**  
  负责数据载入、配置解析、实验记录
- **分析与可视化层**  
  负责生成图表、表格、seed-wise CSV、汇总报告

### 2.3 统一配置驱动
尽量避免在函数里硬编码参数，统一从 `configs/*.yaml` 读取。  
这样做有三个直接收益：

1. repeated runs 更容易自动化
2. sensitivity 扫描更容易批量运行
3. reviewer 追问某个参数时，你可以直接给出配置文件

---

## 3. 先说一个审稿人视角下的重要提醒

如果你把代码只写成“能跑出一个结果的脚本集合”，后面会很麻烦。  
V3 的实验要求已经包含：

- repeated calibration-evaluation pipeline
- always multi-beam baseline
- threshold stability
- sensitivity scan
- extreme settings
- runtime logging

这说明代码需求已经从“单次实验脚本”进入“实验系统”阶段。  
所以项目结构必须从一开始就区分：

- **物理建模模块**
- **信号处理模块**
- **决策层模块**
- **求解器模块**
- **评估模块**
- **实验编排模块**

否则常见问题会很严重：

1. benchmark 和 synthetic 的逻辑混在一起
2. calibration 和 evaluation 共用脏状态
3. 单次运行和 repeated runs 复用困难
4. sensitivity 只能手工改代码
5. runtime、FP、FN、route ratio 这些关键指标无法系统记录

---

## 4. 推荐项目结构

```text
project/
├─ README.md
├─ requirements.txt
├─ configs/
│  ├─ benchmark.yaml
│  ├─ synthetic.yaml
│  ├─ ablation.yaml
│  ├─ sensitivity.yaml
│  ├─ stress.yaml
│  └─ logging.yaml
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
│     ├─ optical_constants/
│     └─ literature_curves/
├─ outputs/
│  ├─ figs/
│  ├─ tables/
│  ├─ logs/
│  ├─ seedwise_csv/
│  ├─ checkpoints/
│  └─ reports/
├─ src/
│  ├─ __init__.py
│  ├─ types.py
│  ├─ io_utils.py
│  ├─ config_schema.py
│  ├─ forward_model.py
│  ├─ preprocess.py
│  ├─ fft_features.py
│  ├─ router.py
│  ├─ solvers.py
│  ├─ eval_metrics.py
│  ├─ visualization.py
│  ├─ repeated_runs.py
│  ├─ ablation_runner.py
│  ├─ stress_runner.py
│  └─ run_all.py
└─ tests/
   ├─ test_forward_model.py
   ├─ test_preprocess.py
   ├─ test_fft_features.py
   ├─ test_router.py
   ├─ test_solvers.py
   └─ test_metrics.py
```

---

## 5. 模块分层图

```text
run_all.py
 ├─ io_utils.py
 ├─ config_schema.py
 ├─ repeated_runs.py
 ├─ ablation_runner.py
 ├─ stress_runner.py
 ├─ visualization.py
 └─ core pipeline
      ├─ preprocess.py
      ├─ forward_model.py
      ├─ fft_features.py
      ├─ router.py
      ├─ solvers.py
      └─ eval_metrics.py
```

---

## 6. 主执行链路

## 6.1 benchmark 正式评估链路

```text
load benchmark spectra
    -> quality check
    -> preprocess spectrum
    -> compute dispersion / k-grid
    -> extract FFT features
    -> compute normalized F, V
    -> compute Q
    -> route to single or multi
    -> estimate thickness
    -> log runtime and route
    -> pair 10°/15° results
    -> compute metrics
    -> save csv / figures / tables
```

## 6.2 synthetic calibration 链路

```text
generate synthetic spectra
    -> split into calibration_train / calibration_val / stress
    -> preprocess synthetic spectra
    -> extract F, V and single-beam candidate
    -> normalize features
    -> search threshold Q_thr
    -> freeze Q_thr
    -> evaluate on benchmark
```

## 6.3 repeated runs 链路

```text
for noise_seed in seeds:
    for split_seed in seeds:
        for normalization_scheme in schemes:
            run full calibration-evaluation pipeline
aggregate all runs
report mean ± std
```

---

## 7. 统一数据对象设计

这一部分非常重要。  
如果数据对象设计混乱，后面所有模块都会互相缠绕。

## 7.1 src/types.py

这个文件负责定义跨模块共享的数据结构。

### 建议引入的库
```python
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional, Tuple
import numpy as np
```

### 类 1：SpectrumRecord
```python
@dataclass
class SpectrumRecord:
    sample_id: str
    material_type: str
    incident_angle_deg: float
    wavenumber_cm1: np.ndarray
    reflectance: np.ndarray
    metadata: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
表示一条原始或预处理后的光谱记录。

#### 输入字段
- `sample_id`: 样本编号
- `material_type`: 材料类型，如 `sic`、`si`
- `incident_angle_deg`: 入射角
- `wavenumber_cm1`: 波数数组
- `reflectance`: 反射率数组
- `metadata`: 其他信息

#### 输出
实例对象本身

---

### 类 2：PreprocessResult
```python
@dataclass
class PreprocessResult:
    sample_id: str
    incident_angle_deg: float
    wavenumber_cm1: np.ndarray
    reflectance_raw: np.ndarray
    reflectance_detrended: np.ndarray
    reflectance_smoothed: np.ndarray
    suppression_mask: np.ndarray
    reflectance_masked: np.ndarray
    qc_flags: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
保存预处理全过程结果，便于复查和画图。

#### 输入
来自 `SpectrumRecord`

#### 输出
供 `fft_features.py`、`visualization.py` 使用

---

### 类 3：DispersionResult
```python
@dataclass
class DispersionResult:
    wavenumber_cm1: np.ndarray
    epsilon_complex: np.ndarray
    n_complex: np.ndarray
    n_real: np.ndarray
    k_imag: np.ndarray
    k_space: np.ndarray
    metadata: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
保存 Lorentz–Drude 色散模型的计算结果。

---

### 类 4：FFTFeatureResult
```python
@dataclass
class FFTFeatureResult:
    sample_id: str
    incident_angle_deg: float
    uniform_k_grid: np.ndarray
    resampled_signal: np.ndarray
    fft_freq: np.ndarray
    fft_amp: np.ndarray
    peak_index: int
    peak_freq: float
    peak_amp: float
    peak_width: float
    single_beam_thickness_um: float
    visibility: float
    finesse: float
    quality_metadata: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
保存 FFT 提取出的候选厚度和路由特征。

---

### 类 5：RoutingDecision
```python
@dataclass
class RoutingDecision:
    sample_id: str
    q_value: float
    f_norm: float
    v_norm: float
    route_label: Literal["single", "multi"]
    threshold: float
    reason: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
保存路由决策结果和解释信息。

---

### 类 6：SolverResult
```python
@dataclass
class SolverResult:
    sample_id: str
    solver_name: Literal["single", "multi"]
    estimated_thickness_um: float
    objective_value: Optional[float]
    iterations: Optional[int]
    converged: bool
    runtime_sec: float
    solver_metadata: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
保存 single-beam 或 multi-beam 求解输出。

---

### 类 7：PipelineResult
```python
@dataclass
class PipelineResult:
    sample_id: str
    material_type: str
    incident_angle_deg: float
    fft_features: FFTFeatureResult
    routing: RoutingDecision
    solver_result: SolverResult
```

#### 作用
表示单条样本完整流水线的最终结果。

---

### 类 8：PairedAngleResult
```python
@dataclass
class PairedAngleResult:
    sample_id: str
    material_type: str
    result_10deg: PipelineResult
    result_15deg: PipelineResult
    cross_angle_error_pct: float
```

#### 作用
把 10° 与 15° 结果配对，用于一致性评估。

---

### 类 9：CalibrationResult
```python
@dataclass
class CalibrationResult:
    threshold: float
    lambda_fp: float
    lambda_fn: float
    p_fp: float
    p_fn: float
    cost_value: float
    normalization_scheme: Tuple[float, float]
    routed_to_multi_ratio: float
    metadata: Dict[str, Any] = field(default_factory=dict)
```

#### 作用
保存一次 calibration 的阈值搜索结果。

---

### 类 10：ExperimentRunSummary
```python
@dataclass
class ExperimentRunSummary:
    run_id: str
    noise_seed: int
    split_seed: int
    normalization_scheme: Tuple[float, float]
    threshold: float
    metrics: Dict[str, float]
    runtime_metrics: Dict[str, float]
    route_stats: Dict[str, float]
```

#### 作用
保存一次完整 run 的汇总，用于 repeated runs 聚合。

---

## 8. 配置层设计

## 8.1 src/config_schema.py

这个文件负责把 YAML 配置解析成结构化对象。

### 建议引入的库
```python
from dataclasses import dataclass
from typing import List, Tuple, Optional
import yaml
```

### 类 1：PreprocessConfig
```python
@dataclass
class PreprocessConfig:
    poly_order: int
    sg_window_length: int
    sg_polyorder: int
    reststrahlen_center_cm1: float
    suppression_sigma_cm1: float
```

### 类 2：DispersionConfig
```python
@dataclass
class DispersionConfig:
    epsilon_inf: float
    phonon_params: list
    plasma_freq: float
    plasma_gamma: float
    incident_angle_deg: float
```

### 类 3：RouterConfig
```python
@dataclass
class RouterConfig:
    w_f: float
    w_v: float
    percentile_low: float
    percentile_high: float
    lambda_fp: float
    lambda_fn: float
    threshold_grid_size: int
```

### 类 4：SolverConfig
```python
@dataclass
class SolverConfig:
    optimizer_name: str
    thickness_min_um: float
    thickness_max_um: float
    max_iter: int
    tol: float
    init_from_single_beam: bool
```

### 类 5：RepeatConfig
```python
@dataclass
class RepeatConfig:
    noise_seeds: List[int]
    split_seeds: List[int]
    normalization_schemes: List[Tuple[float, float]]
```

### 类 6：ExperimentConfig
```python
@dataclass
class ExperimentConfig:
    preprocess: PreprocessConfig
    dispersion: DispersionConfig
    router: RouterConfig
    solver: SolverConfig
    repeat: RepeatConfig
    benchmark_data_dir: str
    synthetic_data_dir: str
    output_dir: str
```

### 函数 1：load_yaml_config
```python
def load_yaml_config(path: str) -> dict:
    ...
```

#### 输入
- `path`: YAML 路径

#### 输出
- Python 字典

#### 作用
基础配置读取函数。

---

### 函数 2：build_experiment_config
```python
def build_experiment_config(path: str) -> ExperimentConfig:
    ...
```

#### 输入
- `path`: YAML 文件路径

#### 输出
- `ExperimentConfig`

#### 作用
将 YAML 转成结构化配置对象。

---

## 9. 数据与 IO 层

## 9.1 src/io_utils.py

### 建议引入的库
```python
from pathlib import Path
from typing import Dict, List, Tuple
import json
import time
import numpy as np
import pandas as pd
from .types import SpectrumRecord, ExperimentRunSummary
```

### 类 1：BenchmarkDataLoader
```python
class BenchmarkDataLoader:
    def __init__(self, root_dir: str):
        ...
```

#### 作用
加载 benchmark 光谱数据。

#### 方法 1：load_all
```python
def load_all(self) -> List[SpectrumRecord]:
    ...
```

##### 输入
- 无

##### 输出
- `List[SpectrumRecord]`

##### 作用
读取 benchmark 目录中所有样本。

#### 方法 2：pair_by_sample_and_angle
```python
def pair_by_sample_and_angle(
    self,
    spectra: List[SpectrumRecord]
) -> Dict[str, Tuple[SpectrumRecord, SpectrumRecord]]:
    ...
```

##### 输入
- `spectra`: 光谱记录列表

##### 输出
- `sample_id -> (10deg_record, 15deg_record)`

##### 作用
按样品和角度配对。

#### 方法 3：run_qc
```python
def run_qc(self, spectra: List[SpectrumRecord]) -> pd.DataFrame:
    ...
```

##### 输入
- `spectra`: 光谱列表

##### 输出
- QC 结果表

##### 作用
输出缺失率、异常峰、配对完整性等。

---

### 类 2：SyntheticDataManager
```python
class SyntheticDataManager:
    def __init__(self, root_dir: str):
        ...
```

#### 作用
管理 synthetic 数据的保存、读取、拆分。

#### 方法 1：save_split
```python
def save_split(
    self,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    stress_df: pd.DataFrame,
    split_seed: int
) -> None:
    ...
```

#### 方法 2：load_split
```python
def load_split(self, split_seed: int) -> Dict[str, pd.DataFrame]:
    ...
```

---

### 函数 1：save_run_summary
```python
def save_run_summary(summary: ExperimentRunSummary, output_path: str) -> None:
    ...
```

#### 输入
- `summary`: 一次 run 的汇总对象
- `output_path`: JSON 路径

#### 输出
- 无

#### 作用
保存一次运行的元信息和指标。

---

### 函数 2：save_dataframe
```python
def save_dataframe(df: pd.DataFrame, path: str) -> None:
    ...
```

#### 作用
统一保存 CSV。

---

### 函数 3：make_output_dirs
```python
def make_output_dirs(root_dir: str) -> None:
    ...
```

#### 作用
创建 `figs/tables/logs/seedwise_csv/reports` 等目录。

---

## 10. 物理模型模块

## 10.1 src/forward_model.py

### 作用总述
负责：

- Lorentz–Drude 介电函数计算
- 折射率计算
- k-space 构造
- Airy / Fabry–Pérot forward simulation
- synthetic 光谱生成
- forward-model sanity check 支持

### 建议引入的库
```python
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np
from scipy.signal import fftconvolve
from .types import DispersionResult, SpectrumRecord
```

### 类 1：LorentzDrudeModel
```python
class LorentzDrudeModel:
    def __init__(
        self,
        epsilon_inf: float,
        phonon_params: List[dict],
        plasma_freq: float = 0.0,
        plasma_gamma: float = 0.0
    ):
        ...
```

#### 作用
实现复介电函数和复折射率计算。

#### 方法 1：compute_epsilon
```python
def compute_epsilon(self, wavenumber_cm1: np.ndarray) -> np.ndarray:
    ...
```

##### 输入
- `wavenumber_cm1`: 波数网格

##### 输出
- `epsilon_complex`

##### 作用
根据 Lorentz–Drude 参数计算复介电函数。

#### 方法 2：compute_refractive_index
```python
def compute_refractive_index(self, wavenumber_cm1: np.ndarray) -> DispersionResult:
    ...
```

##### 输入
- 波数数组

##### 输出
- `DispersionResult`

##### 作用
输出 `epsilon_complex`、`n_complex`、`n_real`、`k_imag`、`k_space`。

#### 方法 3：compute_k_space
```python
def compute_k_space(
    self,
    wavenumber_cm1: np.ndarray,
    n_real: np.ndarray
) -> np.ndarray:
    ...
```

##### 输入
- `wavenumber_cm1`
- `n_real`

##### 输出
- `k_space`

##### 作用
根据 V3 中的色散校正思路构造均匀化前的 k 变量。

---

### 类 2：AiryReflectanceModel
```python
class AiryReflectanceModel:
    def __init__(self, incident_angle_deg: float):
        ...
```

#### 作用
给出 single-layer 干涉下的 forward reflectance。

#### 方法 1：compute_phase
```python
def compute_phase(
    self,
    wavenumber_cm1: np.ndarray,
    n_real: np.ndarray,
    thickness_um: float
) -> np.ndarray:
    ...
```

##### 输入
- 波数
- 实折射率
- 厚度

##### 输出
- 相位数组

##### 作用
计算光学相位项。

#### 方法 2：compute_reflectance
```python
def compute_reflectance(
    self,
    wavenumber_cm1: np.ndarray,
    n_complex: np.ndarray,
    thickness_um: float
) -> np.ndarray:
    ...
```

##### 输入
- 波数
- 复折射率
- 厚度

##### 输出
- 反射率曲线

##### 作用
给出 forward model 曲线。

---

### 类 3：SyntheticSpectrumGenerator
```python
class SyntheticSpectrumGenerator:
    def __init__(
        self,
        ld_model: LorentzDrudeModel,
        airy_model: AiryReflectanceModel
    ):
        ...
```

#### 作用
生成 synthetic calibration / stress test 数据。

#### 方法 1：sample_thickness
```python
def sample_thickness(
    self,
    rng: np.random.Generator,
    low_um: float,
    high_um: float
) -> float:
    ...
```

#### 方法 2：add_instrument_line_shape
```python
def add_instrument_line_shape(
    self,
    signal: np.ndarray,
    kernel: np.ndarray
) -> np.ndarray:
    ...
```

#### 方法 3：add_baseline_drift
```python
def add_baseline_drift(
    self,
    signal: np.ndarray,
    drift_strength: float,
    rng: np.random.Generator
) -> np.ndarray:
    ...
```

#### 方法 4：add_mixed_noise
```python
def add_mixed_noise(
    self,
    signal: np.ndarray,
    poisson_scale: float,
    gaussian_std: float,
    rng: np.random.Generator
) -> np.ndarray:
    ...
```

#### 方法 5：apply_fringe_degradation
```python
def apply_fringe_degradation(
    self,
    signal: np.ndarray,
    removal_ratio: float,
    rng: np.random.Generator
) -> np.ndarray:
    ...
```

#### 方法 6：generate_one
```python
def generate_one(
    self,
    wavenumber_cm1: np.ndarray,
    thickness_um: float,
    rng: np.random.Generator,
    incident_angle_deg: float,
    noise_kwargs: Dict[str, float]
) -> SpectrumRecord:
    ...
```

##### 输入
- 波数网格
- 厚度
- 随机数生成器
- 入射角
- 噪声参数

##### 输出
- `SpectrumRecord`

##### 作用
生成单条 synthetic 光谱。

#### 方法 7：generate_dataset
```python
def generate_dataset(
    self,
    num_samples: int,
    wavenumber_cm1: np.ndarray,
    rng_seed: int,
    thickness_range_um: Tuple[float, float],
    incident_angles_deg: List[float]
) -> List[SpectrumRecord]:
    ...
```

##### 作用
批量生成 synthetic 数据。

---

### 函数 1：forward_model_sanity_check
```python
def forward_model_sanity_check(
    model: LorentzDrudeModel,
    reference_df,
    wavenumber_cm1: np.ndarray
) -> Dict[str, float]:
    ...
```

#### 输入
- `model`: Lorentz–Drude 模型
- `reference_df`: literature optical constants
- `wavenumber_cm1`: 波数网格

#### 输出
- `rmse_n`, `peak_shift`, `band_error` 等指标

#### 作用
支持 V3 的 forward-model validation。

---

## 11. 预处理模块

## 11.1 src/preprocess.py

### 作用总述
负责：

- 基础 QC
- baseline correction
- smoothing
- suppression mask 构造与施加
- 公共网格插值

### 建议引入的库
```python
from typing import Dict, Tuple
import numpy as np
from scipy.signal import savgol_filter
from .types import SpectrumRecord, PreprocessResult
```

### 类 1：SpectrumPreprocessor
```python
class SpectrumPreprocessor:
    def __init__(
        self,
        poly_order: int,
        sg_window_length: int,
        sg_polyorder: int,
        reststrahlen_center_cm1: float,
        suppression_sigma_cm1: float
    ):
        ...
```

#### 作用
封装单条光谱预处理。

#### 方法 1：check_monotonic_axis
```python
def check_monotonic_axis(self, wavenumber_cm1: np.ndarray) -> bool:
    ...
```

##### 作用
检查波数是否单调。

#### 方法 2：detect_invalid_points
```python
def detect_invalid_points(self, reflectance: np.ndarray) -> Dict[str, float]:
    ...
```

##### 作用
检测 NaN、异常值、饱和点等。

#### 方法 3：interpolate_to_common_grid
```python
def interpolate_to_common_grid(
    self,
    wavenumber_cm1: np.ndarray,
    reflectance: np.ndarray,
    target_grid_cm1: np.ndarray
) -> np.ndarray:
    ...
```

#### 方法 4：baseline_correction
```python
def baseline_correction(
    self,
    wavenumber_cm1: np.ndarray,
    reflectance: np.ndarray
) -> np.ndarray:
    ...
```

##### 输出
- 去背景后的反射率

##### 作用
低阶多项式拟合并去掉慢变背景。

#### 方法 5：smooth_signal
```python
def smooth_signal(self, signal: np.ndarray) -> np.ndarray:
    ...
```

##### 作用
Savitzky–Golay 平滑。

#### 方法 6：build_suppression_mask
```python
def build_suppression_mask(
    self,
    wavenumber_cm1: np.ndarray
) -> np.ndarray:
    ...
```

##### 输出
- mask 数组

##### 作用
实现文档中的 Reststrahlen 抑制权重。

#### 方法 7：apply_mask
```python
def apply_mask(self, signal: np.ndarray, mask: np.ndarray) -> np.ndarray:
    ...
```

#### 方法 8：process
```python
def process(
    self,
    record: SpectrumRecord,
    target_grid_cm1: np.ndarray | None = None
) -> PreprocessResult:
    ...
```

##### 输入
- 原始光谱记录
- 可选目标波数网格

##### 输出
- `PreprocessResult`

##### 作用
完成整条预处理链。

---

### 函数 1：batch_preprocess
```python
def batch_preprocess(
    records: list[SpectrumRecord],
    preprocessor: SpectrumPreprocessor,
    target_grid_cm1: np.ndarray | None = None
) -> list[PreprocessResult]:
    ...
```

#### 作用
批量预处理。

---

## 12. FFT 特征提取模块

## 12.1 src/fft_features.py

### 作用总述
负责：

- 将预处理信号映射到 k-space
- 插值到均匀 k 网格
- 执行 FFT
- 找主峰
- 估计 single-beam 厚度
- 提取路由特征 `F`、`V`

### 建议引入的库
```python
from typing import Dict, Tuple
import numpy as np
from scipy.interpolate import interp1d
from scipy.signal import find_peaks, peak_widths
from .types import PreprocessResult, DispersionResult, FFTFeatureResult
```

### 类 1：KSpaceResampler
```python
class KSpaceResampler:
    def __init__(self, num_points: int):
        ...
```

#### 方法 1：build_uniform_grid
```python
def build_uniform_grid(self, k_space: np.ndarray) -> np.ndarray:
    ...
```

#### 方法 2：resample
```python
def resample(
    self,
    k_space: np.ndarray,
    signal: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    ...
```

##### 输出
- 均匀 k 网格
- 重采样后的信号

---

### 类 2：FFTThicknessEstimator
```python
class FFTThicknessEstimator:
    def __init__(self):
        ...
```

#### 方法 1：compute_fft
```python
def compute_fft(
    self,
    uniform_k_grid: np.ndarray,
    signal: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    ...
```

#### 方法 2：find_primary_peak
```python
def find_primary_peak(
    self,
    fft_freq: np.ndarray,
    fft_amp: np.ndarray
) -> Tuple[int, float, float]:
    ...
```

##### 输出
- `peak_index`
- `peak_freq`
- `peak_amp`

#### 方法 3：estimate_peak_width
```python
def estimate_peak_width(
    self,
    fft_amp: np.ndarray,
    peak_index: int
) -> float:
    ...
```

#### 方法 4：estimate_single_beam_thickness
```python
def estimate_single_beam_thickness(self, peak_freq: float) -> float:
    ...
```

##### 输出
- 厚度候选值

##### 作用
给出 FFT 对应的 single-beam 厚度初值。

---

### 类 3：FeatureExtractor
```python
class FeatureExtractor:
    def __init__(self):
        ...
```

#### 方法 1：compute_visibility
```python
def compute_visibility(
    self,
    signal: np.ndarray,
    window_size: int = 21
) -> float:
    ...
```

##### 输出
- `V`

##### 作用
估计条纹可见度。

#### 方法 2：compute_finesse
```python
def compute_finesse(
    self,
    fft_freq: np.ndarray,
    fft_amp: np.ndarray,
    peak_index: int,
    peak_width: float
) -> float:
    ...
```

##### 输出
- `F`

##### 作用
估计频谱主峰精细度。

#### 方法 3：extract
```python
def extract(
    self,
    preprocess_result: PreprocessResult,
    dispersion_result: DispersionResult,
    resampler: KSpaceResampler,
    fft_estimator: FFTThicknessEstimator
) -> FFTFeatureResult:
    ...
```

##### 输入
- 预处理结果
- 色散结果
- k-space 重采样器
- FFT 估计器

##### 输出
- `FFTFeatureResult`

##### 作用
完成从信号到特征与单光束候选厚度的全过程。

---

## 13. 路由模块

## 13.1 src/router.py

### 作用总述
负责：

- percentile normalization
- 组合质量分数 `Q`
- cost-sensitive threshold search
- 冻结阈值决策
- always single / always multi / routing 三种模式统一封装

### 建议引入的库
```python
from typing import Dict, Iterable, List, Literal, Tuple
import numpy as np
from .types import FFTFeatureResult, RoutingDecision, CalibrationResult
```

### 类 1：FeatureNormalizer
```python
class FeatureNormalizer:
    def __init__(self, percentile_low: float, percentile_high: float):
        ...
```

#### 方法 1：fit
```python
def fit(self, f_values: np.ndarray, v_values: np.ndarray) -> None:
    ...
```

##### 作用
在 calibration 数据上拟合 `P_a` 和 `P_b`。

#### 方法 2：transform_f
```python
def transform_f(self, f_value: float) -> float:
    ...
```

#### 方法 3：transform_v
```python
def transform_v(self, v_value: float) -> float:
    ...
```

#### 方法 4：transform
```python
def transform(self, f_value: float, v_value: float) -> Tuple[float, float]:
    ...
```

##### 输出
- `(f_norm, v_norm)`

---

### 类 2：QualityScoreRouter
```python
class QualityScoreRouter:
    def __init__(
        self,
        w_f: float,
        w_v: float,
        lambda_fp: float,
        lambda_fn: float,
        mode: Literal["routing", "always_single", "always_multi"] = "routing"
    ):
        ...
```

#### 方法 1：compute_q
```python
def compute_q(self, f_norm: float, v_norm: float) -> float:
    ...
```

##### 输出
- `Q`

#### 方法 2：route
```python
def route(
    self,
    feature: FFTFeatureResult,
    normalizer: FeatureNormalizer,
    threshold: float
) -> RoutingDecision:
    ...
```

##### 输出
- `RoutingDecision`

##### 作用
在冻结阈值下给出路由结果。

#### 方法 3：route_batch
```python
def route_batch(
    self,
    features: List[FFTFeatureResult],
    normalizer: FeatureNormalizer,
    threshold: float
) -> List[RoutingDecision]:
    ...
```

---

### 类 3：ThresholdCalibrator
```python
class ThresholdCalibrator:
    def __init__(self, threshold_grid_size: int = 201):
        ...
```

#### 方法 1：compute_fp_fn
```python
def compute_fp_fn(
    self,
    q_values: np.ndarray,
    labels_should_use_multi: np.ndarray,
    threshold: float
) -> Tuple[float, float]:
    ...
```

##### 输入
- `q_values`: 样本质量分数
- `labels_should_use_multi`: synthetic 标签
- `threshold`: 当前阈值候选

##### 输出
- `(p_fp, p_fn)`

#### 方法 2：compute_cost
```python
def compute_cost(
    self,
    p_fp: float,
    p_fn: float,
    lambda_fp: float,
    lambda_fn: float
) -> float:
    ...
```

#### 方法 3：search_threshold
```python
def search_threshold(
    self,
    q_values: np.ndarray,
    labels_should_use_multi: np.ndarray,
    lambda_fp: float,
    lambda_fn: float
) -> CalibrationResult:
    ...
```

##### 输出
- `CalibrationResult`

##### 作用
在 calibration split 上完成阈值搜索。

---

### 函数 1：derive_multi_beam_label_from_synthetic
```python
import numpy as np


def derive_multi_beam_label_from_synthetic(
    single_beam_error: np.ndarray,
    multi_beam_error: np.ndarray,
    improvement_margin: float
) -> np.ndarray:
    """
    Derive conservative binary supervision labels for routing calibration
    on synthetic data.

    A sample is labeled as 1 ("should use multi-beam") only when the
    multi-beam solver achieves a sufficiently large *relative* error
    reduction over the single-beam solver. Otherwise it is labeled as 0.

    This function is intentionally conservative:
    1. Labels are derived only from synthetic ground-truth errors.
    2. No routing features (F, V, Q) are used here, avoiding label leakage.
    3. Borderline cases are assigned to class 0 unless the improvement is
       clearly above the predefined margin.

    Parameters
    ----------
    single_beam_error : np.ndarray
        Absolute inversion error of the single-beam solver on synthetic data.
        Shape: (N,). Must be finite and non-negative.

    multi_beam_error : np.ndarray
        Absolute inversion error of the multi-beam solver on synthetic data.
        Shape: (N,). Must be finite and non-negative.

    improvement_margin : float
        Minimum required *relative* improvement for assigning label 1.

        Let
            r_i = (e_single_i - e_multi_i) / max(e_single_i, eps)

        Then label_i = 1 iff
            e_single_i > eps
            and e_multi_i < e_single_i
            and r_i >= improvement_margin

        Recommended range:
            improvement_margin in [0.05, 0.20]

        Interpretation:
            improvement_margin = 0.10 means multi-beam must reduce the
            single-beam error by at least 10% to be considered necessary.

    Returns
    -------
    np.ndarray
        Binary array of shape (N,), dtype=np.int64.

        label_i = 1:
            the synthetic sample should be routed to multi-beam

        label_i = 0:
            the single-beam solution is already sufficient, or the improvement
            brought by multi-beam is too small to justify routing

    Raises
    ------
    ValueError
        If the input arrays have different shapes, contain non-finite values,
        contain negative values, or if improvement_margin is invalid.

    Notes
    -----
    Reviewer-facing design rationale:
    1. The label definition is based only on solver performance against known
       synthetic ground truth, so it is externally anchored and reproducible.
    2. The criterion is deterministic and threshold-based, with no heuristic
       post-hoc adjustment from benchmark results.
    3. The positive class is defined conservatively, which reduces the risk of
       labeling marginal or noisy cases as "must use multi-beam".
    4. If the single-beam error is already numerically negligible, the sample
       is labeled as 0 by construction, because there is no practical need to
       spend extra computation on multi-beam refinement.
    """
    single_beam_error = np.asarray(single_beam_error, dtype=np.float64)
    multi_beam_error = np.asarray(multi_beam_error, dtype=np.float64)

    if single_beam_error.shape != multi_beam_error.shape:
        raise ValueError(
            "single_beam_error and multi_beam_error must have the same shape."
        )

    if single_beam_error.ndim != 1:
        raise ValueError(
            "single_beam_error and multi_beam_error must be 1D arrays."
        )

    if not np.all(np.isfinite(single_beam_error)):
        raise ValueError("single_beam_error contains non-finite values.")

    if not np.all(np.isfinite(multi_beam_error)):
        raise ValueError("multi_beam_error contains non-finite values.")

    if np.any(single_beam_error < 0.0):
        raise ValueError("single_beam_error must be non-negative.")

    if np.any(multi_beam_error < 0.0):
        raise ValueError("multi_beam_error must be non-negative.")

    if not np.isfinite(improvement_margin) or improvement_margin < 0.0:
        raise ValueError("improvement_margin must be a finite non-negative scalar.")

    eps = 1e-12

    # Relative improvement of multi-beam over single-beam.
    relative_improvement = (
        single_beam_error - multi_beam_error
    ) / np.maximum(single_beam_error, eps)

    # Conservative positive label:
    #   1) single-beam error is not already negligible
    #   2) multi-beam is strictly better
    #   3) the relative improvement exceeds the predefined margin
    labels = (
        (single_beam_error > eps) &
        (multi_beam_error < single_beam_error) &
        (relative_improvement >= improvement_margin)
    ).astype(np.int64)

    return labels
```

#### 输入

- `single_beam_error: np.ndarray`
   synthetic 数据上 single-beam 相对于已知真值的绝对误差数组，形状为 `(N,)`，必须是有限、非负的实数。

- `multi_beam_error: np.ndarray`
   synthetic 数据上 multi-beam 相对于已知真值的绝对误差数组，形状为 `(N,)`，必须是有限、非负的实数。

- `improvement_margin: float`
   **相对改进裕量阈值**。采用相对改进定义：
  $$
  r_i = \frac{e^{(s)}_i - e^{(m)}_i}{\max(e^{(s)}_i,\varepsilon)}
  $$
  其中：

  - $e^{(s)}_i$ 表示第 $i$ 个样本的 single-beam 误差
  - $e^{(m)}_i$ 表示第 $i$ 个样本的 multi-beam 误差
  - $\varepsilon$ 是数值稳定常数

  只有当：
  $$
  e^{(s)}_i > \varepsilon,\quad
  e^{(m)}_i < e^{(s)}_i,\quad
  r_i \ge \text{improvement\_margin}
  $$
  时，才赋值为 1。

  推荐取值范围：

  - `0.05`
  - `0.10`
  - `0.15`
  - `0.20`

------

#### 输出

- `np.ndarray`
   形状为 `(N,)` 的二值标签数组，`dtype=np.int64`
  - `1` 表示该 synthetic 样本应走 `multi-beam`
  - `0` 表示该 synthetic 样本不应走 `multi-beam`

------

#### 作用

该函数用于 **calibration 阶段构造严格、可复现、保守的监督标签**，其核心作用是：

1. 基于 synthetic 已知真值，比较 `single-beam` 与 `multi-beam` 的真实误差。
2. 仅当 `multi-beam` 对误差有**明确且超过阈值的相对改善**时，才将样本标记为“应走 multi-beam”。
3. 为后续 `Q_thr` 阈值标定提供监督目标。

------

#### 设计原则

这部分在论文和代码注释里都应明确写出，否则 reviewer 很容易质疑标签定义过于自由。

##### 1. 标签必须只依赖 synthetic ground truth error

该函数**只能**使用：

- `single_beam_error`
- `multi_beam_error`

来构造标签。

不能引入：

- `F`
- `V`
- `Q`
- routing score
- benchmark 上的任何统计量

否则会出现 label leakage，导致阈值学习目标和路由特征之间存在循环定义风险。

##### 2. 标签定义必须是确定性的

对于任意给定的：

- `single_beam_error`
- `multi_beam_error`
- `improvement_margin`

输出必须唯一确定。

不能出现：

- 人工目测修正
- case-by-case override
- 根据 benchmark 结果回调 margin

##### 3. 正类定义必须保守

该函数将边界样本默认划入 `0`，只有当 multi-beam 带来**足够明确的收益**时才标记为 `1`。
 这样做的理由是：

- 避免把“仅有极小收益”的样本也强行定义为应走 multi-beam
- 降低正类标签对 margin 细微变化的脆弱性
- 减少 reviewer 对“人为扩大正类范围”的质疑

##### 4. single-beam 已几乎无误时，必须强制标 0

若 `single_beam_error <= eps`，则标签直接为 0。
 原因很明确：

- 此时 single-beam 已经足够好
- 即使 multi-beam 还能略微改善，也不具有工程必要性
- 否则会人为增加“应走 multi-beam”样本比例

------

#### 论文中建议直接写清楚的标签定义

可在方法部分或附录中写成：

> For each synthetic sample, we derive a conservative routing supervision label from solver-to-ground-truth errors. Let $e^{(s)}_i$ and $e^{(m)}_i$ denote the absolute inversion errors of the single-beam and multi-beam solvers, respectively. We assign the binary label $y_i=1$ only when the multi-beam solver achieves a relative error reduction above a predefined margin:
> $$
> y_i =
> \mathbf{1}\!\left[
> e^{(s)}_i > \varepsilon,\;
> e^{(m)}_i < e^{(s)}_i,\;
> \frac{e^{(s)}_i - e^{(m)}_i}{\max(e^{(s)}_i,\varepsilon)} \ge \tau_{\mathrm{imp}}
> \right].
> $$
> This definition is intentionally conservative and depends only on synthetic ground-truth errors, thereby avoiding label leakage from routing features or benchmark outcomes.

------

#### reviewer 最可能质疑的点，以及这一定义如何回应

##### 质疑 1：你怎么定义“应走 multi-beam”

回应方式：

- 不是凭经验定义
- 不是根据 `Q` 倒推
- 不是根据 benchmark 表现反推
- 而是根据 synthetic 上**已知真值误差**严格定义

##### 质疑 2：为什么不用“只要 multi-beam 更好就标 1”

回应方式：

- 那样会把大量“收益极小”的样本也归为正类
- 会放大噪声、优化器微小波动、数值误差对标签的影响
- 因此必须设置 `improvement_margin`，让正类代表“确有工程意义的改进”

##### 质疑 3：margin 会不会太主观

回应方式：

- `improvement_margin` 是显式超参数
- 必须在 sensitivity analysis 中报告其影响
- 不能只给单点结果
- 这样 reviewer 才能看到标签定义对 margin 的稳定性

------

#### 实现注意事项

1. 误差必须统一为同一种定义
    例如都使用 absolute thickness error，不能 single-beam 用绝对误差、multi-beam 用相对误差。

2. 不允许混用 benchmark 数据
    该函数只能在 synthetic calibration 上运行。

3. 不允许在看完 benchmark 结果后反向改 `improvement_margin`
    否则 calibration protocol 就不再封闭。

4. 建议配套记录正类比例
    每次 calibration 都保存：

   - 正类占比
   - `improvement_margin`
   - label entropy
   - 不同 noise / split 下的波动

   否则 reviewer 会问标签分布是不是极端失衡。

---

## 14. 求解器模块

## 14.1 src/solvers.py

### 作用总述
负责：

- single-beam 近似求解
- multi-beam 非线性优化
- always single / always multi / routing 调度时的统一调用接口

### 建议引入的库
```python
import time
from typing import Dict, Tuple
import numpy as np
from scipy.optimize import minimize
from .types import PreprocessResult, DispersionResult, FFTFeatureResult, SolverResult
from .forward_model import AiryReflectanceModel
```

### 类 1：SingleBeamSolver
```python
class SingleBeamSolver:
    def __init__(self):
        ...
```

#### 方法 1：solve
```python
def solve(self, fft_feature: FFTFeatureResult) -> SolverResult:
    ...
```

##### 输入
- `fft_feature`

##### 输出
- `SolverResult`

##### 作用
直接返回 FFT 主峰对应厚度，作为 single-beam 估计。

---

### 类 2：MultiBeamObjective
```python
class MultiBeamObjective:
    def __init__(
        self,
        airy_model: AiryReflectanceModel,
        preprocess_result: PreprocessResult,
        dispersion_result: DispersionResult
    ):
        ...
```

#### 作用
封装优化目标函数，避免 `solvers.py` 过于零散。

#### 方法 1：weighted_residual
```python
def weighted_residual(self, thickness_um: float) -> np.ndarray:
    ...
```

##### 输出
- 加权残差数组

#### 方法 2：objective
```python
def objective(self, x: np.ndarray) -> float:
    ...
```

##### 输出
- 目标函数值

---

### 类 3：MultiBeamSolver
```python
class MultiBeamSolver:
    def __init__(
        self,
        thickness_min_um: float,
        thickness_max_um: float,
        max_iter: int,
        tol: float
    ):
        ...
```

#### 方法 1：solve
```python
def solve(
    self,
    preprocess_result: PreprocessResult,
    dispersion_result: DispersionResult,
    fft_feature: FFTFeatureResult,
    airy_model: AiryReflectanceModel,
    init_thickness_um: float | None = None
) -> SolverResult:
    ...
```

##### 输入
- 预处理结果
- 色散结果
- FFT 特征
- forward 反射模型
- 初始厚度

##### 输出
- `SolverResult`

##### 作用
执行带边界约束的非线性优化。

---

### 类 4：SolverDispatcher
```python
class SolverDispatcher:
    def __init__(
        self,
        single_solver: SingleBeamSolver,
        multi_solver: MultiBeamSolver
    ):
        ...
```

#### 方法 1：dispatch
```python
def dispatch(
    self,
    route_label: str,
    preprocess_result: PreprocessResult,
    dispersion_result: DispersionResult,
    fft_feature: FFTFeatureResult,
    airy_model: AiryReflectanceModel
) -> SolverResult:
    ...
```

##### 输入
- 路由标签
- 预处理结果
- 色散结果
- FFT 特征
- Airy 模型

##### 输出
- `SolverResult`

##### 作用
根据 route label 统一调用对应求解器。

---

## 15. 评估模块

## 15.1 src/eval_metrics.py

### 作用总述
负责：

- cross-angle consistency
- inter-method deviation
- FP/FN
- routed-to-multi fraction
- runtime aggregation
- mean ± std 统计

### 建议引入的库
```python
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
from .types import PairedAngleResult, PipelineResult, ExperimentRunSummary
```

### 类 1：PairingEvaluator
```python
class PairingEvaluator:
    def __init__(self):
        ...
```

#### 方法 1：build_pairs
```python
def build_pairs(
    self,
    results: List[PipelineResult]
) -> List[PairedAngleResult]:
    ...
```

##### 作用
把 10° / 15° 的结果按 sample_id 配对。

#### 方法 2：compute_cross_angle_error
```python
def compute_cross_angle_error(
    self,
    thickness_10deg: float,
    thickness_15deg: float
) -> float:
    ...
```

##### 输出
- `E_angle`

---

### 类 2：MethodComparisonEvaluator
```python
class MethodComparisonEvaluator:
    def __init__(self):
        ...
```

#### 方法 1：compute_inter_method_deviation
```python
def compute_inter_method_deviation(
    self,
    thickness_single: float,
    thickness_multi: float
) -> float:
    ...
```

#### 方法 2：compute_route_fraction
```python
def compute_route_fraction(
    self,
    route_labels: List[str]
) -> Dict[str, float]:
    ...
```

#### 方法 3：compute_fp_fn_rate
```python
def compute_fp_fn_rate(
    self,
    pred_use_multi: np.ndarray,
    true_use_multi: np.ndarray
) -> Dict[str, float]:
    ...
```

---

### 类 3：RuntimeEvaluator
```python
class RuntimeEvaluator:
    def __init__(self):
        ...
```

#### 方法 1：aggregate_runtime
```python
def aggregate_runtime(
    self,
    solver_results: List
) -> Dict[str, float]:
    ...
```

##### 输出
- 平均耗时、总耗时、speedup 等

---

### 类 4：StatisticsAggregator
```python
class StatisticsAggregator:
    def __init__(self):
        ...
```

#### 方法 1：mean_std
```python
def mean_std(self, values: List[float]) -> Dict[str, float]:
    ...
```

#### 方法 2：median_iqr
```python
def median_iqr(self, values: List[float]) -> Dict[str, float]:
    ...
```

#### 方法 3：aggregate_run_summaries
```python
def aggregate_run_summaries(
    self,
    summaries: List[ExperimentRunSummary]
) -> pd.DataFrame:
    ...
```

##### 作用
对 repeated runs 的所有结果做总体汇总。

---

## 16. 可视化与表格输出模块

## 16.1 src/visualization.py

### 作用总述
负责把 V3 文档要求的图表落盘。

### 建议引入的库
```python
from pathlib import Path
from typing import Dict, List
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
```

### 类 1：FigureBuilder
```python
class FigureBuilder:
    def __init__(self, output_dir: str):
        ...
```

#### 方法 1：plot_forward_model_sanity
```python
def plot_forward_model_sanity(
    self,
    wavenumber_cm1: np.ndarray,
    literature_curve: np.ndarray,
    model_curve: np.ndarray,
    save_name: str
) -> str:
    ...
```

#### 方法 2：plot_ablation_bar
```python
def plot_ablation_bar(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 3：plot_q_vs_error
```python
def plot_q_vs_error(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 4：plot_repeated_box
```python
def plot_repeated_box(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 5：plot_threshold_distribution
```python
def plot_threshold_distribution(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 6：plot_sensitivity_curve
```python
def plot_sensitivity_curve(self, df: pd.DataFrame, x_col: str, save_name: str) -> str:
    ...
```

#### 方法 7：plot_accuracy_runtime_tradeoff
```python
def plot_accuracy_runtime_tradeoff(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 8：plot_graceful_degradation
```python
def plot_graceful_degradation(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

---

### 类 2：TableBuilder
```python
class TableBuilder:
    def __init__(self, output_dir: str):
        ...
```

#### 方法 1：save_ablation_table
```python
def save_ablation_table(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 2：save_repeated_summary_table
```python
def save_repeated_summary_table(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 3：save_threshold_table
```python
def save_threshold_table(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 4：save_sensitivity_table
```python
def save_sensitivity_table(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

#### 方法 5：save_tradeoff_table
```python
def save_tradeoff_table(self, df: pd.DataFrame, save_name: str) -> str:
    ...
```

---

## 17. repeated runs 模块

## 17.1 src/repeated_runs.py

### 作用总述
负责：

- 多 noise seed
- 多 split seed
- 多 normalization scheme
- 运行完整 calibration-evaluation pipeline
- 返回所有 run 的汇总记录

### 建议引入的库
```python
from itertools import product
from typing import Dict, List, Tuple
import pandas as pd
from .types import ExperimentRunSummary
```

### 类 1：RepeatedExperimentRunner
```python
class RepeatedExperimentRunner:
    def __init__(self, experiment_config, pipeline_runner):
        ...
```

#### 作用
把完整单次实验封装起来重复执行。

#### 方法 1：run_once
```python
def run_once(
    self,
    noise_seed: int,
    split_seed: int,
    normalization_scheme: Tuple[float, float]
) -> ExperimentRunSummary:
    ...
```

##### 输入
- `noise_seed`
- `split_seed`
- `normalization_scheme`

##### 输出
- 单次实验汇总

##### 作用
执行一次完整 calibration-evaluation pipeline。

#### 方法 2：run_all
```python
def run_all(self) -> List[ExperimentRunSummary]:
    ...
```

##### 输出
- 所有 run 的结果列表

#### 方法 3：to_dataframe
```python
def to_dataframe(
    self,
    summaries: List[ExperimentRunSummary]
) -> pd.DataFrame:
    ...
```

##### 作用
把 repeated runs 结果转成 DataFrame。

---

## 18. 消融实验模块

## 18.1 src/ablation_runner.py

### 作用总述
负责四个 progressive configurations：

1. constant-index FFT
2. LD-corrected FFT
3. dispersion + suppression
4. full routing framework

### 建议引入的库
```python
from typing import Dict, List
import pandas as pd
```

### 类 1：AblationRunner
```python
class AblationRunner:
    def __init__(self, pipeline_factory):
        ...
```

#### 方法 1：run_constant_index_fft
```python
def run_constant_index_fft(self) -> pd.DataFrame:
    ...
```

#### 方法 2：run_ld_corrected_fft
```python
def run_ld_corrected_fft(self) -> pd.DataFrame:
    ...
```

#### 方法 3：run_dispersion_suppression
```python
def run_dispersion_suppression(self) -> pd.DataFrame:
    ...
```

#### 方法 4：run_full_routing
```python
def run_full_routing(self) -> pd.DataFrame:
    ...
```

#### 方法 5：run_all
```python
def run_all(self) -> pd.DataFrame:
    ...
```

##### 输出
- 消融实验汇总表

---

## 19. 压力测试模块

## 19.1 src/stress_runner.py

### 作用总述
负责：

- 常规压力条件
- 极端参数条件
- graceful degradation 分析

### 建议引入的库
```python
from typing import Dict, List
import pandas as pd
```

### 类 1：StressTestRunner
```python
class StressTestRunner:
    def __init__(self, pipeline_factory):
        ...
```

#### 方法 1：run_noise_stress
```python
def run_noise_stress(self, snr_list: List[float]) -> pd.DataFrame:
    ...
```

#### 方法 2：run_baseline_drift_stress
```python
def run_baseline_drift_stress(self, drift_list: List[float]) -> pd.DataFrame:
    ...
```

#### 方法 3：run_fringe_loss_stress
```python
def run_fringe_loss_stress(self, removal_ratio_list: List[float]) -> pd.DataFrame:
    ...
```

#### 方法 4：run_extreme_parameter_stress
```python
def run_extreme_parameter_stress(self, param_grid: Dict[str, List]) -> pd.DataFrame:
    ...
```

#### 方法 5：run_all
```python
def run_all(self) -> Dict[str, pd.DataFrame]:
    ...
```

---

## 20. 总编排模块

## 20.1 src/run_all.py

这个文件是项目总入口。  
建议把它写成**实验调度器**，不要写成一坨顺序脚本。

### 建议引入的库
```python
import argparse
from pathlib import Path
from .config_schema import build_experiment_config
from .io_utils import make_output_dirs
from .forward_model import LorentzDrudeModel, AiryReflectanceModel, SyntheticSpectrumGenerator
from .preprocess import SpectrumPreprocessor
from .fft_features import KSpaceResampler, FFTThicknessEstimator, FeatureExtractor
from .router import FeatureNormalizer, QualityScoreRouter, ThresholdCalibrator
from .solvers import SingleBeamSolver, MultiBeamSolver, SolverDispatcher
from .eval_metrics import PairingEvaluator, MethodComparisonEvaluator, RuntimeEvaluator, StatisticsAggregator
from .repeated_runs import RepeatedExperimentRunner
from .ablation_runner import AblationRunner
from .stress_runner import StressTestRunner
from .visualization import FigureBuilder, TableBuilder
```

### 类 1：FTIRPipelineRunner
```python
class FTIRPipelineRunner:
    def __init__(self, config):
        ...
```

#### 作用
组装整个流水线的所有子模块。

#### 方法 1：build_components
```python
def build_components(self) -> None:
    ...
```

##### 作用
实例化所有模型、预处理器、路由器、求解器和评估器。

#### 方法 2：run_forward_validation
```python
def run_forward_validation(self):
    ...
```

##### 输出
- validation 指标和图表路径

#### 方法 3：run_single_pipeline_for_record
```python
def run_single_pipeline_for_record(self, record):
    ...
```

##### 输入
- 单条 benchmark 或 synthetic 光谱

##### 输出
- `PipelineResult`

##### 作用
单样本全流程推理。

#### 方法 4：calibrate_threshold
```python
def calibrate_threshold(self, synthetic_records, normalization_scheme):
    ...
```

##### 输入
- synthetic calibration 数据
- 归一化方案

##### 输出
- `CalibrationResult`
- `FeatureNormalizer`

##### 作用
在 synthetic 数据上完成 normalizer 拟合和阈值选择。

#### 方法 5：run_benchmark_evaluation
```python
def run_benchmark_evaluation(self, benchmark_records, threshold, normalizer):
    ...
```

##### 输出
- benchmark 结果列表和指标汇总

#### 方法 6：run_repeated_experiments
```python
def run_repeated_experiments(self):
    ...
```

#### 方法 7：run_ablation
```python
def run_ablation(self):
    ...
```

#### 方法 8：run_sensitivity
```python
def run_sensitivity(self):
    ...
```

#### 方法 9：run_stress_tests
```python
def run_stress_tests(self):
    ...
```

#### 方法 10：run_tradeoff_comparison
```python
def run_tradeoff_comparison(self):
    ...
```

##### 作用
统一跑三种模式：
- `always_single`
- `always_multi`
- `routing`

#### 方法 11：export_all_reports
```python
def export_all_reports(self):
    ...
```

##### 作用
统一导出图、表、CSV、JSON summary。

---

### 函数 1：parse_args
```python
def parse_args():
    ...
```

#### 输入
- 命令行参数

#### 输出
- argparse Namespace

#### 作用
支持例如：
- `--config configs/benchmark.yaml`
- `--mode full`
- `--mode ablation`
- `--mode repeated`
- `--mode stress`

---

### 函数 2：main
```python
def main():
    ...
```

#### 作用
程序总入口。

---

## 21. 每个核心文件的导入关系

## 21.1 forward_model.py
### 依赖的第三方库
- `numpy`
- `scipy.signal`

### 依赖的内部文件
- `types.py`

---

## 21.2 preprocess.py
### 依赖的第三方库
- `numpy`
- `scipy.signal`

### 依赖的内部文件
- `types.py`

---

## 21.3 fft_features.py
### 依赖的第三方库
- `numpy`
- `scipy.interpolate`
- `scipy.signal`

### 依赖的内部文件
- `types.py`

---

## 21.4 router.py
### 依赖的第三方库
- `numpy`

### 依赖的内部文件
- `types.py`

---

## 21.5 solvers.py
### 依赖的第三方库
- `numpy`
- `scipy.optimize`

### 依赖的内部文件
- `types.py`
- `forward_model.py`

---

## 21.6 eval_metrics.py
### 依赖的第三方库
- `numpy`
- `pandas`

### 依赖的内部文件
- `types.py`

---

## 21.7 repeated_runs.py
### 依赖的第三方库
- `pandas`

### 依赖的内部文件
- `types.py`
- `run_all.py` 中暴露的 `pipeline_runner`

---

## 21.8 run_all.py
### 依赖的第三方库
- `argparse`
- `pathlib`

### 依赖的内部文件
- 几乎所有核心模块

---

## 22. 推荐 requirements.txt

```text
numpy
scipy
pandas
matplotlib
pyyaml
scikit-learn
```

### 可选依赖
```text
seaborn
jupyter
pytest
```

当前主框架中，`seaborn` 不是必需项。  
图表完全可以用 `matplotlib` 完成。

---

## 23. 配置文件建议

## 23.1 configs/benchmark.yaml
负责：

- benchmark 路径
- preprocess 默认参数
- dispersion 默认参数
- solver 默认参数

---

## 23.2 configs/synthetic.yaml
负责：

- synthetic 厚度范围
- noise ranges
- drift ranges
- fringe degradation ranges
- 样本数量

---

## 23.3 configs/ablation.yaml
负责：

- 四个配置开关
- 是否启用色散校正
- 是否启用 suppression
- 是否启用 routing

---

## 23.4 configs/sensitivity.yaml
负责：

- `Q_thr` shift 列表
- `w_F/w_V` 列表
- `sigma` 列表
- normalization 列表
- cost ratio 列表

---

## 23.5 configs/stress.yaml
负责：

- SNR stress
- drift stress
- fringe loss stress
- extreme parameter grid

---

## 24. 你真正应该先写哪些文件

按实现顺序，我建议：

### 第一阶段
1. `types.py`
2. `config_schema.py`
3. `io_utils.py`

先把“数据流和配置流”固定下来。

### 第二阶段
4. `forward_model.py`
5. `preprocess.py`
6. `fft_features.py`

先让 `single-beam candidate + F + V` 稳定出来。

### 第三阶段
7. `router.py`
8. `solvers.py`

把 routing 和 `always_multi` 接上。

### 第四阶段
9. `eval_metrics.py`
10. `visualization.py`

先把指标和图表跑通。

### 第五阶段
11. `ablation_runner.py`
12. `repeated_runs.py`
13. `stress_runner.py`
14. `run_all.py`

最后再做系统级实验调度。

---

## 25. 最小可运行版本 MVP

如果你想尽快先出第一版能跑的框架，建议 MVP 只保留：

- `types.py`
- `forward_model.py`
- `preprocess.py`
- `fft_features.py`
- `router.py`
- `solvers.py`
- `eval_metrics.py`
- `run_all.py`

MVP 先支持三件事：

1. benchmark 单次评估
2. synthetic 阈值校准
3. always single / always multi / routing 三种模式对比

等这三件事通了，再补：

- repeated runs
- sensitivity
- stress
- figure/table exporters

---

## 26. 关键函数之间的调用关系

```text
run_all.main
  -> build_experiment_config
  -> FTIRPipelineRunner.build_components
  -> BenchmarkDataLoader.load_all
  -> SyntheticSpectrumGenerator.generate_dataset
  -> FTIRPipelineRunner.calibrate_threshold
       -> SpectrumPreprocessor.process
       -> LorentzDrudeModel.compute_refractive_index
       -> FeatureExtractor.extract
       -> FeatureNormalizer.fit
       -> ThresholdCalibrator.search_threshold
  -> FTIRPipelineRunner.run_benchmark_evaluation
       -> SpectrumPreprocessor.process
       -> LorentzDrudeModel.compute_refractive_index
       -> FeatureExtractor.extract
       -> QualityScoreRouter.route
       -> SolverDispatcher.dispatch
  -> PairingEvaluator.build_pairs
  -> StatisticsAggregator.aggregate_run_summaries
  -> FigureBuilder / TableBuilder export
```

---

## 27. 需要特别注意的实现陷阱

## 27.1 阈值泄漏风险
最危险的问题是 benchmark 信息反向泄漏进 calibration。

### 具体风险
- 在 benchmark 上观察结果后再改 `Q_thr`
- 用 benchmark 样本重新拟合 normalizer
- 根据 benchmark 表现修改 `lambda_fp/lambda_fn`

### 解决方案
- `FeatureNormalizer.fit()` 只允许在 calibration 数据上调用
- `ThresholdCalibrator.search_threshold()` 只接受 calibration 数据
- `run_benchmark_evaluation()` 只接收冻结后的参数对象

---

## 27.2 single 和 multi 求解器状态污染
如果 multi-beam 优化结果反过来覆盖了 single-beam 候选，后面会很难复查。

### 解决方案
- `FFTFeatureResult.single_beam_thickness_um` 永远保持只读语义
- `SolverResult` 单独保存最终估计
- 不在原对象上原地改写厚度

---

## 27.3 repeated runs 不可复现
如果随机种子散落在不同函数里，重复实验会失控。

### 解决方案
- 统一通过 `np.random.default_rng(seed)` 传入
- 每个 run 明确记录 `noise_seed` 和 `split_seed`
- 输出 JSON summary

---

## 27.4 指标定义漂移
这类问题在后期写论文时非常常见。

### 解决方案
在 `eval_metrics.py` 中集中定义：

- `cross_angle_error_pct`
- `inter_method_deviation_pct`
- `fp_rate`
- `fn_rate`
- `route_fraction`
- `speedup_vs_always_multi`

不要在 notebook 或临时脚本里各写一套。

---

## 28. 从论文实验到代码模块的映射表

| V3 实验阶段 | 对应代码模块 | 核心输出 |
|---|---|---|
| 阶段 A benchmark 数据整理 | `io_utils.py` | `SpectrumRecord`、QC 表 |
| 阶段 B synthetic calibration 数据生成 | `forward_model.py` | synthetic `SpectrumRecord` |
| 阶段 C forward-model sanity check | `forward_model.py` + `visualization.py` | RMSE、曲线图 |
| 阶段 D 预处理与 FFT 特征 | `preprocess.py` + `fft_features.py` | `d_single`、`F`、`V` |
| 阶段 E 阈值校准 | `router.py` | `Q_thr`、`P_FP`、`P_FN` |
| 阶段 F benchmark 正式评估 | `run_all.py` + `solvers.py` | 厚度估计、route label |
| 阶段 G 边界行为分析 | `eval_metrics.py` + `visualization.py` | Q-vs-error 图、FP/FN 分布 |
| repeated runs | `repeated_runs.py` | mean ± std |
| sensitivity | `run_all.py` / `stress_runner.py` | 参数扫描表和曲线 |
| always multi-beam 对照 | `router.py` + `solvers.py` | accuracy-runtime tradeoff |

---

## 29. 最终建议

### 29.1 如果你追求“先能跑”
优先按 V3 的 8 个主文件实现。

### 29.2 如果你追求“后面投稿不返工”
把 `types.py`、`config_schema.py`、`io_utils.py`、`visualization.py` 一开始就补上。

### 29.3 如果你追求“代码审稿风格的可复现性”
建议再做三件事：

1. `tests/` 目录加单元测试
2. 每次运行自动保存配置快照
3. 每个主实验输出一份 `run_summary.json`

---

## 30. 文档的最终定位

这份文档的定位是：

- **代码结构蓝图**
- **模块职责说明书**
- **类与函数接口设计文档**
- **后续真正写代码时的实施纲要**

它还不是完整源码。  
你后面真正进入实现阶段时，最自然的下一步是：

1. 我先按这个蓝图给你生成 `types.py + config_schema.py + io_utils.py`
2. 再生成 `forward_model.py`
3. 再生成 `preprocess.py + fft_features.py`
4. 最后拼成第一版可运行工程

这样推进，出错率最低，后期返工最少。
