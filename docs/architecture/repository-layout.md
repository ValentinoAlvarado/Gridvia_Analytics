# Repository architecture

## Boundaries

- core: project configuration, path resolution, shared runtime utilities, stage cache and artifact storage.
- data: source interfaces and technology-neutral data infrastructure.
- technologies/<technology>: physical equations, domain-specific preprocessing, source adapters, feature builders, models and pipelines.
- notebooks: one thin notebook per research problem; implementation stays in Python modules.
- conf: layered configuration. Base settings are overridden by technology settings and then experiment settings.
- tests: software contracts, numerical behavior, physical invariants and workflow integration.

## Technology isolation

Solar-specific terms such as GHI, PV plant metadata, COES labels and clear-sky persistence remain in the solar package. Wind, hydro and thermoelectric models must define their own state variables, physical equations, boundary conditions and data contracts. Sharing NumPy, pandas, SciPy, plotting and evaluation utilities does not imply sharing physical equations.

## Notebook contract

A research-problem notebook is an execution container, not a second implementation layer. It imports reusable modules, loads the experiment configuration, checks cached artifacts, executes only missing stages and presents outputs. Keep code cells to approximately 50 lines or fewer.

## Artifact lifecycle

1. Read immutable experiment configuration.
2. Check source files and stage manifests.
3. Reuse outputs when inputs, parameters and recorded outputs are unchanged.
4. Write new intermediate data and model checkpoints to the established local model/data directories.
5. Validate the completed result and record provenance.
6. Archive completed artifacts to external storage only after validating the archive.
7. Keep raw data, model weights and large outputs outside Git.

The Git ignore rules are anchored to repository-root artifact directories so a Python source package named models is not accidentally excluded. The solar walk-forward runner reuses `models/walkforward_v1/`, preserving the pre-refactor fit and prediction tree.
