"""Smart-persistence baseline for photovoltaic generation forecasting."""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd
import pvlib
from autogluon.timeseries import TimeSeriesDataFrame
from autogluon.timeseries.models.abstract import AbstractTimeSeriesModel


class SmartPersistenceModelV2(AbstractTimeSeriesModel):
    """Day-ahead persistence adjusted by the Ineichen clear-sky irradiance ratio.

    P_hat(t+h) = P(t_ref) * CSGHI(t+h) / CSGHI(t_ref)

    Static features must provide latitude, longitude and altitude_m.
    """

    _supports_known_covariates: bool = False
    _supports_past_covariates: bool = False
    _supports_static_features: bool = True
    _SIGMA_BASE = 0.10
    _SIGMA_GROW = 0.005
    _TZ = "America/Lima"

    def _fit(
        self,
        train_data: TimeSeriesDataFrame,
        val_data: Optional[TimeSeriesDataFrame] = None,
        time_limit: Optional[float] = None,
        **kwargs,
    ) -> None:
        static = train_data.static_features
        if static is None:
            raise ValueError(
                "SmartPersistenceModelV2 requires static_features with "
                "latitude, longitude and altitude_m"
            )

        required = {"latitude", "longitude", "altitude_m"}
        missing = required - set(static.columns)
        if missing:
            raise ValueError(f"static_features is missing columns: {sorted(missing)}")

        self.locations = {}
        for item_id, row in static.iterrows():
            altitude = row["altitude_m"] if pd.notna(row["altitude_m"]) else 0.0
            self.locations[item_id] = pvlib.location.Location(
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                tz=self._TZ,
                altitude=float(altitude),
                name=str(item_id),
            )

    def _predict(
        self,
        data: TimeSeriesDataFrame,
        known_covariates: Optional[TimeSeriesDataFrame] = None,
        **kwargs,
    ) -> TimeSeriesDataFrame:
        horizon = self.prediction_length
        quantiles = self.quantile_levels
        predictions = []

        for item_id in data.item_ids:
            series = data.loc[item_id]
            target = series[self.target].dropna()
            location = self.locations.get(item_id)
            last_time = series.index.get_level_values("timestamp")[-1]
            future_times = pd.date_range(
                start=last_time + pd.Timedelta(hours=1),
                periods=horizon,
                freq=self.freq,
            )
            point = np.zeros(horizon, dtype=float)

            for position, future_time in enumerate(future_times):
                reference_time = future_time - pd.Timedelta(hours=24)
                if reference_time in target.index:
                    reference_power = float(target.loc[reference_time])
                else:
                    history = target.loc[target.index <= reference_time]
                    reference_power = float(history.iloc[-1]) if not history.empty else 0.0

                if location is None or reference_power <= 0:
                    point[position] = max(reference_power, 0.0)
                    continue

                try:
                    reference_local = pd.Timestamp(reference_time).tz_localize(self._TZ)
                    future_local = pd.Timestamp(future_time).tz_localize(self._TZ)
                    clear_reference = location.get_clearsky(
                        pd.DatetimeIndex([reference_local]), model="ineichen"
                    )["ghi"].iloc[0]
                    clear_future = location.get_clearsky(
                        pd.DatetimeIndex([future_local]), model="ineichen"
                    )["ghi"].iloc[0]
                except Exception:
                    point[position] = max(reference_power, 0.0)
                    continue

                if clear_reference < 1.0:
                    point[position] = max(reference_power, 0.0)
                else:
                    point[position] = max(
                        reference_power * clear_future / clear_reference, 0.0
                    )

            index = pd.MultiIndex.from_product(
                [[item_id], future_times], names=["item_id", "timestamp"]
            )
            values = {
                "mean": point,
                "0.5": point,
                **{str(q): point for q in quantiles},
            }
            predictions.append(pd.DataFrame(values, index=index))

        if not predictions:
            raise ValueError("No solar time series were available for prediction")
        return TimeSeriesDataFrame(pd.concat(predictions))
