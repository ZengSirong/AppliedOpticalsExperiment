from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .types import ExperimentRunSummary, SpectrumRecord


def _select_two_numeric_columns(df: pd.DataFrame) -> Tuple[pd.Series, pd.Series]:
    if df.empty:
        raise ValueError("Input dataframe is empty.")

    numeric_cols = [
        c
        for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and df[c].notna().sum() > 0
    ]
    if len(numeric_cols) >= 2:
        return df[numeric_cols[0]], df[numeric_cols[1]]

    converted = []
    for col in df.columns:
        s = pd.to_numeric(df[col], errors="coerce")
        converted.append((col, s.notna().sum(), s))
    converted.sort(key=lambda x: x[1], reverse=True)
    if len(converted) < 2 or converted[1][1] == 0:
        raise ValueError("Cannot identify two numeric columns for spectrum data.")
    return converted[0][2], converted[1][2]


class BenchmarkDataLoader:
    def __init__(
        self,
        root_dir: str,
        file_glob: str = "*.xlsx",
        file_specs: Optional[List[Dict[str, object]]] = None,
        default_material_cycle: Optional[List[str]] = None,
    ):
        self.root_dir = Path(root_dir)
        self.file_glob = file_glob
        self.file_specs = file_specs or []
        self.default_material_cycle = default_material_cycle or ["sic", "si"]

    def _scan_files(self) -> List[Path]:
        if self.file_specs:
            files = []
            for spec in self.file_specs:
                p = Path(str(spec["path"]))
                if not p.is_absolute():
                    p = (self.root_dir / p).resolve()
                files.append(p)
            return files
        files = sorted(self.root_dir.glob(self.file_glob))
        if files:
            return files
        return sorted(self.root_dir.glob("*.csv"))

    def _infer_meta(
        self,
        path: Path,
        idx: int,
        total_files: int,
        default_sample_id: Optional[str] = None,
        default_material: Optional[str] = None,
    ) -> Tuple[str, str, float]:
        pair_idx = idx // 2
        if default_sample_id is None:
            sample_id = f"sample_{pair_idx + 1:03d}"
        else:
            sample_id = default_sample_id

        if default_material is None:
            if self.default_material_cycle:
                material = self.default_material_cycle[pair_idx % len(self.default_material_cycle)]
            else:
                material = "sic"
        else:
            material = default_material

        # Fallback angle assignment: alternating 10/15 by file order.
        angle = 10.0 if idx % 2 == 0 else 15.0

        name = path.stem.lower()
        angle_match = re.search(r"(\d+)\s*deg", name)
        if angle_match:
            angle = float(angle_match.group(1))
        elif "10" in name:
            angle = 10.0
        elif "15" in name:
            angle = 15.0

        if "si_" in name or name.startswith("si"):
            material = "si"
        elif "sic" in name:
            material = "sic"

        # Optional sample id extraction from common naming patterns.
        sample_match = re.search(r"(sample|dataset|set|样本|附件)\s*[_-]?(\d+)", name)
        if sample_match:
            sid = int(sample_match.group(2))
            sample_id = f"sample_{sid:03d}"

        return sample_id, material, angle

    def _load_one_file(self, path: Path, idx: int, total_files: int) -> SpectrumRecord:
        if path.suffix.lower() in {".xlsx", ".xls"}:
            df = pd.read_excel(path)
        else:
            df = pd.read_csv(path)

        wv_series, ref_series = _select_two_numeric_columns(df)
        arr = pd.DataFrame({"wv": wv_series, "ref": ref_series}).dropna()
        arr = arr.sort_values("wv")

        wavenumber_cm1 = arr["wv"].to_numpy(dtype=float)
        reflectance = arr["ref"].to_numpy(dtype=float)

        if np.nanmax(reflectance) > 1.5:
            reflectance = reflectance / 100.0
        reflectance = np.clip(reflectance, 0.0, 1.2)

        sample_id, material_type, angle = self._infer_meta(path, idx, total_files=total_files)
        if self.file_specs:
            spec = self.file_specs[idx]
            sample_id = str(spec.get("sample_id", sample_id))
            material_type = str(spec.get("material_type", material_type))
            angle = float(spec.get("incident_angle_deg", angle))

        return SpectrumRecord(
            sample_id=sample_id,
            material_type=material_type,
            incident_angle_deg=angle,
            wavenumber_cm1=wavenumber_cm1,
            reflectance=reflectance,
            metadata={"source_file": str(path)},
        )

    def load_all(self) -> List[SpectrumRecord]:
        files = self._scan_files()
        if not files:
            raise FileNotFoundError(
                f"No benchmark files found in {self.root_dir} with glob={self.file_glob}"
            )
        spectra = []
        total_files = len(files)
        for idx, path in enumerate(files):
            spectra.append(self._load_one_file(path, idx, total_files=total_files))
        return spectra

    def pair_by_sample_and_angle(
        self, spectra: List[SpectrumRecord]
    ) -> Dict[str, Tuple[SpectrumRecord, SpectrumRecord]]:
        grouped: Dict[str, Dict[str, SpectrumRecord]] = {}
        for rec in spectra:
            key = f"{rec.material_type}:{rec.sample_id}"
            grouped.setdefault(key, {})
            if abs(rec.incident_angle_deg - 10.0) < 1.0:
                grouped[key]["10"] = rec
            elif abs(rec.incident_angle_deg - 15.0) < 1.0:
                grouped[key]["15"] = rec

        pairs = {}
        for key, g in grouped.items():
            if "10" in g and "15" in g:
                pairs[key] = (g["10"], g["15"])
        return pairs

    def run_qc(self, spectra: List[SpectrumRecord]) -> pd.DataFrame:
        rows = []
        for rec in spectra:
            wv = rec.wavenumber_cm1
            rf = rec.reflectance
            monotonic = bool(np.all(np.diff(wv) > 0) or np.all(np.diff(wv) < 0))
            rows.append(
                {
                    "sample_id": rec.sample_id,
                    "material_type": rec.material_type,
                    "incident_angle_deg": rec.incident_angle_deg,
                    "num_points": len(wv),
                    "monotonic_wavenumber": monotonic,
                    "nan_ratio": float(np.mean(~np.isfinite(rf))),
                    "reflectance_min": float(np.nanmin(rf)),
                    "reflectance_max": float(np.nanmax(rf)),
                    "source_file": rec.metadata.get("source_file", ""),
                }
            )
        return pd.DataFrame(rows)


