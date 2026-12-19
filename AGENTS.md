# Fusion360Laser

This repository contains Python scripts for Autodesk Fusion. Phoebe is the chickadee nest box and the first model in the repository.

## Repository layout

- `Phoebe/Phoebe.py` is the Fusion entry point. Fusion calls `run(context)`. Keep the script and `Phoebe.manifest` together in the `Phoebe` folder.
- `src/geometry/primitives.py` contains geometry helpers. Phoebe loads this file relative to its script path. Review that path before moving either file.
- `Phoebe.md` records design intent and build notes. Check the script for the dimensions used by the current generated model.

## Model changes

- Give each new model its own Fusion script folder, entry point, and manifest. Keep species-specific dimensions and HO scale dimensions in their respective models.
- Keep fabrication dimensions explicit in millimeters and name dimensions with a `_mm` suffix. Convert to centimeters where Fusion's Design API expects raw length values. Convert real-world dimensions to model scale explicitly for HO scale work.
- Reuse existing geometry helpers when their assumptions fit. Keep model-specific behavior with its model and extract shared code when multiple models need it.
- Preserve the existing Phoebe geometry and fabrication dimensions during repository maintenance. Keep separately manufactured parts identifiable as components.

## Run and verify

- In Fusion, open **Scripts and Add-Ins** and add the repository's `Phoebe` folder as an existing script. Use that checkout for both editing and running.
- Run on a new or disposable Fusion Design. Phoebe removes root occurrences with matching component names before rebuilding.
- Check Python syntax locally. Verify geometry changes in Fusion by running the script and inspecting the affected components, dimensions, and clearances. For an export change, open the result in the intended tool and verify dimensions and units.
- Report which checks ran. If Fusion is unavailable, provide the specific in-app checks still needed.
