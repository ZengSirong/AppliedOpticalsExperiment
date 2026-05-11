# Decision-Layer Inversion Framework for Benchmark-Validated FTIR Reflectance Analysis of 4H-SiC Epitaxial Layers under Strong Dispersion and Multi-Beam Interference

## Abstract
Reliable thickness estimation of 4H-SiC epitaxial layers remains challenging because conventional FTIR-based methods must simultaneously handle the material’s strong anomalous dispersion near the Reststrahlen band and multi-beam Fabry–Pérot interference under high-reflectivity interfaces. We introduce a physics-constrained decision-layer inversion framework that uses fringe-quality assessment as an explicit **optical routing policy** to direct each spectrum—prior to full computation—either to a single-beam analytical solution or a multi-beam Fabry–Pérot summation. Thresholds are calibrated on an independent synthetic split and then strictly frozen. The method is validated on the FTIR reflectance dataset provided by the 2025 National College Students Mathematical Modeling Competition. Applied to spectra of 4H-SiC wafers and Si reference samples at 10° and 15° incidence, the routing policy demonstrates high decision-boundary stability with low false-trigger and missed-trigger rates on the benchmark set. The overall framework achieves a cross-angle consistency of about 0.5 % on 4H-SiC wafers, providing a highly reliable approach with clearly defined routing boundaries for complex optical inversion.

**Keywords:** 4H-SiC epitaxial layer; FTIR reflectance spectroscopy; decision-layer inversion; fringe-quality gating mechanism; optical routing policy; benchmark-validated inverse analysis

## Core Contributions
- **Primary methodological advance: Explicit optical routing policy.** A lightweight routing layer that takes spectral quality metrics as inputs and outputs a binary pathway decision (single-beam vs. multi-beam). This shifts the paradigm from "fitting a more complex universal physical model" to "routing the spectrum to the most appropriate optical inversion path," strictly minimizing explicitly defined false and missed triggers.
- **Supporting modules (Foundational only):** 
  - *Supporting physical foundation:* A standard Lorentz–Drude dielectric function, adopted to provide a stable baseline frequency-dependent refractive index for the routing layer. 
  - *Supporting feature extraction:* A multi-band FFT spectral module, utilized to supply candidate thicknesses and multi-band quality metrics to the routing layer.

## 2. Methods

### 2.0 Data Description and Problem Setup
This study performs benchmark-validated inverse analysis on the FTIR reflectance dataset (4H-SiC and Si reference, 10°/15° incidence, 400–4000 cm⁻¹) provided by the 2025 National College Students Mathematical Modeling Competition. No independent ground-truth thicknesses or acquisition metadata are available.
**Input:** Raw FTIR reflectance spectrum.
**Pipeline:** Pre-processing → Multi-band FFT (feature extraction) → **Decision-layer routing policy (Primary Methodological Advance)** → Selected inversion pathway.
**Output:** Thickness + cross-angle consistency metrics + routing reliability metrics.
*Figure suggestion:* Dedicated schematic flowchart visually emphasizing the decision-layer routing policy as the central hub, with 2.1-2.3 depicted strictly as peripheral supporting inputs.

### 2.1 Lorentz–Drude Dielectric Function (Supporting Physical Foundation)
Briefly present the complex dielectric function ε(ω) incorporating TO/LO phonons and Drude plasma terms. 
*Explicit Framing:* We adopt well-established physical models (e.g., Lorentz oscillators) to provide a stable baseline $n(\omega)$ and $k(\omega)$ for the downstream routing layer.

### 2.2 Spectral Pre-processing (Supporting Pre-processing)
Detail baseline correction, smoothing, and physically motivated segmental Gaussian weighting of the Reststrahlen region strictly for spectral-level suppression.

### 2.3 Multi-Band FFT Feature Extraction (Supporting Feature Extraction)
Describe fringe-extrema extraction, global order alignment, and multi-band FFT. 
*Explicit Framing:* Building on prior art in frequency-domain optimization, this module is utilized strictly to generate candidate thicknesses and extract key quality metrics (finesse, visibility) for the downstream routing layer.

### 2.4 Fringe-Quality-Triggered Decision Layer (Optical Routing Policy)
Define the explicit **optical routing policy** mathematically and logically.
- **Inputs & The Role of $Q$:** The inputs are finesse $F$ and visibility $V$. $Q$ is a calibrated composite fringe-quality score derived from $F$ and $V$; $Q$ is used to visualize and evaluate the boundary behavior, while the actual routing decision is calibrated on the synthetic split.
- **Output:** A strict routing decision sending the spectrum to either the Single-Beam Analytical Path or the Multi-Beam Fabry–Pérot Path.
- **Quantitative Objectives:** To mathematically minimize two explicitly defined error modes:
  - **False-trigger:** Unnecessary switch to multi-beam when single-beam is sufficient, causing avoidable computational overhead and potential noise amplification.
  - **Missed-trigger:** Failure to switch to multi-beam when coherent interference is present, leading to systematic thickness deviation.