class SyntheticDataManager:
    def __init__(self, root_dir: str):
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save_split(
        self,
        train_df: pd.DataFrame,
        val_df: pd.DataFrame,
        stress_df: pd.DataFrame,
        split_seed: int,
    ) -> None:
        split_dir = self.root_dir / f"split_{split_seed}"
        split_dir.mkdir(parents=True, exist_ok=True)
        train_df.to_csv(split_dir / "calibration_train.csv", index=False)
        val_df.to_csv(split_dir / "calibration_val.csv", index=False)
        stress_df.to_csv(split_dir / "stress_test.csv", index=False)

    def load_split(self, split_seed: int) -> Dict[str, pd.DataFrame]:
        split_dir = self.root_dir / f"split_{split_seed}"
        return {
            "train": pd.read_csv(split_dir / "calibration_train.csv"),
            "val": pd.read_csv(split_dir / "calibration_val.csv"),
            "stress": pd.read_csv(split_dir / "stress_test.csv"),
        }


def save_run_summary(summary: ExperimentRunSummary, output_path: str) -> None:
    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(asdict(summary), f, ensure_ascii=False, indent=2)


def save_dataframe(df: pd.DataFrame, path: str) -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)


def make_output_dirs(root_dir: str) -> None:
    root = Path(root_dir)
    for name in ["figs", "tables", "logs", "seedwise_csv", "checkpoints", "reports"]:
        (root / name).mkdir(parents=True, exist_ok=True)
