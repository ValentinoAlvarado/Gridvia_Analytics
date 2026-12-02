# Repository architecture

## Boundaries

- core: project configuration, path resolution, shared runtime utilities and artifact storage.
- data: source interfaces and technology-neutral data infrastructure.
- technologies/<technology>: physical equations, domain-specific preprocessing, source adapters, feature builders, models and pipelines.
- notebooks: thin experiment entry points; no canonical implementations.
- conf: layered configuration. Base settings are overridden by technology settings and then experiment settings.
- tests: software contracts, numerical behavior, physical invariants and workflow integration.

## Technology isolation

Solar-specific terms such as GHI, PV plant metadata, COES labels and clear-sky persistence remain in the solar package. Wind, hydro and thermoelectric models must define their own state variables, physical equations, boundary conditions and data contracts. Sharing NumPy, pandas, SciPy, plotting and evaluation utilities does not imply sharing physical equations.

## Artifact lifecycle

1. Read immutable experiment configuration.
2. Write intermediate data and model checkpoints to local storage.
3. Validate the completed result and record provenance.
4. Archive the completed experiment to the locally synchronized Google Drive folder.
5. Keep only code, configuration templates, small fixtures and documentation in Git.

The Git ignore rules are anchored to repository-root artifact directories so a Python source package named models is not accidentally excluded.
