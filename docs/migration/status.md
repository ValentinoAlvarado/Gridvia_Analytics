# Estado de la reestructuración Nomoyra Analytics

## Identidad canónica

- Distribución Python: `nomoyra-analytics`.
- Namespace: `nomoyra`.
- Descubrimiento de paquetes: solo `nomoyra*`.
- `src/gridvia/`: eliminado de la rama mediante esta migración.
- Alias de almacenamiento `GRIDVIA_DRIVE_ROOT`: eliminado; usar `NOMOYRA_DRIVE_ROOT`.
- Nombre visible del repositorio GitHub: aún conserva el slug histórico `Gridvia_Analytics`; no se ha cambiado desde este flujo de cambios.

## Cambios implementados en el código

- `SolarResearchWorkflow` se mantiene como API pública, pero su adquisición, preparación y modelado pasan a mixins independientes bajo `technologies/solar/orchestration/`.
- `SolarAnalysisWorkflow` se mantiene como fachada pública; el acceso/calidad de datos, diagnósticos, explicabilidad, experimentos y figuras se separan en servicios bajo `analysis/services/`.
- La extracción de fichas técnicas se separa en normalización, parser de Excel y construcción de variables estáticas.
- El walk-forward se separa en validación/firma del dataset, gestión de fits, escritura de predicciones y orquestación diaria. El módulo monolítico anterior se retira.
- `SolarForecastScorecard` centraliza los cálculos nMAE, nRMSE, WQL, SQL y Pearson R, además de medias y medianas por modelo.
- Smart Persistence se puede reconstruir con la fórmula de persistencia de 24 horas corregida por la razón de irradiancia Ineichen, y sus timestamps se alinean a la muestra de predicción.
- Se amplían los diagnósticos MBCn para precipitación y GHI diurno.
- `COESDownloader.download_month` permite una prueba de una sola mensualidad; reutiliza un archivo existente válido y preserva uno preexistente incompleto.
- El notebook solar se conserva como un único problema científico de 91 celdas (81 código, 10 Markdown). La mayor celda de código nueva tiene 7 líneas.
- Se restauran, desde el árbol de `master`, cinco artefactos históricos que habían sido quitados de la rama: dos figuras Pearson, la figura CLEMESI de lazo cerrado, y el PDF/CSV de TRI.

## Estado por tecnología

| Tecnología | Estado actual | Alcance |
|---|---|---|
| Solar fotovoltaica | Primer dominio implementado | Ingesta, preparación, variables estáticas, limpieza PV, baseline, walk-forward, métricas y diversos análisis existen; integraciones y equivalencia end-to-end siguen pendientes |
| Eólica | No implementada | Solo existe el punto de extensión y configuración; no se afirma que existan modelos ni física eólica |
| Hidroeléctrica | No implementada | Solo existe el punto de extensión y configuración; no se afirma que existan modelos ni física hidráulica |
| Termoeléctrica | No implementada | Solo existe el punto de extensión y configuración; no se afirma que existan modelos ni balances térmicos implementados |

El núcleo común no define ni inventa variables o ecuaciones físicas para los tres dominios aún no implementados.

## Notebook y ciencia

- Fuente de migración: `master/main.ipynb`; notebook activo: `notebooks/solar/solar_generation_forecasting.ipynb`.
- Se mantienen 91 celdas en el orden original y 10 celdas Markdown.
- Todas las 81 celdas de código tienen un máximo de 10 líneas; el máximo medido al generar el archivo es 7.
- No quedan definiciones de clases/funciones, bucles, transformaciones pandas ni cálculos estadísticos inline.
- `docs/migration/notebook-cell-map.md` registra las 91 celdas por responsabilidad, servicio receptor y estado.
- La inferencia de las tres condiciones meteorológicas (celda 74) no está terminada: el análisis evalúa artefactos persistidos, pero falta el runner que vuelva a inferir con el mismo predictor.
- El flujo completo de cold-start (celdas 76–87) es parcial: existe el adaptador de inferencia, pero quedan por implementar/verificar GIS, descarga COES/ERA5, elevación, cobertura, compatibilidad de predictor y orquestación.
- No se afirma equivalencia numérica/gráfica solo por haber trasladado el código. Donde no se han comparado los datos históricos, la equivalencia queda pendiente.

