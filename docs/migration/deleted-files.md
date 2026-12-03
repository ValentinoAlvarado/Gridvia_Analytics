# Registro de eliminaciones de la migración

Todas las rutas de código Gridvia listadas aquí eran reexports de compatibilidad hacia Nomoyra, no una segunda implementación científica. Se elimina el namespace heredado después de verificar la naturaleza de esos wrappers.

## Paquete de compatibilidad eliminado

- `src/gridvia/__init__.py`
- `src/gridvia/core/__init__.py`
- `src/gridvia/core/cache.py`
- `src/gridvia/core/config.py`
- `src/gridvia/core/storage.py`
- `src/gridvia/data/__init__.py`
- `src/gridvia/data/sources/__init__.py`
- `src/gridvia/data/sources/base.py`
- `src/gridvia/evaluation/__init__.py`
- `src/gridvia/evaluation/metrics/__init__.py`
- `src/gridvia/evaluation/metrics/pearson.py`
- `src/gridvia/technologies/__init__.py`
- `src/gridvia/technologies/solar/__init__.py`
- `src/gridvia/technologies/solar/analysis/__init__.py`
- `src/gridvia/technologies/solar/bias_correction/__init__.py`
- `src/gridvia/technologies/solar/bias_correction/mbcn.py`
- `src/gridvia/technologies/solar/data/__init__.py`
- `src/gridvia/technologies/solar/data/cleaner.py`
- `src/gridvia/technologies/solar/data/consolidator.py`
- `src/gridvia/technologies/solar/data/validator.py`
- `src/gridvia/technologies/solar/features/__init__.py`
- `src/gridvia/technologies/solar/features/static.py`
- `src/gridvia/technologies/solar/models/__init__.py`
- `src/gridvia/technologies/solar/models/baselines.py`
- `src/gridvia/technologies/solar/models/metrics.py`
- `src/gridvia/technologies/solar/models/walkforward.py`
- `src/gridvia/technologies/solar/pipelines/__init__.py`
- `src/gridvia/technologies/solar/pipelines/forecasting.py`
- `src/gridvia/technologies/solar/sources/__init__.py`
- `src/gridvia/technologies/solar/sources/coes.py`
- `src/gridvia/technologies/solar/sources/era5.py`
- `src/gridvia/technologies/solar/sources/fichas.py`
- `src/gridvia/technologies/solar/sources/openmeteo.py`

## Implementaciones y pruebas reemplazadas

- `src/nomoyra/technologies/solar/models/walkforward.py`: sustituido por el subpaquete `models/walkforward/` con módulos `data.py`, `fitting.py`, `predictions.py` y `runner.py`. La responsabilidad no se elimina: se descompone.
- `tests/unit/test_namespace_compatibility.py`: prueba retirada porque validaba imports Gridvia. Se reemplaza por `tests/unit/test_namespace_identity.py`, que exige únicamente el namespace Nomoyra.

## Artefactos preservados/restaurados

Se restauran sin regenerarlos desde datos locales y byte-a-byte desde el árbol `master` de referencia:

- `paper/v1_energetica_2026/figures/Pearson_boxplot.jpg`
- `paper/v1_energetica_2026/figures/Pearson_heatmap.jpg`
- `reports/lazo_cerrado_clemesi.png`
- `reports/tri_vs_nmae.pdf`
- `tri_vs_nmae.csv`

No se eliminan datos, fits, checkpoints, predicciones ni salidas científicas.
