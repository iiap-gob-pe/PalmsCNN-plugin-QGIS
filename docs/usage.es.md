# Entrada, parámetros y salidas { #input-parameters-and-outputs }

!!! note
    La interfaz y los mensajes del complemento siguen el idioma de QGIS: español cuando QGIS está en español, inglés en cualquier otro idioma. Esta página cita la interfaz en español; la versión en inglés del manual cita la interfaz en inglés.

## Ráster de entrada { #input-raster }

Un ortomosaico RGB (`.tif`) adquirido con una RPA.

| Propiedad | Requisito | Si no se cumple |
|---|---|---|
| Bandas | 3 o más; las tres primeras se leen como rojo, verde y azul | La ejecución se detiene |
| Sistema de referencia de coordenadas | Proyectado, en metros: la zona UTM del vuelo | La ejecución se detiene |
| Tamaño de píxel | 1 a 5 cm. Los modelos se entrenaron a unos 4 cm | La ejecución continúa con una advertencia |
| Valores | 8 bits (0 a 255). Un ráster con valores mayores se divide entre su propio máximo | |

- **El complemento no reproyecta.** Las áreas de las copas y las coordenadas se calculan en las unidades del ráster, por lo que un ráster sin SRC o en grados se rechaza en lugar de producir números que parecen metros y no lo son. Reproyéctelo primero con **Raster > Projections > Warp (Reproject)**.
- **NoData:** los píxeles iguales al valor NoData de la banda 1, y los píxeles cuya primera banda es 0, quedan sin clasificar.
- **Bordes:** los 64 px exteriores del ráster quedan fuera del núcleo de todas las ventanas y permanecen vacíos. Una copa cortada por el borde del ráster se conserva solo con su parte visible.

## Parámetros { #parameters }

![El diálogo del algoritmo](images/ui_algorithm.png)

| Parámetro | Valor predeterminado | Qué hace |
|---|---|---|
| **Ráster de entrada** | | El ortomosaico |
| **Radio de ventana** (avanzado) | 256 | La mitad del lado de la ventana deslizante, en píxeles: ventanas de 512 px, el tamaño con el que se entrenó el modelo |
| **Radio interno de ventana** (avanzado) | 192 | La mitad del lado de la parte de cada ventana que se conserva: 384 px, de modo que las ventanas vecinas se traslapan 128 px. 0 significa automático, 75 % del radio de la ventana |
| **Optimizar el uso de memoria** (avanzado) | desactivado | Procesa el ráster por franjas en lugar de mantenerlo completo en memoria. Úselo para un ortomosaico grande. El resultado es el mismo |
| **Carpeta de salida** | | Donde se escriben todas las salidas, con nombres fijos |

El ráster nunca entra completo a los modelos: se lee en ventanas traslapadas, y las predicciones de las ventanas traslapadas se combinan según su puntaje, de modo que no aparecen costuras entre ellas. Antes de que se ejecute cualquier modelo, el registro informa el número de ventanas y la memoria que necesita cada lote, y advierte si es probable que sea demasiada.

Deje los parámetros de ventana en sus valores predeterminados, a menos que tenga un motivo para cambiarlos.

## Salidas { #outputs }

Todas se escriben en la carpeta de salida. Los rásteres y las capas vectoriales también se agregan al mapa.

| Archivo | Contenido |
|---|---|
| `detected_coverage.tif` | Cobertura por especie. Byte, NoData 0. 0 fondo, 1 *M. flexuosa*, 2 *E. precatoria*, 3 *O. bataua* |
| `detected_individuals.tif` | Copas individuales. Float32, NoData 0. 15 *M. flexuosa*, 25 *E. precatoria*, 35 *O. bataua*. Cada grupo conectado de píxeles es una copa |
| `detected_individuals_polygons.shp` | Un polígono por copa |
| `detected_individuals_centroids.shp` | Un punto por copa, con los mismos atributos |
| `detected_individuals_attributes.csv` | La tabla de atributos de las copas |
| `detected_individuals_report.csv` | Resumen por especie, con una fila TOTAL |
| `detected_coverage_polygons.shp` | La cobertura como polígonos, uno por cada parche de una especie |

