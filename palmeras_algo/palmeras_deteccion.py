##### Script to detect 3 palm species using Deeplabv3 with ONNX ####

### Import libraries needed
import numpy as np
import os
from osgeo import gdal
import inspect
import shutil
import warnings
from scipy import ndimage
from scipy.ndimage import binary_erosion
from skimage import morphology

from . import apply_model
from . import apply_model_dwt
from . import strips
try:
    from ..palms_lang import t as _t
except (ImportError, ValueError):  # run loose, in the isolated environment
    import sys as _sys
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _root not in _sys.path:
        _sys.path.insert(0, _root)
    from palms_lang import t as _t

# Suppress warnings
warnings.filterwarnings('ignore')

# GDAL exceptions
gdal.UseExceptions()

# Configure paths
cmd_folder = os.path.split(inspect.getfile(inspect.currentframe()))[0]
# The models are looked for in trained_models/ of the plugin. PALMS_MODELS_DIR (or
# PALMS_ENV_DIR) points to another folder: see EnvCore.models_dir().
pluginPath = os.path.abspath(
    os.environ.get("PALMS_MODELS_DIR") or os.environ.get("PALMS_ENV_DIR")
    or os.path.join(os.path.dirname(__file__), os.pardir, "trained_models")
)

# NUEVO: Función de diagnóstico de imagen
def diagnostic_image_analysis(img_path):
    """Análisis detallado de la imagen para diagnóstico"""
    dataset = gdal.Open(img_path)
    if not dataset:
        return None, None
    
    info = {
        'size': (dataset.RasterXSize, dataset.RasterYSize),
        'bands': dataset.RasterCount,
        'data_type': gdal.GetDataTypeName(dataset.GetRasterBand(1).DataType),
        'projection': dataset.GetProjection()[:50] + "..." if dataset.GetProjection() else "None"
    }
    
    # Analizar estadísticas por banda
    band_stats = []
    width, height = dataset.RasterXSize, dataset.RasterYSize
    rows = strips.strip_rows(width)
    for i in range(1, min(4, dataset.RasterCount + 1)):
        band = dataset.GetRasterBand(i)
        nodata = band.GetNoDataValue()
        # Strip by strip: the statistics of a band used to need ten times its size.
        count, total, squares, skipped = 0, 0.0, 0.0, 0
        low, high = None, None
        for top in range(0, height, rows):
            data = band.ReadAsArray(0, top, width, min(rows, height - top))
            valid = data[data != nodata] if nodata is not None else data.ravel()
            skipped += data.size - valid.size
            if valid.size:
                values = valid.astype(np.float64)
                count += int(values.size)
                total += float(values.sum())
                squares += float((values * values).sum())
                low = float(values.min()) if low is None else min(low, float(values.min()))
                high = float(values.max()) if high is None else max(high, float(values.max()))
            del data, valid
        mean = total / count if count else 0
        stats = {
            'band': i,
            'min': low if count else 0,
            'max': high if count else 0,
            'mean': mean,
            'std': max(0.0, squares / count - mean * mean) ** 0.5 if count else 0,
            'nodata_value': nodata,
            'nodata_pixels': skipped,
            'data_range': (high - low) if count else None
        }

        band_stats.append(stats)
    
    dataset = None
    
    print(_t("=== DIAGNÓSTICO DE IMAGEN ===", "=== IMAGE DIAGNOSIS ==="))
    print(_t(f"Archivo: {os.path.basename(img_path)}",
             f"File: {os.path.basename(img_path)}"))
    print(_t(f"Tamaño: {info['size']}", f"Size: {info['size']}"))
    print(_t(f"Bandas: {info['bands']}", f"Bands: {info['bands']}"))
    print(_t(f"Tipo de datos: {info['data_type']}", f"Data type: {info['data_type']}"))
    print(_t("Estadísticas por banda:", "Statistics per band:"))
    for stats in band_stats:
        print(_t(f"  Banda {stats['band']}: min={stats['min']:.2f}, max={stats['max']:.2f}, "
              f"mean={stats['mean']:.2f}, std={stats['std']:.2f}, nodata={stats['nodata_pixels']}",
                 f"  Band {stats['band']}: min={stats['min']:.2f}, max={stats['max']:.2f}, "
                 f"mean={stats['mean']:.2f}, std={stats['std']:.2f}, nodata={stats['nodata_pixels']}"))
    
    return info, band_stats

