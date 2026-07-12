# Thermal Synthetic CAD Data Generator

A FreeCAD-based synthetic data-generation pipeline that programmatically creates random 3D B-Rep solids, injects geometric features and exports machine-readable labels for downstream machine-learning experiments.

## Project purpose

Real labelled CAD datasets can be difficult to obtain at scale. This repository explores an automated approach for producing synthetic parts together with metadata describing the features inserted into each model.

## Key capabilities

- Generate random 3D solid geometry
- Add configurable geometric features, including:
  - Blind holes
  - Through holes
  - Fillets
  - Chamfers
- Export CAD geometry as STEP files
- Export corresponding feature labels as JSON
- Support repeatable generation through random seeds
- Run through FreeCAD without requiring manual modelling of each part

## Outputs

Each generated sample is intended to include:

- A `.step` file containing the CAD geometry
- A `.json` file describing the injected geometric features and labels

This paired structure can support experiments in CAD feature recognition, geometric classification and other supervised-learning workflows.

## Technology

- FreeCAD
- Python
- B-Rep solid modelling
- STEP format
- JSON metadata

## Repository structure

```text
Thermal_Synthetic_Data/
├── random_feature_Script.py   # Synthetic geometry and feature generation
├── run_generate.FCMacro       # FreeCAD execution macro
└── README.md                  # Project documentation
```

## Requirements

- A working FreeCAD installation
- FreeCAD's bundled Python environment
- File-system permissions for the configured output directory

Because FreeCAD modules are normally provided by the FreeCAD installation, running the script in a standard standalone Python environment may not work without additional configuration.

## Running the generator

1. Clone or download the repository.
2. Review the script configuration, including output paths, sample counts and random-seed settings.
3. Open `run_generate.FCMacro` in FreeCAD or execute it through the FreeCAD command-line environment supported by your installation.
4. Inspect the generated STEP and JSON files in the configured output directory.

## Validation recommendations

Before using the generated data for modelling:

- Confirm that each STEP file opens successfully.
- Check that every geometry file has a matching JSON label file.
- Review the distribution of feature types and sizes.
- Detect and exclude invalid or self-intersecting geometry.
- Use fixed seeds when reproducibility is required.

## Limitations

- Synthetic shapes may not represent the full complexity of real engineering parts.
- Very small features can fail because of geometric tolerances or invalid topology.
- Dataset usefulness depends on realistic generation rules and balanced feature distributions.
- Labels describe generated features and should still be quality-checked before model training.

## Author

Ashutosh Chandra
