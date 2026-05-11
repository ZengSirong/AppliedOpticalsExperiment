from __future__ import annotations

from pathlib import Path
from typing import Optional

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


class FigureBuilder:
    def __init__(self, output_dir: str):
        self.fig_dir = Path(output_dir) / "figs"
        self.fig_dir.mkdir(parents=True, exist_ok=True)

    def _save(self, save_name: str) -> str:
        path = self.fig_dir / save_name
        plt.tight_layout()
        plt.savefig(path, dpi=180)
        plt.close()
        return str(path)

    def plot_forward_model_sanity(
        self,
        wavenumber_cm1: np.ndarray,
        model_curve: np.ndarray,
        save_name: str,
        literature_curve: Optional[np.ndarray] = None,
    ) -> str:
        plt.figure(figsize=(8, 4))
        plt.plot(wavenumber_cm1, model_curve, label="model", linewidth=1.4)
        if literature_curve is not None and len(literature_curve) == len(wavenumber_cm1):
            plt.plot(wavenumber_cm1, literature_curve, label="literature", linewidth=1.8)
        plt.xlabel("Wavenumber (cm^-1)")
        plt.ylabel("n")
        plt.legend()
        plt.title("Forward Model Sanity Check")
        return self._save(save_name)

    def plot_ablation_bar(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(9, 4))
        x = np.arange(len(df))
        plt.bar(x - 0.2, df["sic_consistency_pct"], width=0.4, label="SiC consistency (%)")
        plt.bar(x + 0.2, df["runtime_per_spectrum_sec"], width=0.4, label="Runtime (s)")
        plt.xticks(x, df["configuration"], rotation=20, ha="right")
        plt.legend()
        plt.title("Ablation: Consistency vs Runtime")
        return self._save(save_name)

    def plot_q_vs_error(self, df: pd.DataFrame, save_name: str) -> str:
        fig, axes = plt.subplots(1, 2, figsize=(10, 4))
        valid = df.copy()
        if "error_proxy" in valid.columns:
            valid = valid[np.isfinite(valid["error_proxy"])]
        axes[0].scatter(valid["q_value"], valid["error_proxy"], s=12, alpha=0.75)
        axes[0].set_xlabel("Q")
        axes[0].set_ylabel("Error proxy")
        axes[0].set_title("Q vs Error")

        fp = valid.loc[valid["error_type"] == "fp", "error_proxy"].to_numpy(dtype=float)
        fn = valid.loc[valid["error_type"] == "fn", "error_proxy"].to_numpy(dtype=float)
        other = valid.loc[~valid["error_type"].isin(["fp", "fn"]), "error_proxy"].to_numpy(dtype=float)
        if len(fp):
            axes[1].hist(fp, bins=20, alpha=0.7, label="FP")
        if len(fn):
            axes[1].hist(fn, bins=20, alpha=0.7, label="FN")
        if not len(fp) and not len(fn) and len(other):
            axes[1].hist(other, bins=20, alpha=0.7, label="all")
        axes[1].set_title("FP/FN Error Histogram")
        handles, labels = axes[1].get_legend_handles_labels()
        if handles:
            axes[1].legend()
        return self._save(save_name)

    def plot_repeated_box(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(7, 4))
        cols = [
            c
            for c in [
                "metric__routing_sic_consistency_pct",
                "metric__single_sic_consistency_pct",
                "metric__multi_sic_consistency_pct",
            ]
            if c in df.columns
        ]
        data = [df[c].to_numpy(dtype=float) for c in cols]
        labels = [c.replace("metric__", "").replace("_sic_consistency_pct", "") for c in cols]
        if data:
            plt.boxplot(data, labels=labels)
        plt.ylabel("SiC consistency (%)")
        plt.title("Repeated Runs Distribution")
        return self._save(save_name)

    def plot_threshold_distribution(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(7, 4))
        if "threshold" in df.columns:
            plt.hist(df["threshold"], bins=20, alpha=0.85)
        plt.xlabel("Q threshold")
        plt.ylabel("Count")
        plt.title("Threshold Distribution")
        return self._save(save_name)

    def plot_sensitivity_curve(self, df: pd.DataFrame, x_col: str, save_name: str) -> str:
        plt.figure(figsize=(8, 4))
        grouped = df.groupby("parameter")
        for name, g in grouped:
            gg = g.sort_values(x_col)
            plt.plot(gg[x_col], gg["sic_consistency_pct"], marker="o", label=name)
        plt.xlabel(x_col)
        plt.ylabel("SiC consistency (%)")
        plt.title("Sensitivity Curve")
        plt.legend()
        return self._save(save_name)

    def plot_weight_sensitivity(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(8, 4))
        g = df[df["parameter"] == "weights"].copy()
        if not g.empty:
            g = g.sort_values("condition_value")
            plt.plot(g["condition_value"], g["sic_consistency_pct"], marker="o", label="SiC consistency (%)")
            if "runtime_per_spectrum_sec" in g.columns:
                ax = plt.gca().twinx()
                ax.plot(g["condition_value"], g["runtime_per_spectrum_sec"], marker="s", color="tab:red", label="Runtime (s)")
                ax.set_ylabel("Runtime / spectrum (s)")
        plt.xlabel("w_F")
        plt.ylabel("SiC consistency (%)")
        plt.title("Weight Sensitivity")
        return self._save(save_name)

    def plot_sigma_sensitivity(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(8, 4))
        g = df[df["parameter"] == "sigma_cm1"].copy()
        if not g.empty:
            g = g.sort_values("condition_value")
            plt.plot(g["condition_value"], g["sic_consistency_pct"], marker="o", label="SiC consistency (%)")
            if "runtime_per_spectrum_sec" in g.columns:
                ax = plt.gca().twinx()
                ax.plot(g["condition_value"], g["runtime_per_spectrum_sec"], marker="s", color="tab:red", label="Runtime (s)")
                ax.set_ylabel("Runtime / spectrum (s)")
        plt.xlabel("Sigma (cm^-1)")
        plt.ylabel("SiC consistency (%)")
        plt.title("Sigma Sensitivity")
        return self._save(save_name)

    def plot_accuracy_runtime_tradeoff(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(6, 5))
        plt.scatter(df["runtime_per_spectrum_sec"], df["sic_consistency_pct"], s=80)
        for _, row in df.iterrows():
            plt.text(row["runtime_per_spectrum_sec"], row["sic_consistency_pct"], str(row["method"]))
        plt.xlabel("Runtime per spectrum (s)")
        plt.ylabel("SiC consistency (%)")
        plt.title("Accuracy-Runtime Tradeoff")
        return self._save(save_name)

    def plot_graceful_degradation(self, df: pd.DataFrame, save_name: str) -> str:
        plt.figure(figsize=(8, 4))
        plt.plot(df["condition_value"], df["sic_consistency_pct"], marker="o", label="consistency")
        if "fp_rate" in df.columns:
            plt.plot(df["condition_value"], df["fp_rate"] * 100.0, marker="s", label="FP (%)")
        if "fn_rate" in df.columns:
            plt.plot(df["condition_value"], df["fn_rate"] * 100.0, marker="^", label="FN (%)")
        plt.xlabel("Condition value")
        plt.ylabel("Metric")
        plt.title("Graceful Degradation")
        plt.legend()
        return self._save(save_name)


class TableBuilder:
    def __init__(self, output_dir: str):
        self.table_dir = Path(output_dir) / "tables"
        self.table_dir.mkdir(parents=True, exist_ok=True)

    def _save(self, df: pd.DataFrame, save_name: str) -> str:
        path = self.table_dir / save_name
        df.to_csv(path, index=False)
        return str(path)

    def save_ablation_table(self, df: pd.DataFrame, save_name: str) -> str:
        return self._save(df, save_name)

    def save_repeated_summary_table(self, df: pd.DataFrame, save_name: str) -> str:
        return self._save(df, save_name)

    def save_threshold_table(self, df: pd.DataFrame, save_name: str) -> str:
        return self._save(df, save_name)

    def save_sensitivity_table(self, df: pd.DataFrame, save_name: str) -> str:
        return self._save(df, save_name)

    def save_tradeoff_table(self, df: pd.DataFrame, save_name: str) -> str:
        return self._save(df, save_name)