# NUEVO: Preprocesamiento mejorado
def improved_preprocessing(image_data, original_dtype, nodata_value, scaling='normalize'):
    """
    Preprocesamiento mejorado para diferentes tipos de datos y rangos dinámicos
    """
    # Crear máscara de nodata
    nodata_mask = np.all(image_data == nodata_value, axis=2) if nodata_value is not None else np.zeros((image_data.shape[0], image_data.shape[1]), dtype=bool)
    valid_mask = ~nodata_mask
    
    # Convertir a float32 para procesamiento
    image_float = image_data.astype(np.float32)
    
    print(_t(f"Preprocesamiento: tipo_dato={original_dtype}, scaling={scaling}",
             f"Preprocessing: data_type={original_dtype}, scaling={scaling}"))
    
    if scaling == 'normalize':
        # PREPROCESAMIENTO MEJORADO BASADO EN EL RANGO DINÁMICO
        for b in range(image_float.shape[2]):
            band_data = image_float[:, :, b]
            valid_pixels = band_data[valid_mask]
            
            if len(valid_pixels) > 0:
                # Usar percentiles para evitar outliers
                p1, p99 = np.percentile(valid_pixels, [1, 99])
                
                # Si el rango es muy pequeño, usar min/max en su lugar
                if p99 - p1 < 10:  # Rango muy pequeño
                    p1, p99 = np.percentile(valid_pixels, [0.5, 99.5])
                
                print(_t(f"  Banda {b+1}: percentiles 1-99% = [{p1:.2f}, {p99:.2f}]",
                         f"   Band {b+1}: percentiles 1-99% = [{p1:.2f}, {p99:.2f}]"))
                
                # Aplicar estiramiento de contraste mejorado
                band_stretched = np.zeros_like(band_data)
                if p99 > p1:
                    # Escalar a [0, 1] usando percentiles
                    band_stretched[valid_mask] = np.clip((valid_pixels - p1) / (p99 - p1), 0, 1)
                    
                    # Mejorar contraste con ajuste gamma
                    band_stretched[valid_mask] = np.power(band_stretched[valid_mask], 0.8)
                    
                    # Escalar a [-1, 1] para el modelo
                    image_float[:, :, b] = band_stretched * 2 - 1
                else:
                    # Si no hay variación, normalizar simple
                    image_float[:, :, b] = (band_data - np.mean(valid_pixels)) / (np.std(valid_pixels) + 1e-8)
            else:
                # Si no hay píxeles válidos, mantener como está
                image_float[:, :, b] = band_data / 127.5 - 1
        
        # Restaurar valores nodata
        for b in range(image_float.shape[2]):
            image_float[nodata_mask, b] = -1
            
        print(_t(f"  Rango final: min={image_float.min():.3f}, max={image_float.max():.3f}",
                 f"   Final range: min={image_float.min():.3f}, max={image_float.max():.3f}"))
        
    elif scaling == 'mean_std':
        # Escalado mean-std tradicional
        nodata_mask_3d = np.repeat(nodata_mask[:, :, np.newaxis], image_float.shape[2], axis=2)
        valid_mask_3d = ~nodata_mask_3d
        
        for b in range(image_float.shape[2]):
            valid_pixels = image_float[:, :, b][valid_mask]
            if len(valid_pixels) > 0:
                mean_val = np.mean(valid_pixels)
                std_val = np.std(valid_pixels)
                if std_val > 0:
                    image_float[:, :, b][valid_mask] = (image_float[:, :, b][valid_mask] - mean_val) / std_val
    
    return image_float

# NUEVO: Postprocesamiento mejorado
def postprocess_mask(mask, min_region_size=30):
    """
    Postprocesamiento mejorado para eliminar ruido
    """
    try:
        cleaned_mask = mask.copy()
        
        # Procesar cada clase de palmas
        for class_id in [1, 2, 3]:
            class_mask = mask == class_id
            if np.sum(class_mask) > 0:  # Solo procesar si hay píxeles de esta clase
                # Eliminar regiones muy pequeñas
                class_mask_cleaned = morphology.remove_small_objects(class_mask, min_size=min_region_size)
                # Eliminar hoyos pequeños
                class_mask_cleaned = morphology.remove_small_holes(class_mask_cleaned, area_threshold=min_region_size)
                
                # Actualizar máscara
                cleaned_mask[class_mask & ~class_mask_cleaned] = 0
                cleaned_mask[class_mask_cleaned] = class_id
                    
        return cleaned_mask
    except ImportError:
        print(_t("ADVERTENCIA: skimage no disponible, saltando postprocesamiento",
                 "WARNING: skimage not available, skipping post-processing"))
        return mask

