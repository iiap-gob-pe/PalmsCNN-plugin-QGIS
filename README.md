# 🌴 PalmsCNN: Palm Tree Detection RPAs (QGIS Plugin)

[![QGIS](https://img.shields.io/badge/QGIS-3.40%2B-green.svg)](https://qgis.org)
[![License: GPL v2+](https://img.shields.io/badge/license-GPL%20v2%2B-blue.svg)](./LICENSE)
[![Download](https://img.shields.io/badge/download-QGIS%20Plugin%20Repository-brightgreen.svg)](https://plugins.qgis.org/plugins/deteccion_de_palmeras/)

**Download the plugin:** https://plugins.qgis.org/plugins/deteccion_de_palmeras/ (plugin id `deteccion_de_palmeras`)

**PalmsCNN - Palm Tree Detection RPAs** is a QGIS plugin that applies **Deep Learning models** to automatically detect three ecologically and economically important Amazonian palm species:
**aguaje/buriti** (*Mauritia flexuosa*), **huasai/acai** (*Euterpe precatoria*), and **ungurahui/patawa** (*Oenocarpus bataua*)

More information about the models can be found in Tagle et al., 2025, [*Nature Communications*](https://www.nature.com/articles/s41467-025-58358-5).

This plugin was developed within the framework of the projects *“Supervisiones Optimizadas”* and *“New approaches to understand the state of biodiversity and contribute to social well-being: studying the distribution and degradation of Mauritia flexuosa in the Amazon”*, through the collaboration of **OSINFOR**, **IIAP**, **SERNANP**, the **University of Leeds**, the **University of Brescia**, and **Wageningen University**. And with financial support from **Newton Fund**, **FONDECYT**, **WWF**, **GIZ**, and **USAID**.

---

## 🧠 Overview

PalmsCNN runs two **Convolutional Neural Networks (CNNs)** exported to the **ONNX** format on RGB orthomosaics captured by drones (RPAs). The first segments the canopy into species classes; the second separates that coverage into individual crowns.

---

## 🌴 Target Palm Species

| Scientific name | Common name (Spanish / Portuguese) |
|------------------|-------------|
| *Mauritia flexuosa* | aguaje/ buriti |
| *Euterpe precatoria* | huasai/ acai |
| *Oenocarpus bataua* | ungurahui/ patawa |

---

## 🏗️ Plugin Architecture

<p align="center">
  <img src="help/images/architecture.svg" alt="PalmsCNN Plugin Architecture" width="850"/>
</p>

---

## ⚙️ Key Features

- Automatic palm detection from **RPAs RGB imagery** (no multispectral data required, nor canopy heights, only simple RGB images).
- CNN models in **ONNX** format, run on CPU with ONNX Runtime.
- Full integration with the **QGIS Processing Toolbox**.
- Georeferenced output layers (raster and vector) and CSV reports.
- Automatic setup of a Python **virtual environment (venv)** with tested dependency versions.

---

## 🖥️ Requirements

| | Minimum supported | Tested |
|---|---|---|
| QGIS | 3.40 | 3.40.0, 3.40.11 LTR, 3.44.14 LTR |
| Python | 3.12 (bundled with QGIS) | 3.12.11, 3.12.14 |
| Operating system | Windows 64-bit | Windows 11 Home 64-bit (build 26200); Windows 10 Pro 64-bit (build 19045) |
| Hardware | Any x86-64 CPU; no GPU needed. RAM depends on the raster size (see *Optimise memory use*) | Intel Core i9-13980HX, 16 GB RAM; Intel Xeon E5-1620 v4, 128 GB RAM. CPU only |
| Internet | Needed once, to install the libraries and download the models | |

- **GPU:** inference uses ONNX Runtime's `CPUExecutionProvider`. A GPU, if present, is not used.
- **Linux and macOS:** the code has Linux/macOS paths for the virtual environment, but these platforms have not been validated. Use them as experimental.
- Dependency versions used in testing are pinned in [`requirements/lock-numpy1.txt`](requirements/lock-numpy1.txt) (QGIS 3.40) and [`requirements/lock-numpy2.txt`](requirements/lock-numpy2.txt) (QGIS 3.44). The installer uses them automatically when QGIS ships Python 3.12.

---

## 🧩 Inputs and Outputs

**Inputs**

- **Input raster** — RGB orthomosaic (`.tif`, 3 bands) acquired with an RPA.
  - **CRS:** projected, in metres: the UTM zone of the flight. A raster with no CRS, a geographic CRS (degrees) or a CRS not in metres stops the run with a message; reproject it first with *Raster > Projections > Warp*. The plugin does not reproject.
  - **Resolution:** 1 to 5 cm/pixel. The models were trained at about 4 cm/pixel; outside that range the run warns.
  - **NoData:** pixels equal to the NoData value of band 1, and pixels whose first band is 0, are left unclassified.
- **Output folder** — every output is written there with fixed names, so a run is always complete.
- **Window radius / internal window radius** (advanced) — size of the sliding windows, in pixels. Defaults: 256 / 192 (512 px windows, 384 px kept, 128 px overlap). Predictions of overlapping windows are combined by score, so no seams appear between windows. The outer 64 px of the raster fall outside every window core and stay empty.
- **Optimise memory use** (advanced) — processes the raster in strips for large orthomosaics. Same result.

**Outputs**

| File | Content |
|---|---|
| `detected_coverage.tif` | Species coverage. Byte, NoData 0. 0 background, 1 *M. flexuosa*, 2 *E. precatoria*, 3 *O. bataua* |
| `detected_individuals.tif` | Individual crowns. Float32, NoData 0. 15 *M. flexuosa*, 25 *E. precatoria*, 35 *O. bataua*; each connected group of pixels is one crown |
| `detected_individuals_polygons.shp` | One polygon per crown |
| `detected_individuals_centroids.shp` | One point per crown, same attributes |
| `detected_individuals_attributes.csv` | The crown attribute table |
| `detected_individuals_report.csv` | Summary per species, with a TOTAL row |
| `detected_coverage_polygons.shp` | Coverage as polygons, one per patch of a species |

Crown attributes (`_polygons.shp`, `_centroids.shp`, `_attributes.csv`):

| Field | Meaning |
|---|---|
| `ID` | Sequential crown number |
| `CLASE` | Species code: 1, 2 or 3 |
| `ESPECIE` | Species name |
| `ÁREA(m2)` | Crown area in m² |
| `UTM(ESTE)`, `UTM(NORTE)` | Centroid coordinates in the CRS of the input raster (UTM) |

Summary report (`_report.csv`): `ESPECIE`, `CANTIDAD DE INDIVIDUOS` (number of crown polygons), `AREA TOTAL(ha)` (area of the coverage polygons, in hectares).

- The counts are the number of crown polygons, so the report always matches the attribute table.
- The crown area is the area of the individual crown as the model delineates it, which is smaller than the full canopy footprint. The total area in the report comes from the coverage layer, which is the more reliable measure of cover in dense stands.
- A crown cut by the raster edge is kept with its visible part only.

---

## ⚠️ Limitations

Point-based validation of v1.2.0 on three orthomosaics (Madre de Dios, Loreto, Ucayali; about 1 900 points per site) gave:

| Species | Precision | Recall |
|---|---|---|
| *Mauritia flexuosa* | 0.98–1.00 | 0.82–0.89 |
| *Oenocarpus bataua* | 0.95–0.97 | 0.43–0.63 |
| *Euterpe precatoria* | 0.75–1.00 | 0.07–0.29 |

- *Mauritia flexuosa* detection is suitable for operational counts.
- *Oenocarpus bataua* and especially *Euterpe precatoria* are under-detected: what is detected is usually correct, but many crowns are missed. Treat those counts as **minimum values** and calibrate them with field data before using them in an inventory.
- Versions 1.0.1 to 1.1.0 preprocessed the imagery differently from the validated version and detected fewer *O. bataua* and *E. precatoria*; use v1.2.0 or later.
- The post-processing was tuned at about 4.5 cm/pixel. Results at other resolutions within the supported range are less tested.

---

## 📦 Installation

### 🔹 From the QGIS Plugin Repository (end users)
1. In QGIS: `Plugins → Manage and Install Plugins`, search for **PalmsCNN** and click **Install Plugin**.
2. The first time the plugin is used, the **PalmsCNN plugin dependencies** dialog opens: click **Prepare environment**. It creates the virtual environment, installs the libraries and downloads the two ONNX models (verified by SHA-256), with a log of every step. This is needed only once.
3. Run the algorithm from the **Processing Toolbox**.

### 🔹 From ZIP (offline distribution)
`Plugins → Manage and Install Plugins → Install from ZIP` and select `deteccion_de_palmeras-<version>.zip`. Then step 2 above.

### 🔹 From source (developers)
```bash
git clone https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS.git
cd PalmsCNN-plugin-QGIS
python scripts/package_plugin.py    # writes dist/deteccion_de_palmeras-<version>.zip
```
Developer documentation: [help/DEVELOPER.md](help/DEVELOPER.md).

---

## ✅ Verify your installation

1. Download the reference orthomosaic `test3.tif` (2568 x 2493 px, 4.47 cm/pixel, EPSG:32718, 1.3 ha) from the archived release (see *Reproducibility*). Its SHA-256 is `ddfa98a88b0532c3cce5ec346d5012d805df5ce8edf34f6fdf262dba44a0eedc`.
2. Run the algorithm on it with the default parameters.
3. A correct installation reports **55 *Mauritia flexuosa*** crowns, 0 *Euterpe precatoria*, 0 *Oenocarpus bataua*, and 0.20 ha of *Mauritia* cover, and `detected_individuals_attributes.csv` has 55 rows. The full expected outputs are in [`test/regression/expected_test3.json`](test/regression/expected_test3.json).

The same check runs automatically as a regression test. The repository tests also cover the core inference and the output-generation workflow on synthetic rasters, with no imagery or model download needed: see *Tests* in [help/DEVELOPER.md](help/DEVELOPER.md).

---

## 🖼️ Examples

The [`example/`](example/) folder holds three small crops of the validation orthomosaics (Loreto, Madre de Dios, Ucayali) with every output the plugin writes for them: the two rasters, the vector layers and the tables. They can be used to try the plugin without your own imagery.

![Example: orthomosaic, coverage and individual crowns](example/loreto/preview.jpg)

---

## 🔁 Reproducibility

- **Version:** the release reviewed for publication is tagged in this repository and archived with a DOI (see *How to Cite*).
- **Models** (release [`v1.0`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/tag/v1.0), listed in [`trained_models/model_manifest.txt`](trained_models/model_manifest.txt)):

| File | SHA-256 |
|---|---|
| `model_deeplabv3_segmentation_v1.onnx` | `3d384dad78b36adeb4b4b5b4b191e7c2bda5d91c9153948780c7fa0ce31ec9bd` |
| `model_dwt_instance_segmenetation_v1.onnx` | `e184b3ca942c2a0cc6117b8586342b715d161cf0beaac030122b5c5e6a676fe8` |

- **Dependencies:** `requirements/lock-numpy1.txt` and `requirements/lock-numpy2.txt`.

---

## ✅ User Manual
Please download the user manual by clicking the provided [link](help/ManualdeUsuarioV5_ONNX.pdf).

---

## 🌍 Credits

Co-developed by **IIAP**, **OSINFOR**, **SERNANP**, **University of Brescia**, **Wageningen University** and **University of Leeds** within the framework of the projects *“Supervisiones Optimizadas”* and *“New approaches to understand the state of biodiversity and contribute to social well-being.”*

Funding provided by **Newton Fund**, **Embajada Britanica Lima**, **FONDECYT PERU**, **WWF - Russel E. Train Education for Nature Programme (EFN)**, **GIZ**, and **USAID**.

Maintained by the **Instituto de Investigaciones de la Amazonía Peruana (IIAP)**
*Laboratorio de Inteligencia Artificial* - Programa BOSQUES
Iquitos, Peru

---

## 🧾 License

This project is distributed under the [GNU General Public License v2.0 or later](./LICENSE).

> © 2025 Instituto de Investigaciones de la Amazonía Peruana (IIAP).

The `test/` folder is not part of the distributed plugin.

---

## 🔗 References

* Palacios, S. (2020). Aguaje QGIS plugin: Tool for detecting Mauritia flexuosa (Aguaje) palms in raster aerial images (Master’s thesis). University of Brescia, Italy.
* Tagle Casapia, X., Cardenas-Vigo, R., Marcos, D. et al. (2025) *Effective integration of drone technology for mapping and managing palm species in the Peruvian Amazon*. **Nature Communications**. [https://doi.org/10.1038/s41467-025-58358-5](https://doi.org/10.1038/s41467-025-58358-5)
* QGIS Documentation — [https://docs.qgis.org](https://docs.qgis.org)
* ONNX Runtime — [https://onnxruntime.ai](https://onnxruntime.ai)
* IIAP — [https://www.iiap.gob.pe](https://www.iiap.gob.pe)

---

## 📚 How to Cite

If you use the QGIS plugin **PalmsCNN - Palm Tree Detection RPAs**, please cite the software release (see [`CITATION.cff`](CITATION.cff)) and:

> Palacios, S., Tagle, X, Falen, L., Di Liberto, S., Minhuey. A., Torres, S., Baker, T., Fernandez, E., Allcahuaman, E., Campos, L., Adami, N., Signoroni, A. Cárdenas, R. (in review). *Detección de Palmeras RPAs: Stakeholder-driven development of a Deep Learning-based QGIS plugin for identifying key palm trees in tropical forests*. SoftwareX.
> Available at: [https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS)
> Contact: [rcardenasv@iiap.gob.pe](mailto:rcardenasv@iiap.gob.pe)

If you use the model **PalmsCNN**, please cite:
>Tagle Casapia, X., Cardenas-Vigo, R., Marcos, D. et al. (2025) *Effective integration of drone technology for mapping and managing palm species in the Peruvian Amazon*. **Nature Communications**. [https://doi.org/10.1038/s41467-025-58358-5](https://doi.org/10.1038/s41467-025-58358-5)
