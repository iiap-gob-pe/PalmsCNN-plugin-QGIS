# Inicio rápido { #quick-start }

En esta página se ejecuta el complemento con un ortomosaico de muestra y se comprueba el resultado. Sirve también como prueba de una instalación nueva: si obtiene los números que se indican abajo, el complemento, el entorno y los modelos funcionan.

Necesita el complemento instalado y el entorno preparado: vea [Instalación](installation.md).

## 1. Obtener los datos de muestra { #1-get-the-sample-data }

Descargue la carpeta [`example/loreto`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/tree/main/example/loreto) del repositorio, o el repositorio completo como ZIP (**Code > Download ZIP** en GitHub). Necesita `orthomosaic.tif`: un recorte de 1536 x 1536 px (51 m de lado) de un ortomosaico de Loreto, a 3.35 cm/píxel, en EPSG:32718.

## 2. Cargar el ortomosaico { #2-load-the-orthomosaic }

Arrastre `orthomosaic.tif` a QGIS, o use **Layer > Add Layer > Add Raster Layer**.

![El ortomosaico de muestra](images/examples/loreto_input.jpg){ width="420" }

## 3. Abrir el algoritmo { #3-open-the-algorithm }

Haga clic en el ícono de palmera de la barra de herramientas, o abra **Processing > Toolbox** y haga doble clic en **PalmsCNN - Palm Tree Detection RPAs**.

![El diálogo del algoritmo](images/ui_algorithm.png)

## 4. Definir los parámetros { #4-set-the-parameters }

1. **Ráster de entrada:** elija `orthomosaic`.
2. **Carpeta de salida:** haga clic en **…** y elija una carpeta vacía. Todas las salidas se escriben allí.
3. Deje los demás parámetros como están.

## 5. Ejecutar { #5-run }

Haga clic en **Run**. La pestaña **Log** muestra el avance de cada etapa y, al final, el resumen:

```text
RESULTADOS DE LA DETECCIÓN DE PALMERAS
Mauritia flexuosa: 22 individuos, área: 0.0908 ha
Euterpe precatoria: 2 individuos, área: 0.0017 ha
Oenocarpus bataua: 6 individuos, área: 0.0100 ha
TOTAL DETECTADO: 30 palmeras
```

Una instalación correcta informa **22 *Mauritia flexuosa*, 2 *Euterpe precatoria* y 6 *Oenocarpus bataua***. El recorte está almacenado como un GeoTIFF con compresión JPEG, que otra compilación de GDAL puede decodificar con pequeñas diferencias, por lo que una copa más o una menos en una especie sigue siendo un resultado correcto.

## 6. Revisar los resultados { #6-look-at-the-results }

Las capas se agregan al mapa cuando termina la ejecución:

| Cobertura por especie | Copas individuales | Polígonos y centroides |
|---|---|---|
| ![Cobertura](images/examples/loreto_coverage.jpg) | ![Copas](images/examples/loreto_individuals.jpg) | ![Polígonos](images/examples/loreto_polygons.jpg) |
| `detected_coverage.tif` | `detected_individuals.tif` | `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` |

Abra `detected_individuals_report.csv` en la carpeta de salida para ver los conteos y las hectáreas por especie, y compare sus archivos con los de `example/loreto`.

!!! tip
    En `detected_individuals.tif` todas las copas de una especie tienen el mismo valor, de modo que, pintadas de un solo color, las copas vecinas se ven unidas. Use la capa de polígonos para verlas separadas.

## Siguientes pasos { #next }

- Qué significa cada salida y cada campo: [Entrada, parámetros y salidas](usage.md).
- Qué necesitan sus propias imágenes: [Ráster de entrada](usage.md#input-raster).
- Los otros dos sitios de muestra: [Ejemplos](examples.md).