### Main Plugin Function ###
# Second pass over oversized crowns.
#
# In a continuous stand the first pass can leave hundreds of palms as one crown of
# thousands of square metres. A crown larger than OVERSIZED_CROWNS typical crowns of
# its species (about 100 m2 for Mauritia flexuosa) cannot be one palm, so those crowns,
# and only those, are separated again: with the cuts checked one by one, and on a copy
# of their surroundings at SECOND_PASS_PIXEL_M when the pixel is finer than
# SECOND_PASS_BELOW_M, because on finer imagery that separation splits crowns in two.
# Only those surroundings go through the instance model again, so the extra time
# follows the area of the oversized crowns and not the size of the image.
# Everything else keeps the result of the first pass.
#
# Measured on four 1 ha plots with a field census and on three orthomosaics with 598
# hand-drawn crowns. The dense plot went from 3 crowns to 188 (161 visible palms in
# the census, 188 with the partly shaded ones); the three orthomosaics have no crown
# above 52 m2 and do not change. Running everything at 4.5 cm, or everything with the
# cuts checked one by one, lowered the F1 score on the hand-drawn crowns.
OVERSIZED_CROWNS = 3.5
SECOND_PASS_BELOW_M = 0.04
SECOND_PASS_PIXEL_M = 0.045
SECOND_PASS_MIN_SIDE_PX = 700   # one window of the instance model
SECOND_PASS_MOSTLY_INSIDE = 0.5
EIGHT_CONNECTED = np.ones((3, 3), dtype=bool)


def raster_grid(path):
    """Geotransform, bounds, width and height of a raster."""
    dataset = gdal.Open(path, gdal.GA_ReadOnly)
    gt = dataset.GetGeoTransform()
    width, height = dataset.RasterXSize, dataset.RasterYSize
    bounds = (gt[0], gt[3] + height * gt[5], gt[0] + width * gt[1], gt[3])
    return gt, bounds, width, height


def oversized_crowns(individuals, pixel_size):
    """Mask of the crowns too large to be one palm, or None when there is none."""
    found = None
    for sem_class, code in apply_model_dwt.CLASS_TO_CITYSCAPES.items():
        spacing = apply_model_dwt.MIN_CROWN_SPACING_M.get(sem_class, 2.0)
        limit = OVERSIZED_CROWNS * np.pi * spacing ** 2 / pixel_size ** 2
        labels, count = ndimage.label(individuals == code, structure=EIGHT_CONNECTED,
                                      output=np.int32)
        if count == 0:
            continue
        big = np.bincount(labels.ravel(), minlength=count + 1) > limit
        big[0] = False
        if big.any():
            print(_t("Copas desmesuradas de {}: {} (más de {:.0f} m2)",
                     "Oversized crowns of {}: {} (more than {:.0f} m2)").format(
                sem_class, int(big.sum()), limit * pixel_size ** 2))
            found = big[labels] if found is None else (found | big[labels])
        del labels
    return found


def join_windows(boxes, margin, height, width):
    """Rectangles (row0, row1, col0, col1) around boxes (row0, col0, row1, col1).

    Each box gets margin pixels on every side, cut at the edge of the raster, and
    rectangles that overlap are joined, so no part of the image is processed twice.
    """
    windows = [[max(y0 - margin, 0), min(y1 + margin, height),
                max(x0 - margin, 0), min(x1 + margin, width)]
               for y0, x0, y1, x1 in boxes]
    joined = True
    while joined:
        joined = False
        for i in range(len(windows)):
            for j in range(len(windows) - 1, i, -1):
                a, b = windows[i], windows[j]
                if a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]:
                    windows[i] = [min(a[0], b[0]), max(a[1], b[1]),
                                  min(a[2], b[2]), max(a[3], b[3])]
                    del windows[j]
                    joined = True
    return [tuple(window) for window in windows]