| Cobertura | Copas | Polígonos y centroides |
|---|---|---|
| ![Cobertura](images/examples/madre_de_dios_coverage.jpg) | ![Copas](images/examples/madre_de_dios_individuals.jpg) | ![Polígonos](images/examples/madre_de_dios_polygons.jpg) |

!!! note "Colores en QGIS"
    Los colores de las figuras se añadieron para esta página. El complemento escribe `detected_coverage.tif` y `detected_individuals.tif` como rásteres de una banda sin estilo, por lo que QGIS los muestra en escala de grises. Para colorearlos, abra **Propiedades de la capa → Simbología**, elija **Paleta/Valores únicos** y pulse **Clasificar**: los valores son 1, 2 y 3 en el ráster de cobertura y 15, 25 y 35 en el de copas (*M. flexuosa*, *E. precatoria* y *O. bataua*).

### Atributos de las copas { #crown-attributes }

En `detected_individuals_polygons.shp`, `detected_individuals_centroids.shp` y `detected_individuals_attributes.csv`:

| Campo | Significado |
|---|---|
| `ID` | Número secuencial de la copa |
| `CLASE` | Código de la especie: 1, 2 o 3 |
| `ESPECIE` | Nombre de la especie |
| `ÁREA(m2)` | Área de la copa en m² |
| `UTM(ESTE)`, `UTM(NORTE)` | Coordenadas del centroide, en el SRC del ráster de entrada |

```text
ID,CLASE,ESPECIE,ÁREA(m2),UTM(ESTE),UTM(NORTE)
1,2,Euterpe precatoria,6.245712748746882,487019.89081326843,9121334.448998269
2,3,Oenocarpus bataua,8.355266121201566,487061.41516609566,9121331.065904217
3,1,Mauritia flexuosa,22.373371587608744,487025.6864877343,9121328.618063688
```

### Informe resumen { #summary-report }

`detected_individuals_report.csv` tiene una fila por especie y un total:

```text
ESPECIE,CANTIDAD DE INDIVIDUOS,AREA TOTAL(ha)
Mauritia flexuosa,22,0.09081414302273015
Euterpe precatoria,2,0.0016802446900719588
Oenocarpus bataua,6,0.010006030861155158
TOTAL,30,0.10250041857395727
```

- `CANTIDAD DE INDIVIDUOS` es el número de polígonos de copa, por lo que el informe siempre coincide con la tabla de atributos.
- `AREA TOTAL(ha)` es el área de los polígonos de cobertura, en hectáreas.

### Cómo interpretar las áreas { #reading-the-areas }

Las dos áreas miden cosas distintas:

- El **área de copa** (`ÁREA(m2)`) es el área de cada copa tal como la delimita el segundo modelo. Las copas que se tocan se separan por su punto más angosto y después no se hace crecer nada, por lo que es menor que la huella completa del dosel de la palmera.
- El **área de cobertura** (en el informe) proviene de la capa de cobertura. Es la medida más confiable de cuánto terreno cubre una especie, sobre todo en rodales densos.

Los conteos y las áreas por especie también se devuelven como salidas del algoritmo, de modo que pueden encadenarse en un modelo de Procesos.

## Ejecución sin la ventana de QGIS { #running-without-the-qgis-window }

El mismo algoritmo puede ejecutarse desde la línea de comandos, para trabajo por lotes o en un servidor:

```bat
"C:\Program Files\QGIS 3.44.14\bin\python-qgis-ltr.bat" scripts\run_headless.py orthomosaic.tif output_folder
```

Vea [Pruebas y reproducibilidad](reproducibility.md#running-without-the-qgis-window).
