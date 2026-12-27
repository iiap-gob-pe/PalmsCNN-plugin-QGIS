import csv

from ._vectorize import base_path, polygonize, SPECIES_NAMES, REPORT_HEADER

# Decimals of the areas in hectares: 0.0001 ha is 1 m2.
AREA_DECIMALS = 4


def apply_toolsqgis(OUTPUT_RASTER, name_mask_clas, c1, c2, c3, language='es'):
    """Poligonos de cobertura y reporte resumen por especie.

    c1, c2 y c3 son los conteos de copas individuales (de palmeras_qgis_count). El
    area total sale de los poligonos de COBERTURA, no de la suma de las copas: el
    raster de individuos guarda cada copa al tamano que da el mapa de profundidad,
    menor que su huella real, y en rodales densos la cobertura es la medida fiable.
    """
    OUTPUT_VEC = base_path(name_mask_clas) + '_polygons.shp'
    OUTPUT_REPORT = base_path(OUTPUT_RASTER) + '_report.csv'

    _vec, _counts, areas = polygonize(name_mask_clas, OUTPUT_VEC, {1: 1, 2: 2, 3: 3},
                                      language)
    ha = {clase: round(areas[clase] / 10000.0, AREA_DECIMALS) for clase in areas}
    total_ha = round(sum(areas[clase] for clase in (1, 2, 3)) / 10000.0, AREA_DECIMALS)
    counts = {1: c1, 2: c2, 3: c3}

    with open(OUTPUT_REPORT, 'w', newline='', encoding='utf-8-sig') as output_file:
        writer = csv.writer(output_file)
        writer.writerow(REPORT_HEADER.get(language, REPORT_HEADER['es']))
        for clase in (1, 2, 3):
            writer.writerow([SPECIES_NAMES[clase], counts[clase], ha[clase]])
        writer.writerow(['TOTAL', c1 + c2 + c3, total_ha])

    return ha[1], ha[2], ha[3], OUTPUT_REPORT
