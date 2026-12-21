# -*- coding: utf-8 -*-
"""Connected components of a raster that is not held in memory.

The steps after the models work on objects: a patch of cover, a crown, a hole. With
the whole orthomosaic in memory, each of those steps labels the raster and keeps an
array of 4 or 8 bytes per pixel next to it. Here the raster is labelled in strips of
rows, the pieces of an object that crosses from one strip to the next are joined, and
what is kept is one line per object: its area, its bounding box, one of its pixels
and whether it touches the edge of the raster. A step that needs the pixels of an
object reads only its bounding box.

The result is the same as labelling the whole raster: the objects are the same, only
the order in which they are visited changes.

Large arrays that must outlive a step (one byte per pixel) are kept in files in the
output folder (scratch) and mapped, so the system can take them out of memory.
"""
import os
import tempfile

import numpy as np
from scipy import ndimage

FOUR_CONNECTED = ndimage.generate_binary_structure(2, 1)
EIGHT_CONNECTED = np.ones((3, 3), dtype=bool)
# Pixels labelled at a time: about 130 MB of labels plus the strip itself.
STRIP_PIXELS = 32 * 1024 * 1024


def strip_rows(width):
    """Rows per strip for a raster of that width."""
    return max(64, int(STRIP_PIXELS // max(1, int(width))))


def structure_for(connectivity):
    return EIGHT_CONNECTED if connectivity == 2 else FOUR_CONNECTED


class Components(object):
    """One entry per object: area, box (y0, x0, y1, x1), a pixel of it, edge flag."""

    def __init__(self, area, y0, x0, y1, x1, seed_y, seed_x, edge):
        self.area = area
        self.y0, self.x0, self.y1, self.x1 = y0, x0, y1, x1
        self.seed_y, self.seed_x = seed_y, seed_x
        self.edge = edge

    def __len__(self):
        return int(self.area.size)

    def box(self, index):
        return (int(self.y0[index]), int(self.x0[index]),
                int(self.y1[index]), int(self.x1[index]))

    def seed(self, index):
        return int(self.seed_y[index]), int(self.seed_x[index])


def _empty():
    none = np.zeros(0, dtype=np.int64)
    return Components(none, none, none, none, none, none, none,
                      np.zeros(0, dtype=bool))


def components(read, height, width, connectivity=2, rows=None):
    """Objects of a boolean raster, read through read(y0, y1) -> rows y0..y1-1.

    connectivity 2 joins pixels that touch by a side or a corner; 1, by a side only.
    """
    structure = structure_for(connectivity)
    rows = rows or strip_rows(width)
    parent = np.zeros(1, dtype=np.int64)          # global label -> parent; 0 is background
    area, y0s, x0s, y1s, x1s, sys_, sxs, edges = [], [], [], [], [], [], [], []
    offset = 1
    previous = None                               # global labels of the last row read

    def find(label):
        while parent[label] != label:
            parent[label] = parent[parent[label]]
            label = parent[label]
        return label

    for top in range(0, height, rows):
        bottom = min(height, top + rows)
        mask = np.asarray(read(top, bottom), dtype=bool)
        labels, count = ndimage.label(mask, structure=structure, output=np.int32)
        del mask
        if count == 0:
            previous = None
            continue
        sizes = np.bincount(labels.ravel(), minlength=count + 1)[1:]
        boxes = ndimage.find_objects(labels)
        by0 = np.empty(count, dtype=np.int64)
        bx0 = np.empty(count, dtype=np.int64)
        by1 = np.empty(count, dtype=np.int64)
        bx1 = np.empty(count, dtype=np.int64)
        seed_x = np.empty(count, dtype=np.int64)
        for k, (rs, cs) in enumerate(boxes):
            by0[k], by1[k], bx0[k], bx1[k] = rs.start, rs.stop, cs.start, cs.stop
            # A pixel of the object: the first one of its first row.
            seed_x[k] = cs.start + int(np.argmax(labels[rs.start, cs] == k + 1))
        on_edge = np.zeros(count + 1, dtype=bool)
        on_edge[labels[:, 0]] = True
        on_edge[labels[:, -1]] = True
        if top == 0:
            on_edge[labels[0]] = True
        if bottom == height:
            on_edge[labels[-1]] = True

        area.append(sizes.astype(np.int64))
        y0s.append(by0 + top)
        y1s.append(by1 + top)
        x0s.append(bx0)
        x1s.append(bx1)
        sys_.append(by0 + top)
        sxs.append(seed_x)
        edges.append(on_edge[1:])
        parent = np.concatenate([parent, np.arange(offset, offset + count, dtype=np.int64)])

        first_row = labels[0].astype(np.int64)
        first_row[first_row > 0] += offset - 1
        if previous is not None:
            pairs = [(previous, first_row)]
            if connectivity == 2:
                pairs.append((previous[:-1], first_row[1:]))
                pairs.append((previous[1:], first_row[:-1]))
            joined = []
            for above, below in pairs:
                both = (above > 0) & (below > 0)
                if both.any():
                    joined.append(np.stack([above[both], below[both]], axis=1))
            if joined:
                for a, b in np.unique(np.concatenate(joined), axis=0).tolist():
                    ra, rb = find(a), find(b)
                    if ra != rb:
                        parent[max(ra, rb)] = min(ra, rb)
        last_row = labels[-1].astype(np.int64)
        last_row[last_row > 0] += offset - 1
        previous = last_row
        offset += count
        del labels

    if offset == 1:
        return _empty()

    # Every label to its root.
    roots = parent
    while True:
        deeper = roots[roots]
        if np.array_equal(deeper, roots):
            break
        roots = deeper
    roots = roots[1:]
    _unique, first, inverse = np.unique(roots, return_index=True, return_inverse=True)
    total = first.size
    area = np.concatenate(area)
    y0s, x0s = np.concatenate(y0s), np.concatenate(x0s)
    y1s, x1s = np.concatenate(y1s), np.concatenate(x1s)
    out_area = np.zeros(total, dtype=np.int64)
    np.add.at(out_area, inverse, area)
    out_y0 = np.full(total, height, dtype=np.int64)
    out_x0 = np.full(total, width, dtype=np.int64)
    out_y1 = np.zeros(total, dtype=np.int64)
    out_x1 = np.zeros(total, dtype=np.int64)
    np.minimum.at(out_y0, inverse, y0s)
    np.minimum.at(out_x0, inverse, x0s)
    np.maximum.at(out_y1, inverse, y1s)
    np.maximum.at(out_x1, inverse, x1s)
    out_edge = np.zeros(total, dtype=bool)
    np.logical_or.at(out_edge, inverse, np.concatenate(edges))
    return Components(out_area, out_y0, out_x0, out_y1, out_x1,
                      np.concatenate(sys_)[first], np.concatenate(sxs)[first], out_edge)


def object_mask(window, seed, connectivity=2):
    """The object of a boolean window that contains the pixel seed (row, col)."""
    labels, _count = ndimage.label(window, structure=structure_for(connectivity),
                                   output=np.int32)
    return labels == labels[seed]


def each_object(found, read_window, connectivity=2, select=None):
    """Yield (index, box, mask) for the objects of found, one at a time.

    read_window(y0, x0, y1, x1) returns the boolean raster inside that box.
    select is a boolean array that picks which objects to visit.
    """
    indices = np.arange(len(found)) if select is None else np.flatnonzero(select)
    for index in indices.tolist():
        y0, x0, y1, x1 = found.box(index)
        sy, sx = found.seed(index)
        window = np.asarray(read_window(y0, x0, y1, x1), dtype=bool)
        yield index, (y0, x0, y1, x1), object_mask(window, (sy - y0, sx - x0),
                                                   connectivity)


_LIMITS = {}


def largest_removed(function, keyword, value):
    """The largest area that function(mask, keyword=value) takes out.

    function is remove_small_objects or remove_small_holes of scikit-image. Whether
    an object of exactly that area goes out depends on the function and on the
    version of the library, so it is asked instead of assumed: the steps in strips
    must draw the line where the steps in memory draw it.
    """
    value = int(value)
    key = (getattr(function, '__name__', str(function)), keyword, value)
    if key not in _LIMITS:
        holes = 'hole' in key[0]
        sizes = [size for size in range(value - 2, value + 3) if size > 0]
        probe = np.zeros((3, sum(sizes) + len(sizes) + 1), dtype=bool)
        runs, column = [], 1
        for size in sizes:
            probe[1, column:column + size] = True
            runs.append((size, column))
            column += size + 1
        if holes:
            probe = ~probe
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            result = function(probe, **{keyword: value})
        gone = [size for size, start in runs if bool(result[1, start]) == holes]
        _LIMITS[key] = max(gone) if gone else 0
    return _LIMITS[key]


def any_in_strips(read, height, width, rows=None):
    """True if read(y0, y1) has a True pixel in some strip."""
    rows = rows or strip_rows(width)
    for top in range(0, height, rows):
        if np.any(read(top, min(height, top + rows))):
            return True
    return False


def value_counts(array, rows=None):
    """(values, counts) of a uint8 raster, like np.unique(..., return_counts=True)."""
    height, width = array.shape
    rows = rows or strip_rows(width)
    counts = np.zeros(256, dtype=np.int64)
    for top in range(0, height, rows):
        counts += np.bincount(np.asarray(array[top:top + rows]).ravel(), minlength=256)
    values = np.flatnonzero(counts)
    return values.astype(array.dtype), counts[values]


# ------------------------------------------------------------------ scratch files

class Scratch(object):
    """Arrays of the size of the raster kept in files of a folder, and mapped."""

    def __init__(self, folder):
        self.folder = folder
        self._paths = []

    def array(self, shape, dtype=np.uint8):
        os.makedirs(self.folder, exist_ok=True)
        handle, path = tempfile.mkstemp(prefix='palms_', suffix='.tmp', dir=self.folder)
        os.close(handle)
        self._paths.append(path)
        return np.memmap(path, dtype=dtype, mode='w+', shape=tuple(shape))

    def copy_of(self, array):
        out = self.array(array.shape, array.dtype)
        rows = strip_rows(array.shape[1])
        for top in range(0, array.shape[0], rows):
            out[top:top + rows] = array[top:top + rows]
        return out

    def from_band(self, band, dtype=np.uint8):
        """A raster band read into a mapped array, strip by strip."""
        height, width = band.YSize, band.XSize
        out = self.array((height, width), dtype)
        rows = strip_rows(width)
        for top in range(0, height, rows):
            count = min(rows, height - top)
            out[top:top + count] = band.ReadAsArray(0, top, width, count)
        return out

    def close(self):
        """Delete the files. The arrays must not be used afterwards."""
        import gc
        gc.collect()
        for path in self._paths:
            try:
                os.remove(path)
            except OSError:
                pass                      # still mapped: left for the folder clean-up
        self._paths = []


def write_band(band, array, dtype=None, rows=None):
    """Write a raster-sized array to a band, strip by strip."""
    height, width = array.shape
    rows = rows or strip_rows(width)
    for top in range(0, height, rows):
        part = np.asarray(array[top:top + rows])
        if dtype is not None:
            part = part.astype(dtype, copy=False)
        band.WriteArray(part, 0, top)