def second_pass_windows(giant, margin):
    """Rectangles (row0, row1, col0, col1) around the oversized crowns."""
    height, width = giant.shape
    labels, _count = ndimage.label(giant, structure=EIGHT_CONNECTED, output=np.int32)
    boxes = [(rows.start, cols.start, rows.stop, cols.stop)
             for rows, cols in ndimage.find_objects(labels)]
    del labels
    return join_windows(boxes, margin, height, width)


def oversized_in_strips(first, pixel_size, scratch):
    """oversized_crowns on a raster that is not in memory.

    Takes the oversized crowns out of first and returns (raster of bytes that marks
    them, their boxes), or None when there is none.
    """
    height, width = first.shape
    giant, boxes = None, []
    for sem_class, code in apply_model_dwt.CLASS_TO_CITYSCAPES.items():
        spacing = apply_model_dwt.MIN_CROWN_SPACING_M.get(sem_class, 2.0)
        limit = OVERSIZED_CROWNS * np.pi * spacing ** 2 / pixel_size ** 2
        crowns = strips.components(lambda a, b: first[a:b] == code, height, width, 2)
        big = crowns.area > limit
        if not big.any():
            continue
        print(_t("Copas desmesuradas de {}: {} (más de {:.0f} m2)",
                 "Oversized crowns of {}: {} (more than {:.0f} m2)").format(
            sem_class, int(big.sum()), limit * pixel_size ** 2))
        if giant is None:
            giant = scratch.array(first.shape, np.uint8)
        read = lambda y0, x0, y1, x1: first[y0:y1, x0:x1] == code
        for _index, (y0, x0, y1, x1), crown in strips.each_object(crowns, read, 2, big):
            giant[y0:y1, x0:x1][crown] = 1
            first[y0:y1, x0:x1][crown] = 0
            boxes.append((y0, x0, y1, x1))
    return None if giant is None else (giant, boxes)


def paste_in_strips(first, giant, second_path, window, folder):
    """Bring in the crowns of the second pass of one window, object by object.

    The same rule as in memory: a crown comes in, whole, when it lies mostly inside
    the oversized crowns, and one pixel stays free around the crowns that were there.
    """
    r0, r1, c0, c1 = window
    rows, cols = r1 - r0, c1 - c0
    scratch = strips.Scratch(folder)
    dataset = gdal.Open(second_path, gdal.GA_ReadOnly)
    second = scratch.from_band(dataset.GetRasterBand(1), np.uint8)
    dataset = None
    incoming = scratch.array((rows, cols), np.uint8)
    for code in apply_model_dwt.CLASS_TO_CITYSCAPES.values():
        crowns = strips.components(lambda a, b: second[a:b] == code, rows, cols, 2)
        read = lambda y0, x0, y1, x1: second[y0:y1, x0:x1] == code
        for index, (y0, x0, y1, x1), crown in strips.each_object(crowns, read, 2):
            inside = int(np.count_nonzero(
                crown & (np.asarray(giant[r0 + y0:r0 + y1, c0 + x0:c0 + x1]) > 0)))
            if inside <= SECOND_PASS_MOSTLY_INSIDE * int(crowns.area[index]):
                continue
            # One more pixel on each side, without leaving the window.
            ey0, ex0 = max(y0 - 1, 0), max(x0 - 1, 0)
            ey1, ex1 = min(y1 + 1, rows), min(x1 + 1, cols)
            taken = ndimage.binary_dilation(
                np.asarray(first[r0 + ey0:r0 + ey1, c0 + ex0:c0 + ex1]) > 0,
                structure=EIGHT_CONNECTED)
            free = ~taken[y0 - ey0:y0 - ey0 + (y1 - y0), x0 - ex0:x0 - ex0 + (x1 - x0)]
            piece = incoming[y0:y1, x0:x1]
            piece[crown & free] = code
        del crowns
    # The crowns that come in are written at the end: until then, "free" is judged
    # against the crowns of the first pass only, as in memory.
    step = strips.strip_rows(cols)
    for top in range(0, rows, step):
        part = np.asarray(incoming[top:top + step])
        chosen = part > 0
        if chosen.any():
            target = first[r0 + top:r0 + top + part.shape[0], c0:c1]
            target[chosen] = part[chosen]
    del second, incoming
    scratch.close()


