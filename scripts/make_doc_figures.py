#!/usr/bin/env python3
# coding=utf-8
"""Draws the figures of the manual from the example/ folder.

For each site it writes, in docs/images/examples/:

    <site>_input.jpg        the orthomosaic
    <site>_coverage.jpg     detected_coverage.tif over the orthomosaic
    <site>_individuals.jpg  detected_individuals.tif over the orthomosaic
    <site>_polygons.jpg     crown polygons and centroids over the orthomosaic
    <site>_preview.jpg      input, coverage and crowns side by side

Run it with the Python of QGIS (it needs GDAL, numpy and Pillow):

    python-qgis-ltr.bat scripts/make_doc_figures.py
"""

import os

import numpy as np
from osgeo import gdal, ogr
from PIL import Image, ImageDraw

gdal.UseExceptions()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(ROOT, "example")
OUT = os.path.join(ROOT, "docs", "images", "examples")
SITES = ("loreto", "madre_de_dios", "ucayali")

# Orange Mauritia flexuosa, cyan Euterpe precatoria, magenta Oenocarpus bataua.
COLOUR = {1: (255, 140, 0), 2: (0, 200, 255), 3: (255, 0, 220)}
PANEL = 512      # side of a single figure, in pixels
PREVIEW = 480    # side of each of the three panels of the preview


def overlay(rgb, masks, alpha):
    out = rgb.astype(np.float32).copy()
    for cls, mask in masks.items():
        out[mask] = out[mask] * (1 - alpha) + np.array(COLOUR[cls], dtype=np.float32) * alpha
    return Image.fromarray(out.astype(np.uint8))


def draw_crowns(image, shp, gt):
    """Outline and centroid of every crown polygon."""
    draw = ImageDraw.Draw(image)
    source = ogr.Open(shp)
    for feature in source.GetLayer(0):
        geom = feature.GetGeometryRef()
        colour = COLOUR[feature.GetField("CLASE")]
        if geom.GetGeometryName() == "MULTIPOLYGON":
            polygons = [geom.GetGeometryRef(i) for i in range(geom.GetGeometryCount())]
        else:
            polygons = [geom]
        for polygon in polygons:
            ring = polygon.GetGeometryRef(0)
            points = [((p[0] - gt[0]) / gt[1], (p[1] - gt[3]) / gt[5]) for p in ring.GetPoints()]
            draw.line(points, fill=colour, width=4)
        centre = geom.Centroid()
        cx = (centre.GetX() - gt[0]) / gt[1]
        cy = (centre.GetY() - gt[3]) / gt[5]
        draw.ellipse([cx - 7, cy - 7, cx + 7, cy + 7], fill=(255, 255, 255), outline=(0, 0, 0))
    return image


def save(image, name, side):
    image.resize((side, side), Image.LANCZOS).save(
        os.path.join(OUT, name), quality=82, optimize=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    for site in SITES:
        folder = os.path.join(EXAMPLE, site)
        ortho = gdal.Open(os.path.join(folder, "orthomosaic.tif"))
        gt = ortho.GetGeoTransform()
        rgb = np.moveaxis(ortho.ReadAsArray(), 0, -1)[:, :, :3]
        cov = gdal.Open(os.path.join(folder, "detected_coverage.tif")).ReadAsArray()
        ind = gdal.Open(os.path.join(folder, "detected_individuals.tif")).ReadAsArray()
        shp = os.path.join(folder, "detected_individuals_polygons.shp")

        p_input = Image.fromarray(rgb)
        p_coverage = overlay(rgb, {c: cov == c for c in COLOUR}, 0.5)
        p_individuals = overlay(rgb, {1: ind == 15, 2: ind == 25, 3: ind == 35}, 0.6)
        p_polygons = draw_crowns(Image.fromarray(rgb), shp, gt)
        p_crowns = draw_crowns(
            overlay(rgb, {1: ind == 15, 2: ind == 25, 3: ind == 35}, 0.35), shp, gt)

        save(p_input, site + "_input.jpg", PANEL)
        save(p_coverage, site + "_coverage.jpg", PANEL)
        save(p_individuals, site + "_individuals.jpg", PANEL)
        save(p_polygons, site + "_polygons.jpg", PANEL)

        preview = Image.new("RGB", (PREVIEW * 3 + 20, PREVIEW), (255, 255, 255))
        for i, panel in enumerate((p_input, p_coverage, p_crowns)):
            preview.paste(panel.resize((PREVIEW, PREVIEW), Image.LANCZOS), (i * (PREVIEW + 10), 0))
        preview.save(os.path.join(OUT, site + "_preview.jpg"), quality=82, optimize=True)
        print(site, "ok")


if __name__ == "__main__":
    main()
