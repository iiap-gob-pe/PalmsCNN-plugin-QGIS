# coding=utf-8
"""Synthetic rasters for the tests.

They are built at run time with numpy and GDAL, so the repository needs no
imagery to exercise the inference and the output-generation code. Each raster
is a UTM orthomosaic at 4 cm/pixel, the resolution the models were trained at.
"""

import numpy as np
from osgeo import gdal, osr

PIXEL_SIZE = 0.04
ORIGIN_X, ORIGIN_Y = 500000.0, 9500000.0
EPSG_UTM = 32718

BACKGROUND_RGB = (90, 90, 90)
# One flat colour per species: the stand-in semantic model classifies by colour.
CLASS_RGB = {1: (200, 40, 40), 2: (40, 200, 40), 3: (40, 40, 200)}


def write_raster(path, array, gdal_type, nodata=None, epsg=EPSG_UTM,
                 pixel_size=PIXEL_SIZE):
    """Write a (rows, cols) or (bands, rows, cols) array as a GeoTIFF."""
    data = array if array.ndim == 3 else array[np.newaxis]
    bands, rows, cols = data.shape
    dataset = gdal.GetDriverByName('GTiff').Create(path, cols, rows, bands, gdal_type)
    dataset.SetGeoTransform((ORIGIN_X, pixel_size, 0.0, ORIGIN_Y, 0.0, -pixel_size))
    if epsg:
        srs = osr.SpatialReference()
        srs.ImportFromEPSG(epsg)
        dataset.SetProjection(srs.ExportToWkt())
    for b in range(bands):
        band = dataset.GetRasterBand(b + 1)
        if nodata is not None:
            band.SetNoDataValue(nodata)
        band.WriteArray(data[b])
    dataset.FlushCache()
    dataset = None
    return path


def read_band(path, band=1):
    dataset = gdal.Open(path)
    data = dataset.GetRasterBand(band).ReadAsArray()
    dataset = None
    return data


def disc(shape, cx, cy, radius):
    rows, cols = np.ogrid[:shape[0], :shape[1]]
    return (cols - cx) ** 2 + (rows - cy) ** 2 <= radius ** 2


def paint_crowns(shape, crowns):
    """Class map (0 background, 1/2/3 species) with one disc per crown.

    crowns is a list of (class, centre x, centre y, radius) in pixels.
    """
    classes = np.zeros(shape, dtype=np.uint8)
    for cls, cx, cy, radius in crowns:
        classes[disc(shape, cx, cy, radius)] = cls
    return classes


def orthomosaic_from_classes(classes):
    """RGB image (3, rows, cols), uint8, with each class in its flat colour."""
    image = np.empty((3,) + classes.shape, dtype=np.uint8)
    for b in range(3):
        image[b] = BACKGROUND_RGB[b]
        for cls, rgb in CLASS_RGB.items():
            image[b][classes == cls] = rgb[b]
    return image