def refine_oversized(image_path, mask_path, result_path, output_folder, model_path,
                     window_radius, internal_window_radius, crown_dilation,
                     crown_separation, fill_holes, low_memory=False):
    """Separate again the oversized crowns of result_path, which is rewritten.

    Only the surroundings of those crowns go through the instance model again.
    Returns the crowns per species after the second pass, or None when the first pass
    left no oversized crown and nothing was done.

    With low_memory the rasters stay in files and every step works on one crown at a
    time (see strips.py); the result is the same.
    """
    gt, _bounds, width, height = raster_grid(image_path)
    pixel = abs(gt[1])
    if pixel < apply_model_dwt.MIN_PIXEL_SIZE_M or gt[2] or gt[4] or gt[5] >= 0:
        return None
    scratch = strips.Scratch(output_folder) if low_memory else None
    dataset = gdal.Open(result_path, gdal.GA_ReadOnly)
    boxes = None
    if scratch is not None:
        first = scratch.from_band(dataset.GetRasterBand(1), np.uint8)
        dataset = None
        found = oversized_in_strips(first, pixel, scratch)
        if found is None:
            del first
            scratch.close()
            return None
        giant, boxes = found
        del found
    else:
        first = dataset.GetRasterBand(1).ReadAsArray()
        dataset = None
        giant = oversized_crowns(first, pixel)
        if giant is None:
            return None

    # Half a window of the instance model around each crown: the model sees the
    # neighbouring crowns, and the border it leaves unprocessed stays outside.
    coarse = pixel < SECOND_PASS_BELOW_M
    scale = SECOND_PASS_PIXEL_M / pixel if coarse else 1.0
    margin = int(np.ceil(window_radius * scale))
    if boxes is not None:
        windows = join_windows(boxes, margin, height, width)
    else:
        windows = second_pass_windows(giant, margin)
    area = sum((r1 - r0) * (c1 - c0) for r0, r1, c0, c1 in windows)
    print(_t("Segundo pase sobre {} área(s), {:.0f} % de la imagen",
             "Second pass on {} area(s), {:.0f} % of the image").format(
        len(windows), 100.0 * area / (width * height)))

    # The oversized crowns go out and the crowns of the second pass that lie mostly
    # inside them come in, whole. One pixel is left free around the crowns that stay,
    # so that a crown that comes in does not merge with a neighbour.
    if boxes is None:
        first[giant] = 0
    folder = os.path.join(output_folder, 'second_pass')
    options = ['COMPRESS=LZW', 'BIGTIFF=IF_SAFER']
    for number, (r0, r1, c0, c1) in enumerate(windows):
        part = os.path.join(folder, str(number))
        os.makedirs(part, exist_ok=True)
        image = os.path.join(part, 'image.tif')
        mask = os.path.join(part, 'coverage.tif')
        rows, cols = r1 - r0, c1 - c0
        bounds = (gt[0] + c0 * gt[1], gt[3] + r1 * gt[5],
                  gt[0] + c1 * gt[1], gt[3] + r0 * gt[5])
        new_width, new_height = int(round(cols / scale)), int(round(rows / scale))
        if coarse and min(new_width, new_height) >= SECOND_PASS_MIN_SIDE_PX:
            gdal.Warp(image, image_path, outputBounds=bounds, width=new_width,
                      height=new_height, resampleAlg='average', creationOptions=options)
            gdal.Warp(mask, mask_path, outputBounds=bounds, width=new_width,
                      height=new_height, resampleAlg='mode', creationOptions=options)
            print(_t("Área {}: {} x {} px a {:.1f} cm, porque el píxel, {:.2f} cm, es "
                  "más fino que {:.1f} cm",
                     "Area {}: {} x {} px at {:.1f} cm, because the pixel, {:.2f} cm, is "
                  "finer than {:.1f} cm").format(number + 1, new_width, new_height,
                                                  SECOND_PASS_PIXEL_M * 100, pixel * 100,
                                                  SECOND_PASS_BELOW_M * 100))
        else:
            window = [c0, r0, cols, rows]
            gdal.Translate(image, image_path, srcWin=window, creationOptions=options)
            gdal.Translate(mask, mask_path, srcWin=window, creationOptions=options)
            print(_t("Área {}: {} x {} px a la resolución de la imagen",
                     "Area {}: {} x {} px at the resolution of the image").format(
                number + 1, cols, rows))

        name, _mau, _eut, _oeno = apply_model_dwt.apply_instance_onnx(
            [image], [mask], [], part, model_path, window_radius,
            internal_window_radius, make_tif=True, make_png=False,
            crown_dilation=crown_dilation, crown_separation=crown_separation,
            fill_holes=fill_holes, piecewise=True, low_memory=low_memory)
        if scratch is not None:
            # Nearest neighbour keeps the crown codes and the gaps between crowns.
            second_path = os.path.join(part, 'second.tif')
            gdal.Warp(second_path, os.path.join(part, name), outputBounds=bounds,
                      width=cols, height=rows, resampleAlg='near',
                      creationOptions=options)
            paste_in_strips(first, giant, second_path, (r0, r1, c0, c1), part)
            shutil.rmtree(part, ignore_errors=True)
            continue
        # Nearest neighbour keeps the crown codes and the gaps between crowns.
        warped = gdal.Warp('', os.path.join(part, name), format='MEM',
                           outputBounds=bounds, width=cols, height=rows,
                           resampleAlg='near')
        second = warped.GetRasterBand(1).ReadAsArray()
        warped = None

        target = first[r0:r1, c0:c1]
        inside_giant = giant[r0:r1, c0:c1]
        free = ~ndimage.binary_dilation(target > 0, structure=EIGHT_CONNECTED)
        for code in apply_model_dwt.CLASS_TO_CITYSCAPES.values():
            labels, count = ndimage.label(second == code, structure=EIGHT_CONNECTED,
                                          output=np.int32)
            if count:
                sizes = np.bincount(labels.ravel(), minlength=count + 1)
                inside = np.bincount(labels[inside_giant], minlength=count + 1)
                keep = inside > SECOND_PASS_MOSTLY_INSIDE * sizes
                keep[0] = False
                target[keep[labels] & free] = code
            del labels
        del second, free
        shutil.rmtree(part, ignore_errors=True)
    del giant

    counts = {}
    for sem_class, code in apply_model_dwt.CLASS_TO_CITYSCAPES.items():
        minimum = apply_model_dwt.min_crown_size(sem_class, pixel)
        if scratch is not None:
            crowns = strips.components(lambda a, b: first[a:b] == code, height, width, 2)
            read = lambda y0, x0, y1, x1: first[y0:y1, x0:x1] == code
            small = crowns.area <= strips.largest_removed(
                morphology.remove_small_objects, 'min_size', minimum)
            for _index, (y0, x0, y1, x1), crown in strips.each_object(crowns, read, 2,
                                                                      small):
                first[y0:y1, x0:x1][crown] = 0
            counts[sem_class] = int(len(crowns) - small.sum())
            del crowns
            continue
        crowns = morphology.remove_small_objects(first == code, min_size=minimum,
                                                 connectivity=2)
        first[(first == code) & ~crowns] = 0
        counts[sem_class] = int(ndimage.label(crowns, structure=EIGHT_CONNECTED)[1])
        del crowns

    reference = gdal.Open(image_path, gdal.GA_ReadOnly)
    apply_model_dwt.save_tiff_mask_final(first, result_path, reference)
    reference = None
    del first
    if scratch is not None:
        scratch.close()
    shutil.rmtree(folder, ignore_errors=True)
    print(_t("Copas después del segundo pase: {}",
             "Crowns after the second pass: {}").format(counts))
    return counts


