import os
from qgis.core import (QgsRasterLayer, QgsVectorLayer, QgsVectorDataProvider,
                       QgsField)
from qgis import processing
from qgis.PyQt.QtCore import QVariant


SPECIES_NAMES = {1: 'Mauritia flexuosa', 2: 'Euterpe precatoria', 3: 'Oenocarpus bataua'}

# Names of the fields of the crowns, by language of the fields: 'es' (the default,
# the names of the published validation) or 'en'. The shapefile keeps 10 characters.
FIELDS = {
    'es': ['ID', 'CLASE', 'ESPECIE', 'ÁREA(m2)', 'UTM(ESTE)', 'UTM(NORTE)'],
    'en': ['ID', 'CLASS', 'SPECIES', 'AREA(m2)', 'UTM(EAST)', 'UTM(NORTH)'],
}
FIELD_NAMES = FIELDS['es']

# Header of the summary report, by the same language.
REPORT_HEADER = {
    'es': ['ESPECIE', 'CANTIDAD DE INDIVIDUOS', 'AREA TOTAL(ha)'],
    'en': ['SPECIES', 'NUMBER OF INDIVIDUALS', 'TOTAL AREA(ha)'],
}


def field_names(language='es'):
    """The six field names of the crowns in that language; Spanish for any other."""
    return FIELDS.get(language, FIELDS['es'])


def base_path(raster_path):
    """La ruta sin extension. split('.') cortaba en el primer punto de la ruta,
    asi que una carpeta como 'vuelo_v1.2' perdia todo lo que venia detras."""
    return os.path.splitext(raster_path)[0]


def polygonize(raster_path, output_vec, code_to_class, language='es'):
    """Pasa un raster de clases a poligonos con CLASE, ESPECIE, area y centroide.

    language da los nombres de los campos (field_names): 'es' o 'en'.

    code_to_class traduce el valor del pixel a la clase 1/2/3: en el raster de
    individuos los valores son 15/25/35, en el de cobertura ya son 1/2/3.

    La poligonizacion usa conectividad 8, la misma con la que skimage.label cuenta
    las copas en el subproceso. Con la conectividad 4 por defecto de GDAL, dos
    pixeles de una misma copa que solo se tocan en diagonal salian como dos
    poligonos, y el numero de filas del CSV no cuadraba con el conteo.

    Devuelve (ruta, conteo por clase, area por clase en unidades del CRS al cuadrado).
    """
    res = processing.run("gdal:polygonize", {
        'INPUT': QgsRasterLayer(raster_path),
        'BAND': 1,
        'FIELD': 'ID',
        'EIGHT_CONNECTEDNESS': True,
        'OUTPUT': output_vec})
    vec = processing.run("qgis:repairshapefile",
                         {'INPUT': res['OUTPUT'], 'OUTPUT': res['OUTPUT']})['OUTPUT']

    vlayer = QgsVectorLayer(vec, "layerpalms", "ogr")
    provider = vlayer.dataProvider()
    caps = provider.capabilities()

    if caps & QgsVectorDataProvider.Capability.DeleteFeatures:
        fondo = [f.id() for f in vlayer.getFeatures() if f['ID'] not in code_to_class]
        if fondo:
            provider.deleteFeatures(fondo)

    _id, f_class, f_species, f_area, f_east, f_north = field_names(language)
    if caps & QgsVectorDataProvider.Capability.AddAttributes:
        provider.addAttributes([QgsField(f_class, QVariant.Int),
                                QgsField(f_species, QVariant.String),
                                QgsField(f_area, QVariant.Double),
                                QgsField(f_east, QVariant.Double),
                                QgsField(f_north, QVariant.Double)])
        vlayer.updateFields()

    idx = {name: vlayer.fields().indexOf(name) for name in field_names(language)}
    counts = {1: 0, 2: 0, 3: 0}
    areas = {1: 0.0, 2: 0.0, 3: 0.0}
    cambios = {}
    reparadas = {}
    # Se recorre con getFeatures(): antes era getFeature(i) para i en 0..n-1, y tras
    # borrar los poligonos de fondo los ids ya no son consecutivos, de modo que parte
    # de las copas se quedaba sin especie, area ni coordenadas.
    for numero, feat in enumerate(vlayer.getFeatures(), start=1):
        clase = code_to_class[feat['ID']]
        geom = feat.geometry()
        if not geom.isGeosValid():
            # Con conectividad 8, una copa cuyas dos mitades solo se tocan en una
            # esquina sale como un anillo que pasa dos veces por ese vertice: una
            # geometria invalida, y native:centroids aborta al encontrarla. makeValid
            # la deja como un multipoligono de dos partes, que sigue siendo UNA copa.
            valida = geom.makeValid()
            if not valida.isEmpty() and valida.type() == geom.type():
                geom = valida
                reparadas[feat.id()] = valida
        area = geom.area()
        centro = geom.centroid().asPoint()
        counts[clase] += 1
        areas[clase] += area
        cambios[feat.id()] = {idx['ID']: numero,
                              idx[f_class]: clase,
                              idx[f_species]: SPECIES_NAMES[clase],
                              idx[f_area]: area,
                              idx[f_east]: centro.x(),
                              idx[f_north]: centro.y()}
    if cambios and caps & QgsVectorDataProvider.Capability.ChangeAttributeValues:
        provider.changeAttributeValues(cambios)
    if reparadas and caps & QgsVectorDataProvider.Capability.ChangeGeometries:
        provider.changeGeometryValues(reparadas)

    del vlayer
    return vec, counts, areas
