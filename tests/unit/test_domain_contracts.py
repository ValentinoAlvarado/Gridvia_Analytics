import pandas as pd
import pytest

from nomoyra.core.contracts import ForecastModel, SourceAdapter
from nomoyra.core.domain import (
    EnergyAsset,
    ExperimentSpec,
    GeoLocation,
    TechnologyCode,
    VariableRole,
    VariableSpec,
)
from nomoyra.core.registry import (
    ModelRegistry,
    SourceRegistry,
    TechnologyRegistry,
)
from nomoyra.technologies.solar import SolarPVModule


class DummyForecast(ForecastModel):
    def fit(self, train, assets, **kwargs):
        self.fitted = True

    def predict(self, history, horizon, known_future=None):
        return history.tail(horizon)


class DummySource(SourceAdapter[str, pd.DataFrame]):
    source_id = "fixture"

    def fetch(self, request):
        return pd.DataFrame({"request": [request]})

    def cache_key(self, request):
        return f"fixture:{request}"


def test_solar_experiment_declares_physical_target_and_variables():
    spec = SolarPVModule().create_experiment_spec({
        "experiment_id": "solar_day_ahead",
        "timezone": "America/Lima",
        "frequency": "1h",
    })
    assert spec.target.name == "potencia_mw"
    assert spec.target.unit == "MW"
    assert {item.name for item in spec.covariates} == {
        "ghi", "t_air", "hr", "wind_speed", "pressure", "precip_mm"
    }
    assert {item.name for item in spec.static_variables} == {
        "latitude", "longitude", "altitude_m"
    }


def test_solar_module_rejects_non_solar_asset():
    asset = EnergyAsset(
        asset_id="wind-001", technology=TechnologyCode.WIND,
        name="Wind farm", nominal_capacity_mw=30,
        location=GeoLocation(-12.0, -77.0),
    )
    with pytest.raises(ValueError, match="Non-solar"):
        SolarPVModule().validate_assets([asset])


def test_domain_rejects_bad_coordinates_capacity_and_target_role():
    with pytest.raises(ValueError, match="latitude"):
        GeoLocation(95, -77)
    with pytest.raises(ValueError, match="positive"):
        EnergyAsset(
            "pv-001", TechnologyCode.SOLAR_PV, "PV", 0, GeoLocation(-12, -77)
        )
    with pytest.raises(ValueError, match="role=TARGET"):
        ExperimentSpec(
            "bad", TechnologyCode.SOLAR_PV, "forecast",
            VariableSpec("ghi", "W/m2", VariableRole.OBSERVED, "GHI", "radiation"),
            (),
        )


def test_model_registry_enforces_one_model_instance_per_id():
    registry = ModelRegistry()
    model = DummyForecast()
    registry.register("chronos2", model)
    assert registry.get("chronos2") is model
    with pytest.raises(ValueError, match="Duplicate"):
        registry.register("chronos2", DummyForecast())


def test_source_registry_enforces_one_source_per_id():
    registry = SourceRegistry()
    source = DummySource()
    registry.register(source)
    assert registry.get("fixture") is source
    assert source.cache_key("x") == "fixture:x"
    with pytest.raises(ValueError, match="Duplicate"):
        registry.register(DummySource())


def test_technology_registry_does_not_advertise_unimplemented_physics():
    registry = TechnologyRegistry()
    registry.register(SolarPVModule())
    assert registry.available() == ("solar",)
    with pytest.raises(KeyError, match="No implementation"):
        registry.get(TechnologyCode.WIND)