def apply_palmeras(INPUT_RASTER, OUTPUT_RASTER,
                   window_radius=256, internal_window_radius=None, batch_size=0,
                   crown_dilation=0, crown_separation=0, blend_seams=True,
                   low_memory=False, memory_budget_mb=0,
                   fill_holes=True):
    """Detecta palmeras en INPUT_RASTER y deja el resultado en OUTPUT_RASTER.

    window_radius e internal_window_radius controlan el ventaneo de la
    segmentacion semantica. Con los valores por defecto (256 y None) el
    comportamiento es identico al de siempre: la ventana mide 512 px y se
    conserva el 75 % central. La etapa de instancias (DWT) mantiene sus propios
    radios, 350 y 262.

    batch_size limita cuantas ventanas viajan juntas a cada session.run. Con 0 se
    envia la columna entera, como siempre; un valor mas bajo recorta el pico de
    memoria de forma proporcional, a cambio de mas llamadas al modelo.

    crown_dilation dilata cada copa detectada esos METROS. Con 0 no se toca nada.
    No altera el recuento de individuos, solo su superficie.

    crown_separation separa copas que se tocan: es el radio en pixeles con el que se
    erosionan los marcadores del watershed. Con 0 se mantiene el comportamiento
    historico, que no logra partir copas pegadas por un frente ancho.

    blend_seams combina las ventanas solapadas de la segmentacion semantica en vez de
    pisar unas con otras. Quita las costuras rectas del mosaico a cambio de un
    acumulador de alto x ancho x clases en float32.

    low_memory proyecta lo que va a costar la segmentacion y, si no cabe en el
    presupuesto, la parte en franjas de filas que se liberan una tras otra.
    memory_budget_mb fija ese presupuesto; con 0 se toma el 60 % de la memoria libre.
    """
    ### Model settings
    window_radius = int(window_radius)
    output_folder = os.path.dirname(OUTPUT_RASTER) if OUTPUT_RASTER != 'TEMPORARY_OUTPUT' else os.path.join(os.path.dirname(INPUT_RASTER), 'output')
    feature_file_list = [INPUT_RASTER]
    if internal_window_radius:
        internal_window_radius = max(1, min(window_radius, int(internal_window_radius)))
    else:
        internal_window_radius = int(round(window_radius * 0.75))
    model_path = os.path.join(pluginPath, "model_deeplabv3_segmentation_v1.onnx")
    model_path2 = os.path.join(pluginPath, "model_dwt_instance_segmenetation_v1.onnx")
    
    print(_t("=== CONFIGURACIÓN DE MODELOS ===", "=== MODEL SETTINGS ==="))
    print(_t(f"Modelo segmentación: {model_path}",
             f"Segmentation model: {model_path}"))
    print(_t(f"Modelo instancias: {model_path2}", f"Instance model: {model_path2}"))
    print(_t(f"Radio de ventana: {window_radius}", f"Window radius: {window_radius}"))
    print(_t(f"Radio interno de ventana: {internal_window_radius}",
             f"Internal window radius: {internal_window_radius}"))

    ### Verificar si los modelos existen
    if not os.path.exists(model_path):
        raise FileNotFoundError(_t(f"El modelo ONNX no se encuentra en: {model_path}",
                                   f"The ONNX model is not in: {model_path}"))
    if not os.path.exists(model_path2):
        raise FileNotFoundError(_t(f"El modelo ONNX no se encuentra en: {model_path2}",
                                   f"The ONNX model is not in: {model_path2}"))

    ### Create output folder if it doesn't exist
    os.makedirs(output_folder, exist_ok=True)

    # NUEVO: Ejecutar diagnóstico de imagen
    print(_t("=== EJECUTANDO DIAGNÓSTICO DE IMAGEN ===",
             "=== RUNNING THE IMAGE DIAGNOSIS ==="))
    info, band_stats = diagnostic_image_analysis(INPUT_RASTER)

    # What the run needs against what this machine has, before reserving anything.
    if info:
        _width, _height = info['size']
        _rows = apply_model.window_centers(_height, window_radius,
                                           internal_window_radius)
        _per_batch = batch_size if batch_size and batch_size > 0 else max(1, len(_rows))
        low_memory, _lines = apply_model.memory_budget.plan(
            _width, _height, window_radius, _per_batch, blend_seams, low_memory,
            output_folder)
        for _line in _lines:
            print(_line)
    
    ### Semantic segmentation con configuración mejorada
    name_saved = apply_model.apply_semantic_segmentation_onnx(
        input_file_list=feature_file_list,
        output_folder=output_folder,
        model_path=model_path,
        window_radius=window_radius,
        internal_window_radius=internal_window_radius,
        make_tif=True,
        scaling='unit',  # window / 255, el preprocesamiento de la version validada
        batch_size=batch_size,
        blend_seams=blend_seams,
        low_memory=low_memory,
        memory_budget_mb=memory_budget_mb
    )

    apply_model.memory_budget.report_peak(
        _t("la segmentación semántica", "the semantic segmentation"))

    ### Procesamiento de instancias
    window_radius_instances = 350  
    internal_window_radius_instances = int(round(window_radius_instances * 0.75))
    name_mask_clas = os.path.join(output_folder, name_saved)
    mask = [name_mask_clas]
    roi = []

    print(_t("=== PROCESANDO INSTANCIAS ===", "=== PROCESSING INSTANCES ==="))
    print(_t(f"Radio de ventana de instancias: {window_radius_instances}",
             f"Instance window radius: {window_radius_instances}"))
    print(_t(f"Radio interno de ventana de instancias: {internal_window_radius_instances}",
             f"Instance internal window radius: {internal_window_radius_instances}"))
    print(_t(f"Dilatación de copa: {crown_dilation} m",
             f"Crown dilation: {crown_dilation} m"))
    print(_t(f"Separación de copas: {crown_separation} px",
             f"Crown separation: {crown_separation} px"))

    name_saved_final, mau, eut, oeno = apply_model_dwt.apply_instance_onnx(
        feature_file_list,
        mask,
        roi,
        output_folder,
        model_path2,
        window_radius_instances,
        internal_window_radius_instances,
        make_tif=True,
        make_png=False,
        crown_dilation=crown_dilation,
        crown_separation=crown_separation,
        fill_holes=fill_holes,
        low_memory=low_memory
    )
    apply_model.memory_budget.report_peak(
        _t("la separación de copas", "the crown separation"))

    if crown_separation < 0:
        refined = refine_oversized(
            INPUT_RASTER, name_mask_clas, os.path.join(output_folder, name_saved_final),
            output_folder, model_path2, window_radius_instances,
            internal_window_radius_instances, crown_dilation, crown_separation,
            fill_holes, low_memory=low_memory)
        if refined:
            mau, eut, oeno = (refined['mauritia'], refined['euterpe'],
                              refined['oenocarpus'])
        apply_model.memory_budget.report_peak(
            _t("el segundo pase", "the second pass"))

    # Salidas con nombre propio junto al destino elegido en Processing. El raster de
    # instancias se copia ademas a OUTPUT_RASTER porque ese es el destino que QGIS
    # reserva para el parametro; si ya coinciden, no se duplica.
    import shutil

    dest_dir = os.path.dirname(OUTPUT_RASTER) or output_folder
    individuos = os.path.join(dest_dir, 'detected_individuals.tif')
    cobertura = os.path.join(dest_dir, 'detected_coverage.tif')

    out_imag = os.path.join(output_folder, name_saved_final)
    if os.path.exists(individuos):
        os.remove(individuos)
    os.rename(out_imag, individuos)

    if os.path.exists(cobertura):
        os.remove(cobertura)
    os.rename(name_mask_clas, cobertura)

    if os.path.abspath(individuos) != os.path.abspath(OUTPUT_RASTER):
        shutil.copyfile(individuos, OUTPUT_RASTER)

    print(_t("=== RESULTADOS FINALES ===", "=== FINAL RESULTS ==="))
    print(_t(f"Individuos detectados: {individuos}",
             f"Detected individuals: {individuos}"))
    print(_t("   Float32, nodata 0 (transparente). Valores de píxel: "
          "15 = Mauritia flexuosa, 25 = Euterpe precatoria, 35 = Oenocarpus bataua",
             "   Float32, nodata 0 (transparent). Pixel values: "
          "15 = Mauritia flexuosa, 25 = Euterpe precatoria, 35 = Oenocarpus bataua"))
    print(_t(f"Cobertura detectada: {cobertura}", f"Detected coverage: {cobertura}"))
    print(_t("   Byte, nodata 0. Valores de píxel: 0 = fondo, 1 = Mauritia flexuosa, "
          "2 = Euterpe precatoria, 3 = Oenocarpus bataua",
             "   Byte, nodata 0. Pixel values: 0 = background, 1 = Mauritia flexuosa, "
          "2 = Euterpe precatoria, 3 = Oenocarpus bataua"))
    print(_t(f"Destino del procesamiento: {OUTPUT_RASTER}",
             f"Processing destination: {OUTPUT_RASTER}"))
    print(_t(f"Mauritia flexuosa: {mau} palmeras", f"Mauritia flexuosa: {mau} palms"))
    print(_t(f"Euterpe precatoria: {eut} palmeras",
             f"Euterpe precatoria: {eut} palms"))
    print(_t(f"Oenocarpus bataua: {oeno} palmeras",
             f"Oenocarpus bataua: {oeno} palms"))

    return OUTPUT_RASTER, cobertura, mau, eut, oeno