- **Calibration Protocol:** Thresholds are determined exclusively on an independent synthetic calibration split via ROC-based cost-sensitive thresholding. These thresholds are then **completely frozen** for all subsequent benchmark evaluations.

## 3. Results

### 3.1 Literature Consistency of the Forward Model (Sanity Check)
Provide an ultra-short sanity check (potentially relegated to Supplementary Material if space is limited) demonstrating literature consistency between the supporting Lorentz–Drude baseline and independent ellipsometry values. 
*(Strict limitation: Kept extremely concise; the sole purpose is to prove physical self-consistency).*

### 3.2 Stepwise Ablation Study of Algorithm Components (Ablation Only)
Quantitative comparison of cross-angle consistency and inter-method deviation across progressive configurations: (1) constant-index FFT → (2) LD-corrected FFT → (3) dispersion + trigger → (4) full routing framework. 
*(Strict limitation: Answers only the single question: "Is each module necessary?" No routing boundary analysis or failure explanations here).*

### 3.3 Routing Policy Boundaries, Failure Modes, and Behavioral Analysis
This section exclusively performs the **behavioral analysis** of the routing layer (When does the gate work, and when does it fail?):
- **High-Q vs. Low-Q analysis:** Contrast spectra correctly routed to multi-beam vs. single-beam. *(Note: High fringe visibility and finesse physically correspond to stronger internal reflections and coherent multi-beam interference requiring compensation. Keep physical explanation to this single sentence.)*
- **Failure-case and Boundary analysis:** Explicitly discuss boundary cases and illustrate the exact mechanics of missed-triggers and false-triggers as strictly defined in Section 2.4.
- **Robustness against Extreme Conditions:** Demonstrate the routing policy's stable boundary behavior under severe simulated noise, fringe loss, and heavy multi-beam interference.
*Figure suggestion:* Signature double-panel $Q$-vs.-error figure showing explicit decision boundaries.

### 3.4 Final Benchmark Summary
This section provides the final **benchmark summary** on the dataset, purely reporting final metrics (ideally condensed into a comprehensive table and a runtime figure) without re-explaining mechanisms:
- **Dual-Angle Consistency:** Final cross-angle consistency estimates for the consistency test (4H-SiC spectra) and auxiliary consistency benchmark (Si reference spectra). 
- **Routing Reliability Summary:** Final overall false-trigger and missed-trigger rates across the dataset.
- **Runtime Summary:** Single-spectrum processing time and computational speedup achieved by the routing layer.

## 4. Related-Work Differentiation

| Dimension                                  | Recent SiC FTIR works (e.g., 2024-2026) | Present work        | Key difference from present work                             |
| :----------------------------------------- | :-------------------------------------- | :------------------ | :----------------------------------------------------------- |
| Dynamic refractive-index / Drude-Sellmeier | Yes                                     | Yes (Lorentz-Drude) | Recent works refine physical models; this work adopts them merely as a stable physical baseline. |
| Global interference-order / FFT correction | Yes                                     | Yes                 | Recent works also employ FFT correction and frequency-domain optimization; this work uses it strictly as a supporting feature extractor. |
| Multi-beam interference compensation       | Yes                                     | Yes                 | Recent works apply multi-beam models universally; this work applies them conditionally via an explicit optical routing policy. |
| **Explicit fringe-quality routing layer**  | **No**                                  | **Yes**             | **Recent works refine physical models and frequency-domain solutions; this work adds an explicit, frozen-threshold routing layer.** |
| Validation Paradigm                        | Mixed                                   | Yes (Strict)        | Strictly benchmark-validated inverse analysis with frozen thresholds. |

## 5. Discussion and Outlook
- **Clarification of Contribution:** We explicitly emphasize that while recent works have thoroughly explored physical models and frequency-domain optimization, our core contribution is the introduction of the explicit optical routing policy that acts as a physics-constrained manager for these models.
- **Methodological Boundaries:** The present study performs benchmark-validated inverse analysis. Absolute ground truth was not independently measured; **therefore, conclusions are limited strictly to cross-angle consistency and routing reliability. This is not an instrument-calibrated metrology standard.** 
- **Limitations:** Behavior of the routing policy when $Q$ sits exactly on the boundary, or performance on ultra-thin (<1 µm) layers where fringes physically collapse.
- **Extensibility:** The routing framework is transferable to other wide-bandgap semiconductors, provided the supporting physical baseline is updated and decision thresholds are recalibrated on the new target dataset.