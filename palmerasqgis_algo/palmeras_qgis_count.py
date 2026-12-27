import csv
from qgis.core import QgsVectorLayer
from qgis import processing

from ._vectorize import base_path, polygonize, field_names


def apply_toolsqgis(OUTPUT_RASTER, name_mask_clas, mau, eut, oeno, language='es'):
    """Poligonos, centroides y tabla de atributos de las copas individuales.

    Los conteos que devuelve salen de los poligonos escritos, no de lo que contó el
    subproceso: asi el reporte, el CSV y la capa siempre dicen el mismo numero.
    mau, eut y oeno se conservan en la firma para que quien llama pueda compararlos.
    language da los nombres de los campos: 'es' o 'en'.
    """
    names = field_names(language)
    base = base_path(OUTPUT_RASTER)
    OUTPUT_VEC = base + '_polygons.shp'
    OUTPUT_CEN = base + '_centroids.shp'
    OUTPUT_CSV = base + '_attributes.csv'

    vec, counts, _areas = polygonize(OUTPUT_RASTER, OUTPUT_VEC, {15: 1, 25: 2, 35: 3},
                                     language)

    vlayer = QgsVectorLayer(vec, "layerpalms", "ogr")
    # utf-8-sig para que Excel lea bien la Á de ÁREA(m2).
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8-sig') as output_file:
        writer = csv.writer(output_file)
        writer.writerow(names)
        for f in vlayer.getFeatures():
            writer.writerow([f[name] for name in names])

    # Un centroide por copa, no por parte: una copa reparada por polygonize puede ser
    # un multipoligono, y con ALL_PARTS saldrian dos puntos para una sola copa.
    processing.run("native:centroids",
                   {'INPUT': vlayer,
                    'ALL_PARTS': False,
                    'OUTPUT': OUTPUT_CEN})
    del vlayer

    return counts[1], counts[2], counts[3], OUTPUT_VEC, OUTPUT_CEN, OUTPUT_CSV
