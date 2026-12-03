"""Permutation importance and SHAP adapters for saved AutoGluon predictors."""
from __future__ import annotations

import pickle
from pathlib import Path
from typing import Any

import pandas as pd


class SolarPermutationImportance:
    METEOROLOGY = (
        "ghi", "t_air", "hr", "wind_speed", "pressure", "precip_mm"
    )
    EXCLUDED_MODELS = ("SeasonalNaive", "DynamicOptimizedTheta", "AutoETS")

    def run(
        self, predictor: Any, test_data: Any, output_dir: str | Path,
        subsample_size: int = 500,
    ) -> pd.DataFrame:
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)
        rows = []
        for model_name in predictor.model_names():
            if model_name in self.EXCLUDED_MODELS:
                continue
            importance = predictor.feature_importance(
                data=test_data, model=model_name,
                features=list(self.METEOROLOGY),
                subsample_size=subsample_size,
            )
            for feature in self.METEOROLOGY:
                if feature in importance.index:
                    rows.append({
                        "model": model_name, "feature": feature,
                        "importance": float(importance.loc[feature, "importance"]),
                    })
        result = pd.DataFrame(rows)
        if result.empty:
            raise RuntimeError("No meteorological permutation importance produced")
        result.to_parquet(destination / "permutation_importance.parquet", index=False)
        return result


class SolarShapAnalyzer:
    """Analyze DirectTabular q=0.5; accesses AutoGluon private model internals."""

    LAGS = (
        1, 2, 3, 4, 5, 6, 7, 23, 24, 25, 47, 48, 49, 71, 72, 73,
        95, 96, 97, 119, 120, 121, 143, 144, 145, 167, 168, 169,
        335, 336, 337, 503, 504, 505, 671, 672, 673, 719, 720, 721,
    )
    METEOROLOGY = (
        "ghi", "t_air", "hr", "wind_speed", "pressure", "precip_mm"
    )

    @staticmethod
    def load_booster(predictor: Any, model_name: str = "DirectTabular") -> Any:
        model = predictor._learner.load_trainer().load_model(model_name)
        tabular = model.most_recent_model.get_tabular_model()
        return tabular.model.model.model_dict[0.5]

    def build_features(
        self, unified: pd.DataFrame, static: pd.DataFrame,
        feature_names: list[str],
    ) -> pd.DataFrame:
        frame = unified.dropna(subset=["potencia_mw"]).copy()
        frame = frame.sort_values(["item_id", "timestamp"])
        grouped = frame.groupby("item_id")["potencia_mw"]
        for lag in self.LAGS:
            frame[f"lag{lag}"] = grouped.shift(lag)
        for column in self.METEOROLOGY:
            frame[f"__scaled_{column}"] = frame.groupby("item_id")[column].transform(
                lambda values: (values - values.mean()) / (values.std() + 1e-8)
            )
        timestamp = pd.to_datetime(frame["timestamp"])
        frame["hour_of_day"] = timestamp.dt.hour
        frame["day_of_week"] = timestamp.dt.dayofweek
        frame["day_of_month"] = timestamp.dt.day
        frame["day_of_year"] = timestamp.dt.dayofyear
        frame = frame.merge(static, on="item_id", how="left")
        missing = set(feature_names) - set(frame.columns)
        if missing:
            raise ValueError(f"SHAP input lacks features: {sorted(missing)}")
        return frame[feature_names].dropna()

    def run(
        self, predictor: Any, unified: pd.DataFrame, static: pd.DataFrame,
        output_dir: str | Path, sample_size: int = 10_000,
        random_state: int = 42,
    ) -> dict[str, Any]:
        import shap

        root = Path(output_dir)
        root.mkdir(parents=True, exist_ok=True)
        cache = root / "shap_results.pkl"
        if cache.is_file():
            with cache.open("rb") as stream:
                return pickle.load(stream)
        booster = self.load_booster(predictor)
        features = list(booster.feature_name())
        matrix = self.build_features(unified, static, features)
        sample = matrix.sample(n=min(sample_size, len(matrix)), random_state=random_state)
        values = shap.TreeExplainer(booster).shap_values(sample)
        indexes = [
            index for index, name in enumerate(features)
            if name in {f"__scaled_{v}" for v in self.METEOROLOGY}
        ]
        if not indexes:
            raise ValueError("No meteorological features found in SHAP booster")
        result = {
            "shap_values": values,
            "X_sample": sample,
            "feature_names": features,
            "meteorological_indices": indexes,
        }
        temporary = cache.with_suffix(".pkl.tmp")
        with temporary.open("wb") as stream:
            pickle.dump(result, stream)
        temporary.replace(cache)
        return result