## Datos, modelos, caché y almacenamiento

- En esta tarea no se ejecutaron entrenamientos, descargas masivas ni llamadas a proveedores.
- Los datos originales, predictores, checkpoints, Parquet de predicciones y resultados científicos no se eliminaron ni se sobrescribieron.
- El walk-forward nuevo preserva directorios de fit y predicción no reconocidos o desactualizados; detiene el proceso con error explicativo en vez de borrarlos.
- El walk-forward no carga ni adopta predictores o Parquet preexistentes sin un manifiesto de procedencia Nomoyra válido. Los conserva byte-for-byte y falla explícitamente para revisión; no los declara actuales por inspeccionar solo sus nombres o columnas.
- El cache de artefactos existente usa ruta, tamaño, modificación y parámetros; no equivale a un hash criptográfico de todo el contenido de cada archivo.
- Google Drive no se considera conectado ni probado. El almacenamiento externo sigue requiriendo una ruta local `NOMOYRA_DRIVE_ROOT`.
- La rama remota no tiene directorios `.egg-info` versionados. Los metadatos instalados en el entorno local no se han inspeccionado ni eliminado, porque este flujo no tiene acceso a `.venv` en el equipo local.

## Validación CI completada en el repositorio remoto

GitHub Actions, ejecución de push **#57** y pull request **#58**, commit `ff9aaf657efe5fdc60bf2d3a578ce0ef1fb02a28`:

- Instalación editable `.[dev]`: aprobada.
- `python -m ruff check src tests`: aprobado (`All checks passed`).
- `python -m pytest`: **45 passed**.
- `python -m compileall -q src tests`: aprobado.
- Ejecuciones push y pull request: ambas concluidas con `success`.
- Entorno de CI: Python 3.13.18 en Linux.

La CI de este repositorio instala el extra `dev`, no todos los extras `solar` y `notebooks`. Por tanto, no sustituye la validación de instalación completa en el entorno local del usuario.

## Validaciones locales e integración aún pendientes

En el checkout local existente y usando su entorno virtual actual, falta ejecutar `pip install -e ".[solar,notebooks,dev]"` y comprobar los metadatos instalados. Las integraciones de COES/CDS/OSINERGMIN/Open-Meteo, el parseo de los archivos locales, la carga/reanudación de predictores y la equivalencia científica requieren datos y credenciales que no están en el árbol Git. Los resultados locales no se han simulado.

## Renombrar el repositorio GitHub

El nombre del repositorio es un ajuste externo, no un cambio de archivos. No se realizó desde esta migración. Cuando se autorice y se quiera cambiar a `Nomoyra-Analytics`:

1. Abrir el repositorio en GitHub → **Settings** → **General** → **Repository name**.
2. Cambiarlo a `Nomoyra-Analytics` y confirmar.
3. En el checkout local existente, actualizar solo el remote:
   ```powershell
   git remote set-url origin https://github.com/ValentinoAlvarado/Nomoyra-Analytics.git
   git remote -v
   ```
4. Revisar enlaces, badges, integraciones y el PR. No crear un clon adicional.

## Actualización y validación local

Usa la carpeta de trabajo ya existente, sin clonar ni crear otro entorno:

```powershell
git switch refactor/software-multitechnology
git pull --ff-only origin refactor/software-multitechnology
.\.venv\Scripts\Activate.ps1
python -m pip list | findstr /I "gridvia nomoyra"
python -m pip install -e ".[solar,notebooks,dev]"
python -m ruff check src tests
python -m pytest -v
python -m compileall -q src tests
python -c "import importlib.util; print('nomoyra:', importlib.util.find_spec('nomoyra')); print('gridvia:', importlib.util.find_spec('gridvia'))"
```

Resultado esperado en el último comando: `nomoyra` resuelve y `gridvia` devuelve `None`. Si `pip list` muestra una distribución antigua Gridvia, inspecciónala con `python -m pip show <nombre>` y elimina solo esa distribución; no desinstales Nomoyra ni borres manualmente archivos dentro de `.venv`.
