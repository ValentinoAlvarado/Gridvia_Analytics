# Repository architecture

## Boundaries

- core: project configuration, path resolution, shared runtime utilities, stage cache and artifact storage.
- data: source interfaces and technology-neutral data infrastructure.
- technologies/<technology>: physical equations, domain-specific preprocessing, source adapters, feature builders, models and pipelines.
- notebooks: one notebook per research problem; it coordinates modules and retains the complete scientific workflow.
- conf: layered configuration. Base settings are overridden by technology settings and then experiment settings.
- tests: software contracts, numerical behavior, physical invariants and workflow integration.

## Technology isolation

Solar-specific terms such as GHI, PV plant metadata, COES labels and clear-sky persistence remain in the solar package. Wind, hydro and thermoelectric models must define their own state variables, physical equations, boundary conditions and data contracts. Sharing NumPy, pandas, SciPy, plotting and evaluation utilities does not imply sharing physical equations.

## Notebook contract

A research-problem notebook is an execution container, not a second implementation layer. Its cells should load experiment configuration, check cached artifacts, call reusable modules and present results. Keep code cells to approximately 50 lines or fewer where practical. The solar notebook currently retains all 91 original cells (81 code, 10 Markdown); 32 code cells exceed 50 lines and remain migration candidates. Preserve each cell until its module replacement is validated against the original result.

## Artifact lifecycle

1. Read immutable experiment configuration.
2. Check source files and stage manifests.
3. Reuse outputs when inputs, parameters and recorded outputs are unchanged.
4. Write new intermediate data and model checkpoints to the established local data/model directories.
5. Validate the completed result and record provenance.
6. Archive completed artifacts to external storage only after validating the archive.
7. Keep raw data, model weights and large outputs outside Git.

The Git ignore rules are anchored to repository-root artifact directories so a Python source package named models is not accidentally excluded. The solar walk-forward runner is configured to use `models/walkforward_v1/`; verify compatibility with existing fit folders before executing it.
