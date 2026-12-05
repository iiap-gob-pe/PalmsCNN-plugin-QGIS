import os
from qgis.core import (QgsRasterLayer, QgsVectorLayer, QgsVectorDataProvider,
                       QgsField)
from qgis import processing
from qgis.PyQt.QtCore import QVariant


SPECIES_NAMES = {1: 'Mauritia flexuosa', 2: 'Euterpe precatoria', 3: 'Oenocarpus bataua'}

FIELD_NAMES = ['ID', 'CLASE', 'ESPECIE', 'ÁREA(m2)', 'UTM(ESTE)', 'UTM(NORTE)']


def base_path(raster_path):
    """La ruta sin extension. split('.') cortaba en el primer punto de la ruta,
    asi que una carpeta como 'vuelo_v1.2' perdia todo lo que venia detras."""
    return os.path.splitext(raster_path)[0]


def polygonize(raster_path, output_vec, code_to_class):
    """Pasa un raster de clases a poligonos con CLASE, ESPECIE, area y centroide.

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

    if caps & QgsVectorDataProvider.Capability.AddAttributes:
        provider.addAttributes([QgsField('CLASE', QVariant.Int),
                                QgsField('ESPECIE', QVariant.String),
                                QgsField('ÁREA(m2)', QVariant.Double),
                                QgsField('UTM(ESTE)', QVariant.Double),
                                QgsField('UTM(NORTE)', QVariant.Double)])
        vlayer.updateFields()

    idx = {name: vlayer.fields().indexOf(name) for name in FIELD_NAMES}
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
                              idx['CLASE']: clase,
                              idx['ESPECIE']: SPECIES_NAMES[clase],
                              idx['ÁREA(m2)']: area,
                              idx['UTM(ESTE)']: centro.x(),
                              idx['UTM(NORTE)']: centro.y()}
    if cambios and caps & QgsVectorDataProvider.Capability.ChangeAttributeValues:
        provider.changeAttributeValues(cambios)
    if reparadas and caps & QgsVectorDataProvider.Capability.ChangeGeometries:
        provider.changeGeometryValues(reparadas)

    del vlayer
    return vec, counts, areas
