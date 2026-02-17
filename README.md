# Thermal Synthetic Data Generator

This repository contains a **synthetic CAD data generation pipeline** built using **FreeCAD (headless mode)**.  
It programmatically generates random 3D B-Rep solids and injects fine-grained geometric features such as holes, fillets, and chamfers.  
The generated parts are exported as **STEP files** along with **JSON label metadata**, making the dataset suitable for **thermal analysis, simulation, or machine learning workflows**.

---

## 📌 Key Features

- Generates random 3D solid parts
- Injects microscopic geometric features:
  - Blind and through holes
  - Fillets
  - Chamfers
- Exports:
  - `.step` CAD files
  - `.json` labels describing injected features
- Fully automated and reproducible via random seeds
- Runs in **FreeCAD headless mode** (no GUI required)

---

## 📂 Repository Structure

Thermal_Synthetic_Data/
│

├── random_feature_Script.py # Main synthetic data generator

├── run_generate.FCMacro # FreeCAD macro for execution

└── README.md # Project documentation

