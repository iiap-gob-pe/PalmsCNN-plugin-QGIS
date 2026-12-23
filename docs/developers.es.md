# Documentación para desarrolladores de PalmsCNN { #palmscnn-developer-documentation }

Este documento describe la arquitectura interna, las responsabilidades de los módulos, el flujo de datos y las convenciones del complemento PalmsCNN para QGIS. Está dirigido a quienes deseen comprender, mantener o ampliar el código.

---

## Tabla de contenidos { #table-of-contents }

1. [Arquitectura del complemento](#plugin-architecture)
2. [Estructura de directorios](#directory-structure)
3. [Referencia de módulos](#module-reference)
   - [Capa de interfaz gráfica (GUI)](#gui-layer)
   - [Auxiliares de la interfaz gráfica](#gui-helpers)
   - [Capa de procesamiento](#processing-layer)
   - [Algoritmos principales (palmeras_algo)](#core-algorithms-palmeras_algo)
   - [Posprocesamiento en QGIS (palmerasqgis_algo)](#qgis-post-processing-palmerasqgis_algo)
4. [Flujo de ejecución](#execution-flow)
5. [Entorno virtual aislado](#isolated-virtual-environment)
6. [Modelos entrenados (ONNX)](#trained-models-onnx)
7. [Detalles del flujo de procesamiento](#processing-pipeline-details)
   - [Segmentación semántica](#semantic-segmentation)
   - [Segmentación de instancias](#instance-segmentation)
   - [Posprocesamiento y vectorización](#post-processing-and-vectorization)
8. [Dependencias](#dependencies)
9. [Codificación de clases y especies](#class-and-species-encoding)
10. [Agregar o actualizar modelos](#adding-or-updating-models)
11. [Limitaciones conocidas](#known-limitations)

---

## Arquitectura del complemento { #plugin-architecture }

<p align="center">
  <img src="images/architecture.svg" alt="Arquitectura del complemento PalmsCNN" width="850"/>
</p>

El complemento está organizado en cuatro capas:

| Capa | Responsabilidad |
|-------|---------------|
| **GUI** | Integración con QGIS: barra de herramientas, menú, ciclo de vida del complemento |
| **Auxiliares de la GUI** | Diálogo de dependencias, gestor del entorno virtual, descargador de modelos |
| **Procesamiento** | Proveedor del marco de Procesos de QGIS (Processing Framework) y orquestador del algoritmo |
| **Algoritmos principales** | Inferencia de aprendizaje automático (se ejecuta dentro del venv aislado) y vectorización basada en QGIS |

Una decisión clave de la arquitectura es que la inferencia de aprendizaje automático se ejecuta en un **subproceso de Python aislado** (venv), para evitar conflictos de dependencias entre las bibliotecas del complemento (scikit-image, ONNX Runtime) y el entorno de Python integrado en QGIS.

---

## Estructura de directorios { #directory-structure }

```
PalmsCNN-plugin-QGIS/
├── __init__.py                          # Punto de entrada del complemento (classFactory)
├── deteccion_de_palmeras.py             # Clase principal del complemento (interfaz, barra de herramientas, menú)
├── deteccion_de_palmeras_provider.py    # Proveedor de Procesos de QGIS
├── deteccion_de_palmeras_algorithm.py   # Orquestador del algoritmo de Procesos
├── _env_core.py                         # Gestor del venv + descargador de modelos
├── palmeras_dependency.py               # Diálogo de dependencias (modal)
├── metadata.txt                         # Metadatos del complemento de QGIS
├── requirements.txt                     # Nombres de las dependencias; las versiones probadas están en requirements/
├── logo.png                             # Ícono del complemento
├── palmeras_algo/                       # Módulos principales de ML (se ejecutan dentro del venv)
│   ├── __init__.py
│   ├── palmeras_deteccion.py            # Orquestador de ML + diagnóstico de la imagen
│   ├── apply_model.py                   # Segmentación semántica (DeepLabv3)
│   └── apply_model_dwt.py              # Segmentación de instancias (DWT)
├── palmerasqgis_algo/                   # Módulos de posprocesamiento en QGIS
│   ├── palmeras_qgis_count.py           # Poligonización + centroides + CSV de atributos
│   └── palmeras_qgis_clas.py            # Áreas de clasificación + reporte resumen
├── trained_models/                      # Ubicación del venv + archivos de modelos ONNX
│   └── model_manifest.txt
├── help/                                # Ayuda breve incluida dentro del complemento
│   └── index_en.html, index_es.html
├── docs/                                # Este manual (MkDocs), publicado en GitHub Pages
│   ├── *.md                             # Un archivo por página; developers.md es este archivo
│   └── images/                          # Capturas de pantalla y figuras elaboradas a partir de example/
├── mkdocs.yml                           # Navegación y tema del manual
├── example/                             # Ortomosaicos de ejemplo con sus salidas
├── test/                                # Pruebas: inferencia, generación de salidas, regresión
└── scripts/                             # Empaquetado, ejecución sin interfaz gráfica, figuras del manual
```

---

## Referencia de módulos { #module-reference }

### Capa de interfaz gráfica (GUI) { #gui-layer }

#### `__init__.py` { #__init__py }

QGIS llama a `classFactory(iface)` al cargar el complemento. Esta función instancia y devuelve un objeto `DeteccionDePalmerasPlugin`.

```python
def classFactory(iface):
    from .deteccion_de_palmeras import DeteccionDePalmerasPlugin
    return DeteccionDePalmerasPlugin(iface)
```

#### `deteccion_de_palmeras.py` { #deteccion_de_palmeraspy }

**Clase:** `DeteccionDePalmerasPlugin`

Clase principal del complemento, que se encarga de:
- `initGui()` — Registra el proveedor de Procesos, crea el botón de la barra de herramientas y la entrada del menú.
- `run()` — Se invoca cuando el usuario hace clic en el botón de la barra de herramientas. Primero llama a `ensure_dependencies()` para verificar que el venv existe y luego abre el diálogo del algoritmo de Procesos mediante `processing.execAlgorithmDialog("Palmeras:Detección de Palmeras")`.
- `unload()` — Elimina el proveedor, el ícono de la barra de herramientas y la entrada del menú.

**Comportamiento clave:** El método `run()` condiciona la ejecución a la verificación de las dependencias. Si el venv no existe, se muestra un diálogo modal y el diálogo del algoritmo no se abre hasta que el entorno esté listo.

---

### Auxiliares de la interfaz gráfica { #gui-helpers }

#### `palmeras_dependency.py` { #palmeras_dependencypy }

**Clase:** `DependenciesDialog(QDialog)` — Diálogo modal que se muestra cuando falta el venv.

**Función:** `ensure_dependencies(iface) -> bool`
- Devuelve `True` de inmediato si el venv ya existe.
- En caso contrario, muestra el `DependenciesDialog` de forma modal.
- El diálogo presenta un botón "Preparar entorno" que ejecuta `EnvCore.dependency_stack_commands()` y, a continuación, `EnvCore.ensure_models()`.
- Los registros de la instalación se muestran en tiempo real mediante `QPlainTextEdit`.

#### `_env_core.py` { #_env_corepy }

**Clase:** `EnvCore` — Gestiona el entorno virtual aislado y la descarga de los modelos.

**Clase:** `_SeqRunner(QObject)` — Ejecuta una lista de comandos de consola de forma secuencial mediante `QProcess`, y emite señales de registro después de cada línea de salida.

**Métodos clave de `EnvCore`:**

| Método | Descripción |
|--------|-------------|
| `venv_exists()` | Devuelve `True` si existe el ejecutable de Python del venv |
| `find_embedded_python()` | Localiza el Python con el que se ejecuta QGIS: el incluido en Windows (p. ej., `apps/Python312/python.exe`), el del sistema en Linux, el que está dentro de `QGIS.app` en macOS (se acepta solo cuando su versión mayor.menor es la que ejecuta QGIS) |
| `dependency_stack_commands()` | Devuelve la lista de comandos para crear el venv e instalar los paquetes |
| `bridge_osgeo_commands()` | Crea un archivo `.pth` en el venv para que funcione `from osgeo import gdal` |
| `build_env()` | Devuelve el diccionario de variables de entorno para la ejecución del subproceso |
| `dll_snippet()` | Devuelve un fragmento de Python que llama a `os.add_dll_directory()` para las DLL de QGIS |
| `ensure_models(log_cb)` | Descarga los archivos de modelos ONNX y los verifica con SHA-256 |
| `make_seq_runner(parent, log_slot)` | Crea un `_SeqRunner` conectado a un widget de registro |

**Ubicación del venv:** `<plugin_dir>/trained_models/` — El venv se crea dentro del directorio `trained_models/`, no en el directorio del perfil de QGIS.

---

### Capa de procesamiento { #processing-layer }

#### `deteccion_de_palmeras_provider.py` { #deteccion_de_palmeras_providerpy }

**Clase:** `DeteccionDePalmerasProvider(QgsProcessingProvider)`

Registra el algoritmo o los algoritmos del complemento en el marco de Procesos de QGIS.

| Método | Devuelve |
|--------|---------|
| `id()` | `'Palmeras'` |
| `name()` | `'Palmeras'` |
| `loadAlgorithms()` | Agrega `DeteccionDePalmerasAlgorithm` |

#### `deteccion_de_palmeras_algorithm.py` { #deteccion_de_palmeras_algorithmpy }

**Clase:** `DeteccionDePalmerasAlgorithm(QgsProcessingAlgorithm)`

Es el orquestador principal. Define las entradas y salidas del algoritmo y coordina todo el flujo de detección.

**Entradas (parámetros):**

| Constante | Tipo | Descripción |
|----------|------|-------------|
| `INPUT_RASTER` | `QgsProcessingParameterRasterLayer` | Ortomosaico RGB (.tif) |
| `OUTPUT_RASTER` | `QgsProcessingParameterRasterDestination` | Ráster clasificado de salida |

**Salidas:**

| Constante | Tipo | Descripción |
|----------|------|-------------|
| `OUTPUT_VECTOR` | `QgsProcessingOutputVectorLayer` | Shapefile de polígonos de las copas de palmeras |
| `OUTPUT_CENTROIDES` | `QgsProcessingOutputVectorLayer` | Puntos de centroides |
| `ATRIBUTOS_CSV` | `QgsProcessingOutputFile` | CSV de la tabla de atributos |
| `REPORTE_CSV` | `QgsProcessingOutputFile` | CSV del reporte resumen |
| `NMAURITIA` | `QgsProcessingOutputNumber` | Conteo de Mauritia flexuosa |
| `NEUTERPE` | `QgsProcessingOutputNumber` | Conteo de Euterpe precatoria |
| `NOENOCARPUS` | `QgsProcessingOutputNumber` | Conteo de Oenocarpus bataua |
| `AMAURITIA` | `QgsProcessingOutputNumber` | Área de Mauritia (ha) |
| `AEUTERPE` | `QgsProcessingOutputNumber` | Área de Euterpe (ha) |
| `AOENOCARPUS` | `QgsProcessingOutputNumber` | Área de Oenocarpus (ha) |

**Flujo de trabajo de `processAlgorithm()`:**

1. Valida que el venv existe (lanza `RuntimeError` si no existe).
2. Crea un script temporal de Python que importa `palmeras_deteccion` y llama a `apply_palmeras()`.
3. Lanza un `QProcess` con el intérprete de Python del venv y las variables de entorno de `EnvCore.build_env()`.
4. Analiza la salida JSON de stdout (última línea): `{"out": [raster_path, clas_path], "counts": [mau, eut, oeno]}`.
5. Llama a `palmeras_qgis_count.apply_toolsqgis()` para generar los polígonos, los centroides y el CSV.
6. Llama a `palmeras_qgis_clas.apply_toolsqgis()` para el cálculo de áreas y el reporte resumen.
7. Registra los resultados en el panel de mensajes (feedback) de Procesos.
8. Devuelve todas las salidas en un diccionario.

---

### Algoritmos principales (`palmeras_algo`) { #core-algorithms-palmeras_algo }

Estos módulos se ejecutan **dentro del subproceso del venv aislado**. Tienen acceso a NumPy (la misma versión mayor que QGIS), SciPy, scikit-image, ONNX Runtime y GDAL (enlazado desde QGIS).

#### `palmeras_deteccion.py` { #palmeras_deteccionpy }

**Función principal:** `apply_palmeras(INPUT_RASTER, OUTPUT_RASTER) -> (out_raster, out_raster_clas, mau, eut, oeno)`

Orquesta todo el flujo de aprendizaje automático:
1. Ejecuta `diagnostic_image_analysis()` sobre la entrada.
2. Llama a `apply_model.apply_semantic_segmentation_onnx()` con DeepLabv3.
3. Llama a `apply_model_dwt.apply_instance_onnx()` con el modelo DWT.
4. Renombra los archivos de salida y devuelve las rutas y los conteos.

**Funciones auxiliares:**
- `diagnostic_image_analysis(img_path)` — Lee los metadatos del ráster y las estadísticas por banda (mínimo, máximo, media, desviación estándar, cantidad de nodata).
- `improved_preprocessing(image_data, ...)` — Normalización heredada basada en percentiles con ajuste de gamma (0.8), escalada a [-1, 1]. El complemento no la usa.
- `postprocess_mask(mask, min_region_size=30)` — Elimina objetos pequeños y huecos por clase mediante `skimage.morphology`.

#### `apply_model.py` { #apply_modelpy }

**Función principal:** `apply_semantic_segmentation_onnx(input_file_list, output_folder, model_path, window_radius, internal_window_radius, make_tif, scaling) -> name_saved`

Ejecuta el modelo de segmentación semántica DeepLabv3:
1. Carga la imagen con `load_and_preprocess_tiff_improved()`.
2. Escala cada banda a [0, 1] con `scale_to_unit()` (dividida entre 255, o entre el máximo de la banda por encima de 8 bits; valor por defecto `scaling='unit'`). `scale_image_mean_std()` y `normalize_image_improved()`, basada en percentiles, siguen disponibles pero no se usan.
3. Crea una grilla de ventana deslizante: `window_radius=256`, `internal_window_radius=192` (75%).
4. Para cada columna, agrupa en un lote todas las ventanas de las filas y ejecuta la inferencia ONNX.
5. Toma el `argmax` de la salida del modelo para obtener las predicciones de clase.
6. Aplica `postprocess_segmentation_mask()` para eliminar el ruido.
7. Guarda la salida georreferenciada con `save_tiff_mask()`.

**Parámetros de la ventana deslizante:**
- Ventana completa: 512x512 píxeles (radio 256)
- Ventana interna (de salida): 384x384 píxeles (radio 192)
- Traslape: 128 píxeles a cada lado

**Valores de píxel de la salida:** `0` = fondo, `1` = _Mauritia_, `2` = _Euterpe_, `3` = _Oenocarpus_.

#### `apply_model_dwt.py` { #apply_model_dwtpy }

**Función principal:** `apply_instance_onnx(feature_file_list, mask, roi, output_folder, model_path2, window_radius, internal_window_radius, make_tif, make_png) -> (name_saved_final, mau, eut, oeno)`

Ejecuta el modelo DWT de segmentación de instancias:
1. Carga la imagen RGB original y la máscara de segmentación semántica.
2. Convierte las clases semánticas a códigos internos (`CLASS_TO_SS`: mauritia=-128, euterpe=-96, oenocarpus=-64).
3. Crea la entrada de 4 canales: RGB enmascarado por la segmentación + canal de la máscara semántica.
4. Ejecuta la inferencia ONNX por ventana (sin lotes).
5. Aplica `watershed_cut()` para separar las instancias mediante erosión morfológica.
6. Llama a `process_instances_raster()` para etiquetar y contar las palmeras individuales.
7. Guarda con `save_tiff_mask_final()`.

**Parámetros de la ventana deslizante:**
- Ventana completa: 700x700 píxeles (radio 350)
- Ventana interna: 525x525 píxeles (75%)

**Valores de píxel de la salida (codificación Cityscapes):** `15` = _Mauritia_, `25` = _Euterpe_, `35` = _Oenocarpus_.

**Constantes clave:**

| Constante | Mauritia | Euterpe | Oenocarpus |
|----------|----------|---------|------------|
| `CLASS_TO_SS` | -128 | -96 | -64 |
| `CLASS_TO_CITYSCAPES` | 15 | 25 | 35 |
| `THRESHOLD` | 3 | 1 | 2 |
| `MIN_SIZE` | 500 | 400 | 200 |

---

### Posprocesamiento en QGIS (`palmerasqgis_algo`) { #qgis-post-processing-palmerasqgis_algo }

Estos módulos se ejecutan en el entorno principal de Python de QGIS (no en el venv). Usan los algoritmos de Procesos de QGIS y la API principal.

#### `palmeras_qgis_count.py` { #palmeras_qgis_countpy }

**Función:** `apply_toolsqgis(OUTPUT_RASTER, name_mask_clas, mau, eut, oeno) -> (c1, c2, c3, OUTPUT_VEC, OUTPUT_CEN, ATRIBUTOS_CSV)`

Procesa el **ráster de segmentación de instancias** (valores de píxel 15/25/35):
1. Ejecuta `gdal:polygonize` para convertir el ráster en polígonos vectoriales.
2. Ejecuta `qgis:repairshapefile` para corregir las geometrías.
3. Elimina las entidades con `ID == 0` (fondo).
4. Agrega los campos de atributos: `CLASE` (int), `ESPECIE` (string), `AREA(m2)` (double), `UTM(ESTE)` (double), `UTM(NORTE)` (double).
5. Recorre las entidades, asigna el nombre de la especie según el valor de ID y calcula el área y las coordenadas del centroide.
6. Exporta los atributos a CSV.
7. Genera la capa de centroides con `native:centroids`.

#### `palmeras_qgis_clas.py` { #palmeras_qgis_claspy }

**Función:** `apply_toolsqgis(OUTPUT_RASTER, name_mask_clas, mau, eut, oeno) -> (ca1, ca2, ca3, REPORTE_CSV)`

Procesa el **ráster de clasificación** (valores de píxel 1/2/3):
1. Ejecuta `gdal:polygonize` y `qgis:repairshapefile`.
2. Elimina las entidades de fondo.
3. Calcula el área total por especie (en hectáreas).
4. Escribe el CSV del reporte resumen con las columnas: `ESPECIE`, `CANTIDAD DE INDIVIDUOS`, `AREA TOTAL(ha)`.

---

## Flujo de ejecución { #execution-flow }

```
El usuario hace clic en el botón "Detección de palmeras"
    │
    ▼
deteccion_de_palmeras.run()
    │
    ├── palmeras_dependency.ensure_dependencies()
    │   ├── ¿existe el venv? → return True
    │   └── ¿falta el venv? → mostrar DependenciesDialog (modal)
    │       ├── Botón "Preparar entorno"
    │       │   ├── EnvCore.dependency_stack_commands() → _SeqRunner
    │       │   └── EnvCore.ensure_models() → descarga + verificación SHA-256
    │       └── Botón "Cerrar" → return ok_when_closed
    │
    ▼
processing.execAlgorithmDialog("Palmeras:Detección de Palmeras")
    │
    ▼
DeteccionDePalmerasAlgorithm.processAlgorithm()
    │
    ├── [1] Crear el script temporal de Python
    ├── [2] Lanzar QProcess con el Python del venv
    │       │
    │       ▼ (dentro del subproceso del venv aislado)
    │       palmeras_deteccion.apply_palmeras()
    │       ├── diagnostic_image_analysis()
    │       ├── apply_model.apply_semantic_segmentation_onnx()
    │       │   └── DeepLabv3 ONNX → máscara de segmentación (clases 1/2/3)
    │       ├── apply_model_dwt.apply_instance_onnx()
    │       │   └── DWT ONNX → ráster de instancias (clases 15/25/35) + conteos
    │       └── devolver JSON por stdout
    │
    ├── [3] Analizar la salida JSON
    ├── [4] palmeras_qgis_count.apply_toolsqgis()
    │       └── poligonizar → atributos → centroides → CSV
    ├── [5] palmeras_qgis_clas.apply_toolsqgis()
    │       └── poligonizar → cálculo de áreas → CSV resumen
    └── [6] Devolver el diccionario de resultados
```

---

## Entorno virtual aislado { #isolated-virtual-environment }

El complemento crea un entorno virtual de Python dentro de `<plugin_dir>/trained_models/` para aislar sus dependencias de aprendizaje automático del Python de QGIS.

**Por qué es necesario el aislamiento:**
- QGIS incluye su propio Python y sus propios paquetes; instalar scikit-image u ONNX Runtime en él podría dañar otros complementos o el propio QGIS.
- GDAL se enlaza desde QGIS hacia el venv, y su módulo compilado `_gdal_array` solo se carga con la versión mayor de NumPy que incluye QGIS (QGIS 3.40 LTR: NumPy 1.26; QGIS 3.44: NumPy 2). Por ello, el instalador fija NumPy a esa versión mayor (`EnvCore.numpy_requirement()`).

**Pasos de creación del venv** (de `EnvCore.dependency_stack_commands()`):

1. `python -m venv <trained_models_dir>` — Con el Python integrado en QGIS.
2. `python -m ensurepip --upgrade --default-pip` — Inicializa pip.
3. Comprobación de la verificación SSL.
4. Con Python 3.12 (QGIS 3.40 y 3.44): `pip install --only-binary=:all: <numpy pin> -r requirements/lock-numpy<major>.txt` — las versiones exactas probadas para ese QGIS (`EnvCore.lock_file()`).
5. Con cualquier otro Python: `pip install <numpy pin> scipy>=1.11 matplotlib>=3.8 networkx>=3.0 pillow>=10 imageio lazy_loader packaging` y luego `pip install <numpy pin> scikit-image>=0.23.2 onnxruntime` (rangos de versiones, no combinaciones probadas).
6. Enlaza GDAL desde QGIS mediante la creación de un archivo `osgeo_qgis.pth` que apunta al site-packages de QGIS.

**Variables de entorno** que se definen para la ejecución del subproceso (de `EnvCore.build_env()`):
- `PATH`, al que se anteponen los directorios bin, DLLs y Qt5 de QGIS.
- `PYTHONHOME`, que se elimina (dañaría el venv).
- `PYTHONNOUSERSITE=1` (evita la interferencia del site-packages del usuario).
- `SSL_CERT_FILE` / `PIP_CERT`, que se definen si están disponibles.

---

## Modelos entrenados (ONNX) { #trained-models-onnx }

En la primera ejecución se descargan dos modelos ONNX desde GitHub Releases:

| Modelo | Nombre de archivo | Arquitectura | Tarea |
|-------|----------|-------------|------|
| Segmentación semántica | `model_deeplabv3_segmentation_v1.onnx` | DeepLabv3 | Clasificación de especies a nivel de píxel |
| Segmentación de instancias | `model_dwt_instance_segmenetation_v1.onnx` | Basada en DWT | Detección de copas individuales de palmeras |

**Verificación de integridad:** Cada modelo se verifica con las sumas de comprobación SHA-256 definidas en `_env_core.py`. Si la verificación falla, el modelo se descarga de nuevo.

**Origen de la descarga:** los archivos del [release v1.0](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/tag/v1.0) del repositorio. Cada modelo también se puede descargar directamente:

- [`model_deeplabv3_segmentation_v1.onnx`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/download/v1.0/model_deeplabv3_segmentation_v1.onnx) (8.4 MB), SHA-256 `3d384dad78b36adeb4b4b5b4b191e7c2bda5d91c9153948780c7fa0ce31ec9bd`
- [`model_dwt_instance_segmenetation_v1.onnx`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/download/v1.0/model_dwt_instance_segmenetation_v1.onnx) (152.7 MB), SHA-256 `e184b3ca942c2a0cc6117b8586342b715d161cf0beaac030122b5c5e6a676fe8`

---

## Detalles del flujo de procesamiento { #processing-pipeline-details }

### Segmentación semántica { #semantic-segmentation }

1. **Carga de la imagen** — Lee el GeoTIFF RGB con GDAL. Gestiona los valores nodata.
2. **Escalado** — Cada banda se divide entre 255 (el preprocesamiento de la versión validada en 2025). Las versiones 1.0.1-1.1.0 usaban un estiramiento por percentiles con gamma 0.8 a [-1, 1], lo que reducía la exhaustividad (recall) de *O. bataua* y *E. precatoria* con el mismo modelo.
3. **Inferencia con ventana deslizante** — Ventanas de 512x512 con un radio interno del 75% (salida de 384x384 por ventana). Las ventanas se agrupan en lotes por columna.
4. **Argmax** — Convierte la salida softmax de 4 clases en índices de clase (0=fondo, 1=_Mauritia_, 2=_Euterpe_, 3=_Oenocarpus_).
5. **Posprocesamiento** — Elimina objetos pequeños (< 20 píxeles) y huecos pequeños por clase.
6. **Guardado** — GeoTIFF georreferenciado con las etiquetas de clase.

### Segmentación de instancias { #instance-segmentation }

1. **Carga de las entradas** — Imagen RGB original + máscara de segmentación semántica del paso anterior.
2. **Preparación de la entrada del modelo** — Tensor de 4 canales: RGB enmascarado por la segmentación + canal de la clase semántica.
3. **Inferencia con ventana deslizante** — Ventanas de 700x700, procesadas individualmente (sin lotes).
4. **Corte por watershed** — Erosión morfológica con elementos estructurantes específicos de cada clase y, luego, etiquetado de componentes conexos.
5. **Procesamiento de instancias** — Elimina objetos pequeños (MIN_SIZE específico de cada clase), etiqueta las instancias únicas y cuenta por especie.
6. **Guardado** — GeoTIFF georreferenciado con la codificación de clases Cityscapes (15/25/35).

### Posprocesamiento y vectorización { #post-processing-and-vectorization }

1. **Poligonización** — `gdal:polygonize` convierte las clases del ráster en polígonos vectoriales.
2. **Reparación** — `qgis:repairshapefile` corrige las geometrías no válidas.
3. **Limpieza** — Elimina los polígonos de fondo (ID=0).
4. **Enriquecimiento** — Agrega los campos: nombre de la especie, área de la copa (m2), coordenadas UTM del centroide.
5. **Exportación** — CSV de atributos y CSV del reporte resumen.
6. **Centroides** — `native:centroids` genera la capa de puntos.

---

## Dependencias { #dependencies }

### Dependencias de ejecución (instaladas en el venv) { #runtime-dependencies-installed-in-venv }

Las versiones probadas están fijadas en `requirements/lock-numpy1.txt` (QGIS 3.40.11 LTR, Python 3.12.11) y `requirements/lock-numpy2.txt` (QGIS 3.44.14 LTR, Python 3.12.14).

| Paquete | Lock de QGIS 3.40 | Lock de QGIS 3.44 | Propósito |
|---------|----------------|----------------|---------|
| `numpy` | 1.26.4 (versión exacta de QGIS) | 2.4.6 (versión exacta de QGIS) | Operaciones con arreglos |
| `scipy` | 1.17.1 | 1.18.1 | Operaciones morfológicas |
| `scikit-image` | 0.26.0 | 0.26.0 | `morphology.label`, `remove_small_objects` |
| `onnxruntime` | 1.30.0 | 1.30.0 | Inferencia de modelos ONNX (CPU) |
| `matplotlib` | 3.11.1 | 3.11.1 | Dependencia de scikit-image |
| `networkx` | 3.6.1 | 3.6.1 | Dependencia de scikit-image |
| `pillow` | 12.3.0 | 12.3.0 | Lectura y escritura de imágenes |
| `imageio` | 2.37.4 | 2.37.4 | Lectura y escritura de imágenes |

### Dependencias proporcionadas por QGIS (enlazadas mediante .pth) { #qgis-provided-dependencies-bridged-via-pth }

| Paquete | Propósito |
|---------|---------|
| `osgeo` (GDAL/OGR) | Lectura y escritura de ráster y vector, georreferenciación |
| `PyQt5` | Marco de la interfaz gráfica, QProcess |
| QGIS Processing | `gdal:polygonize`, `qgis:repairshapefile`, `native:centroids` |

---

## Codificación de clases y especies { #class-and-species-encoding }

El complemento usa esquemas de codificación distintos en las diferentes etapas:

| Etapa | Fondo | _Mauritia flexuosa_ | _Euterpe precatoria_ | _Oenocarpus bataua_ |
|-------|-----------|-------------------|--------------------|--------------------|
| Salida de la segmentación semántica | 0 | 1 | 2 | 3 |
| Interno de DWT (`CLASS_TO_SS`) | — | -128 | -96 | -64 |
| Ráster de instancias (`CLASS_TO_CITYSCAPES`) | 0 | 15 | 25 | 35 |
| Vectorización de `palmeras_qgis_clas.py` | eliminado | 1 | 2 | 3 |
| Vectorización de `palmeras_qgis_count.py` | eliminado | 15 | 25 | 35 |

---

## Agregar o actualizar modelos { #adding-or-updating-models }

Para agregar una nueva versión de un modelo:

1. Exporte el modelo entrenado al formato ONNX.
2. Calcule la suma de comprobación SHA-256: `python -c "import hashlib; print(hashlib.sha256(open('model.onnx','rb').read()).hexdigest())"`.
3. Suba el archivo `.onnx` a un GitHub Release.
4. Actualice el diccionario `models` en `_env_core.py` → `ensure_models()`:
   ```python
   "model_key": {
       "filename": "model_name.onnx",
       "url": "https://github.com/.../releases/download/vX.Y/model_name.onnx",
       "sha256": "<computed_hash>",
       "compressed": False,  # True if uploading as .zip
   }
   ```
5. Actualice las referencias a las rutas de los modelos en `palmeras_deteccion.py` si cambiaron los nombres de archivo.

---

## Limitaciones conocidas { #known-limitations }

- **Soporte de GPU** — ONNX Runtime está configurado solo con `CPUExecutionProvider`. La aceleración por GPU **requeriría instalar** `onnxruntime-gpu` y CUDA.
- **Uso de memoria** — Por defecto, la segmentación semántica mantiene en memoria el ráster normalizado (alrededor de 1.3 GB para 6500 x 6500 px). "Optimizar el uso de memoria" lo procesa, en cambio, por franjas.
- **Resolución** — La resolución de entrada admitida es de 1-5 cm/píxel; los modelos se entrenaron con mosaicos volados a 60-150 m, de unos 1 a 5 cm/píxel. Fuera de ese rango, la ejecución emite una advertencia.
- **SRC** — Las áreas y las coordenadas de los centroides se calculan en las unidades del SRC del ráster, sin reproyección. El algoritmo rechaza los rásteres sin SRC, con un SRC geográfico o con un SRC que no esté en metros.
- **Posprocesamiento basado en píxeles** — El tamaño mínimo de copa y la separación entre copas se definen en metros y se convierten con el tamaño de píxel. Los núcleos de erosión por especie (`EROSION`) y `CORE_EROSION_PX` siguen en píxeles y se ajustaron a unos 4.5 cm/píxel.
- **Especies** — La validación por puntos refleja un compromiso conservador y de alta precisión entre las especies (la exhaustividad (recall) es de 0.78–0.89 para Mauritia flexuosa, de 0.42–0.61 para Oenocarpus bataua y de 0.06–0.24 para Euterpe precatoria; el F1 por copa es de 0.87–0.95, 0.42–0.81 y 0.30–0.67; los conteos de las dos últimas son valores mínimos). Vea [Exactitud y limitaciones](limitations.md)
- **Plataformas** — Probado en Windows 10 y 11 con QGIS 3.40 y 3.44, y en Ubuntu 24.04 con QGIS 3.44.14 en el contenedor `qgis/qgis` (sin pantalla). Probado en macOS 26.6 (Apple Silicon) con QGIS 3.44.16. En macOS, el Python que está dentro de `QGIS.app` está firmado con el hardened runtime y puede no cargar bibliotecas firmadas por terceros, por lo que `EnvCore` lo copia al entorno, agrega la carpeta `Frameworks` de QGIS como rpath (`install_name_tool`) y firma la copia ad hoc (`codesign`); además conserva `PYTHONHOME`, que ese Python necesita para encontrar su biblioteca estándar. No se han probado las Mac con procesador Intel.
- **Inferencia en un solo hilo** — ONNX Runtime está configurado en el modo de ejecución `ORT_SEQUENTIAL`. La inferencia con varios hilos podría mejorar el rendimiento.
- **Falta `__init__.py`** — El directorio `palmerasqgis_algo/` no tiene `__init__.py`; se importa como un paquete de espacio de nombres (namespace package).

## Pruebas { #tests }

Las pruebas cubren las dos mitades del flujo de trabajo y su totalidad:

| Módulo | Qué comprueba | Requiere |
|---|---|---|
| `test/test_inference.py` → `test/inference_cases.py` | Inferencia principal (`palmeras_algo`): escalado de la imagen, ventana deslizante, fusión (blending), franjas del modo de poca memoria, el modo de poca memoria frente al normal, regla de NoData, separación de copas, conteos y los dos rásteres escritos en disco. | El entorno aislado. Ni modelos ni imágenes. |
| `test/test_output_generation.py` | Generación de salidas (`palmerasqgis_algo`): polígonos, centroides, tabla de atributos, reporte resumen, áreas y coordenadas; y las comprobaciones del SRC, las bandas y el tamaño de píxel del ráster de entrada. | Solo QGIS. |
| `test/test_memory_plan.py` | La comprobación de memoria previa a la ejecución (`memory_budget`): el paso al modo de poca memoria cuando el ráster entero no cabe, y la parada con el motivo cuando no cabe ni una franja o el parche de palmeras más grande, o cuando la carpeta de salida no tiene espacio. | Nada: la memoria libre se simula. |
| `test/test_init.py` | Los campos obligatorios de `metadata.txt` y el archivo `LICENSE`. | Solo QGIS. |
| `test/regression/test_pipeline_regression.py` | El algoritmo de Procesos completo sobre ortomosaicos reales, comparado con las salidas esperadas almacenadas. | El entorno aislado y los modelos. Usa los tres recortes de `example/`. |

Ejecútelas todas desde la carpeta del complemento con el Python de QGIS:

```bat
cd <plugin_dir>
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" -m unittest discover -s test -t . -v
```

**Inferencia.** Los modelos se ejecutan en el entorno aislado, por lo que `test_inference.py` inicia el Python de ese entorno, con las variables que prepara `EnvCore`, y ejecuta en él `inference_cases.py`, de la misma forma en que el algoritmo ejecuta los modelos. Los rásteres son sintéticos y se construyen en tiempo de ejecución (`test/synthetic.py`): ortomosaicos UTM a 4 cm/píxel con copas de posición, tamaño y especie conocidos. La mayoría de los casos reemplaza las dos sesiones ONNX por sustitutos con las mismas entradas y salidas, de modo que los rásteres y los conteos esperados se conocen con exactitud y las pruebas no necesitan ni los 160 MB de modelos ni imágenes. Otros tres casos cargan los modelos ONNX publicados, comprueban sus entradas y salidas y hacen una ejecución completa; se omiten cuando los modelos no están instalados. La prueba se omite cuando el entorno no existe.

**Entorno de las pruebas.** El entorno y los modelos se buscan en `trained_models/` de la carpeta del complemento. `PALMS_ENV_DIR` dirige a `EnvCore`, y con ello al algoritmo, a las pruebas y a `scripts/run_headless.py`, hacia un entorno creado en otro lugar, por ejemplo por una copia instalada del complemento; `PALMS_MODELS_DIR` hace lo mismo para los modelos y toma por defecto el valor de `PALMS_ENV_DIR`:

```bat
set PALMS_ENV_DIR=<installed_plugin_dir>\trained_models
```

**Generación de salidas.** `test_output_generation.py` construye los dos rásteres que escribirían los modelos, con copas conocidas, y ejecuta las mismas funciones que llama el algoritmo. Incluye una copa cuyas dos mitades se tocan solo en una esquina, que debe ser un polígono, una fila y un centroide.

**Regresión con imágenes reales.** `test/regression/test_pipeline_regression.py` ejecuta el algoritmo de Procesos de principio a fin y comprueba los conteos, las áreas, los totales de píxeles de los rásteres y que el reporte coincida con la tabla de atributos. Tiene un caso por ejemplo, que se omiten si faltan el entorno y los modelos:

- `ExampleRegressionTest` usa `example/loreto/orthomosaic.tif`, que está en el repositorio, y lo compara con `expected_example_loreto.json` (22, 2 y 6 copas). El recorte es un GeoTIFF con compresión JPEG, por lo que las tolerancias admiten las pequeñas diferencias entre compilaciones de GDAL.
- `MadreDeDiosRegressionTest` y `UcayaliRegressionTest` hacen lo mismo sobre `example/madre_de_dios` (12, 3 y 3 copas) y `example/ucayali` (4, 2 y 5 copas). `scripts/verify_examples.py` hace la misma comparación desde la línea de comandos, contra las salidas guardadas en `example/`.

```bat
cd <plugin_dir>
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" -m unittest -v test.regression.test_pipeline_regression
```
