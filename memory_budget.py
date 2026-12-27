# -*- coding: utf-8 -*-
"""Cuánta memoria pide la segmentación y cuánta hay disponible.

La etapa semántica reserva tres cosas grandes a la vez sobre el ráster entero: la
imagen normalizada en float32, el acumulador de puntuaciones por clase, y la máscara
de salida. Sobre un ortomosaico de 6500 x 6500 eso ronda 1,2 GB, y en un equipo
justo la ejecución muere o el sistema empieza a paginar.

Aquí se calcula lo que va a costar antes de reservar nada, y de cuántas filas puede
ser cada bloque para que quepa en el presupuesto que se le dé.
"""

import os
import platform
import re

try:
    from .palms_lang import t as _t
except ImportError:  # imported loose, with the plugin folder on sys.path
    from palms_lang import t as _t

BYTES_PER_MB = 1024.0 * 1024.0


def _cgroup_number(path):
    """Un valor en bytes de un archivo de cgroup; None si no existe o no limita."""
    try:
        with open(path, "r") as handle:
            text = handle.read().strip()
    except OSError:
        return None
    if not text.isdigit():
        return None          # "max" en cgroup v2: sin limite
    value = int(text)
    # cgroup v1 marca "sin limite" con un numero enorme
    return None if value >= (1 << 60) else value


def cgroup_limit_mb():
    """(limite, libre) en MB si el proceso corre con un limite de memoria.

    Dentro de un contenedor (Docker, Podman, un trabajo de un cluster)
    /proc/meminfo sigue mostrando la memoria del equipo entero, no la que se
    le dio al contenedor. El limite real esta en el cgroup. Devuelve
    (None, None) si no hay limite o no es Linux.
    """
    for limit_file, usage_file, stat_file in (
            ("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current",
             "/sys/fs/cgroup/memory.stat"),
            ("/sys/fs/cgroup/memory/memory.limit_in_bytes",
             "/sys/fs/cgroup/memory/memory.usage_in_bytes",
             "/sys/fs/cgroup/memory/memory.stat")):
        limit = _cgroup_number(limit_file)
        if limit is None:
            continue
        used = _cgroup_number(usage_file) or 0
        # La cache de archivos cuenta como usada, pero el kernel la suelta
        # cuando hace falta.
        try:
            with open(stat_file, "r") as handle:
                for line in handle:
                    parts = line.split()
                    if len(parts) == 2 and parts[0] in ("inactive_file",
                                                        "total_inactive_file"):
                        used -= int(parts[1])
                        break
        except (OSError, ValueError):
            pass
        free = max(0, limit - max(0, used))
        return limit / BYTES_PER_MB, free / BYTES_PER_MB
    return None, None


def available_mb():
    """Memoria libre para este proceso, en MB. Devuelve 0 si no se puede averiguar."""
    libre = _system_available_mb()
    _, libre_cgroup = cgroup_limit_mb()
    if libre_cgroup is not None and (libre <= 0 or libre_cgroup < libre):
        return libre_cgroup
    return libre


def total_mb():
    """Memoria total que puede usar este proceso, en MB. 0 si no se puede averiguar."""
    total = _system_total_mb()
    limite, _ = cgroup_limit_mb()
    if limite is not None and (total <= 0 or limite < total):
        return limite
    return total


def _system_available_mb():
    """Memoria libre del sistema, en MB. Devuelve 0 si no se puede averiguar."""
    system = platform.system().lower()
    if system.startswith("win"):
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.ullAvailPhys / BYTES_PER_MB
        return 0.0

    if system == "darwin":
        # macOS no tiene /proc/meminfo y sysconf no da las páginas libres.
        return _darwin_available_mb()

    # POSIX: MemAvailable es lo que el kernel cree que se puede pedir sin paginar.
    try:
        with open("/proc/meminfo", "r") as handle:
            for line in handle:
                if line.startswith("MemAvailable:"):
                    return float(line.split()[1]) / 1024.0
    except (OSError, ValueError, IndexError):
        pass
    try:
        return (os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")) / BYTES_PER_MB
    except (ValueError, OSError, AttributeError):
        return 0.0


def parse_vm_stat(text):
    """MB libres según la salida de vm_stat de macOS; 0 si no se entiende.

    Cuenta las páginas libres, las inactivas y las especulativas: las que macOS da
    a un programa sin paginar. Es lo que el Monitor de Actividad llama memoria
    disponible, sin las páginas comprimidas ni las fijas.
    """
    match = re.search(r"page size of (\d+) bytes", text)
    if not match:
        return 0.0
    pages = {}
    for line in text.splitlines():
        key, sep, value = line.partition(":")
        value = value.strip().rstrip(".")
        if sep and value.isdigit():
            pages[key.strip()] = int(value)
    if "Pages free" not in pages:
        return 0.0
    count = sum(pages.get(key, 0)
                for key in ("Pages free", "Pages inactive", "Pages speculative"))
    return count * int(match.group(1)) / BYTES_PER_MB


def _darwin_available_mb():
    import subprocess
    try:
        result = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return 0.0
    return parse_vm_stat(result.stdout) if result.returncode == 0 else 0.0


def _system_total_mb():
    """Memoria física total, en MB. Devuelve 0 si no se puede averiguar."""
    system = platform.system().lower()
    if system.startswith("win"):
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.ullTotalPhys / BYTES_PER_MB
        return 0.0
    try:
        return (os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")) / BYTES_PER_MB
    except (ValueError, OSError, AttributeError):
        return 0.0


def peak_mb():
    """Peak memory this process has used so far, in MB. 0 if it cannot be read."""
    system = platform.system().lower()
    if system.startswith("win"):
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD),
                        ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]

        try:
            counters = ProcessMemoryCounters()
            counters.cb = ctypes.sizeof(ProcessMemoryCounters)
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            kernel32.GetCurrentProcess.restype = wintypes.HANDLE
            psapi.GetProcessMemoryInfo.argtypes = [
                wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
            if psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(),
                                          ctypes.byref(counters), counters.cb):
                # What the process asked for, which is what runs a machine out of
                # memory; the working set shrinks when Windows pages it out.
                return max(counters.PeakPagefileUsage,
                           counters.PeakWorkingSetSize) / BYTES_PER_MB
        except (OSError, AttributeError):
            pass
        return 0.0
    try:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Kilobytes on Linux, bytes on macOS.
        return peak / BYTES_PER_MB if system == "darwin" else peak / 1024.0
    except (ImportError, ValueError, OSError):
        return 0.0


def report_peak(stage):
    """One log line with the peak memory so far. The benchmark reads it."""
    peak = peak_mb()
    if peak:
        print(_t("Pico de memoria tras {}: {:.0f} MB",
                 "Peak memory after {}: {:.0f} MB").format(stage, peak))
    return peak


# The constants below are measured, not derived: peak memory of the process
# (report_peak) on two orthomosaics of 45 and 53 megapixels with continuous stands of
# Mauritia flexuosa, on Windows with NumPy 1.26 and scikit-image 0.26.
#
#   stage                          45 Mpx     53 Mpx
#   semantic, whole raster        4362 MB    4686 MB
#   crown separation, whole       5023 MB    7312 MB
#   crown separation, by patches  4034 MB    6248 MB   (one patch is 97 % of the image)
#
# Bytes per pixel that the crown separation holds at its peak with the whole raster in
# memory: the distance map, the seeds, the watershed and their working copies.
CROWN_STAGE_BYTES_PER_PIXEL = 135.0
# Bytes per pixel of the semantic stage beyond the arrays listed in estimate_semantic.
SEMANTIC_WORK_BYTES_PER_PIXEL = 40.0


def estimate_crown_stage(width, height):
    """MB the crown separation needs at its peak, on the whole orthomosaic."""
    return float(width) * float(height) * CROWN_STAGE_BYTES_PER_PIXEL / BYTES_PER_MB


# Cutting the crowns of one patch of palms needs, inside the bounding box of the
# patch, the distance map, the seeds, the watershed and their working copies.
PATCH_BYTES_PER_PIXEL = 120.0


def check_patch(rows, cols):
    """Stop before cutting a patch of palms that does not fit in the free memory.

    In low-memory mode each patch is cut inside its own bounding box, so the memory
    follows the largest patch and not the orthomosaic. A continuous stand can be one
    patch as large as the image: better to say so than to run out of memory.
    """
    need = float(rows) * float(cols) * PATCH_BYTES_PER_PIXEL / BYTES_PER_MB
    free = available_mb()
    if free > 0 and need > free:
        raise MemoryError(_t(
            "No hay memoria suficiente para separar las copas: el parche continuo de "
            "palmeras más grande mide {} x {} píxeles y separarlo necesita unos {:.0f} "
            "MB; hay {:.0f} MB libres. Cierre otros programas o divida el ortomosaico "
            "en partes.",
            "Not enough memory to separate the crowns: the largest continuous patch of "
            "palms is {} x {} pixels and cutting it needs about {:.0f} MB; {:.0f} MB "
            "are free. Close other programs or split the orthomosaic into parts."
        ).format(cols, rows, need, free))
    return need


# What the process holds besides the rasters: the libraries and the two models.
BASELINE_MB = 600.0
# With the whole raster in memory, cleaning the cover labels it: about 14 bytes per
# pixel on top of the cover itself.
WHOLE_CLEAN_UP_BYTES_PER_PIXEL = 10.0
# Files the run writes to the output folder, at its peak: the two rasters, and in
# low-memory mode the arrays kept in files instead of in memory.
DISK_BYTES_PER_PIXEL = 12.0
# The two rasters alone, which is all the normal mode writes: one in float32, one in bytes.
RASTERS_BYTES_PER_PIXEL = 5.0
# Share of the free memory a run may plan to use.
USABLE_SHARE = 0.8


def plan(width, height, window_radius, windows_per_batch, blend, low_memory, folder):
    """Compare what the run needs with what the machine has, before reserving it.

    Returns (low_memory, lines for the log). When the whole raster does not fit in
    the free memory the run goes to low-memory mode by itself: the result is the
    same. When not even a strip fits, or the output folder has no room for the files
    of the run, it stops here with the reason, instead of running the machine out of
    memory an hour later.
    """
    pixels = float(width) * float(height)
    whole_semantic = (estimate_semantic(width, height, height, window_radius,
                                        windows_per_batch, blend=blend)["total"]
                      + pixels * WHOLE_CLEAN_UP_BYTES_PER_PIXEL / BYTES_PER_MB)
    whole = max(whole_semantic, estimate_crown_stage(width, height)) + BASELINE_MB
    free, total = available_mb(), total_mb()
    lines = [_t("Memoria: con el ráster entero en memoria harían falta unos {:.0f} MB; "
                "hay {:.0f} MB libres de {:.0f} MB.",
                "Memory: with the whole raster in memory about {:.0f} MB would be needed; "
                "{:.0f} MB are free of {:.0f} MB.").format(whole, free, total)]
    if free <= 0:
        return low_memory, lines          # cannot tell: go on as asked
    if not low_memory and whole > free * USABLE_SHARE:
        low_memory = True
        lines.append(_t(
            "No cabe: se pasa al modo de poca memoria, que procesa el ráster por "
            "franjas y las copas una por una. El resultado es el mismo.",
            "It does not fit: switching to low-memory mode, which processes the raster "
            "in strips and the crowns one at a time. The result is the same."))
    if low_memory:
        # The smallest strip: one window plus the margin of context on each side.
        strip = estimate_semantic(width, height, window_radius * 6, window_radius,
                                  windows_per_batch, blend=blend)
        least = strip["total"] - strip["mascara"] + BASELINE_MB
        if least > free:
            raise MemoryError(_t(
                "No hay memoria suficiente para este ortomosaico: incluso por franjas "
                "hacen falta unos {:.0f} MB y hay {:.0f} MB libres. Cierre otros "
                "programas o divida el ortomosaico en partes.",
                "Not enough memory for this orthomosaic: even in strips about {:.0f} MB "
                "are needed and {:.0f} MB are free. Close other programs or split the "
                "orthomosaic into parts.").format(least, free))
    try:
        import shutil
        disk = shutil.disk_usage(folder).free / BYTES_PER_MB
    except (OSError, ValueError):
        disk = 0.0
    files = pixels * (DISK_BYTES_PER_PIXEL if low_memory else RASTERS_BYTES_PER_PIXEL) / BYTES_PER_MB
    if disk and files > disk:
        raise OSError(_t(
            "No hay espacio suficiente en la carpeta de salida ({}): la ejecución "
            "escribe unos {:.0f} MB y quedan {:.0f} MB libres.",
            "Not enough room in the output folder ({}): the run writes about {:.0f} MB "
            "and {:.0f} MB are free.").format(folder, files, disk))
    return low_memory, lines


def estimate_semantic(width, height, rows, window_radius, windows_per_batch,
                      n_classes=4, bands=3, blend=True):
    """Desglose en MB de lo que reserva la segmentación sobre 'rows' filas.

    Con rows = height es el coste de procesar el ráster de una vez.
    """
    plane = float(width) * float(rows)
    win = float(window_radius) * 2.0
    detalle = {
        "imagen": plane * bands * 4 / BYTES_PER_MB,
        "puntuaciones": (plane * n_classes * 4 / BYTES_PER_MB) if blend else 0.0,
        "cobertura": (plane / BYTES_PER_MB) if blend else 0.0,
        # np.argmax returns 8 bytes per pixel before they become one.
        "argmax": (plane * 8 / BYTES_PER_MB) if blend else 0.0,
        "mascara": float(width) * float(height) / BYTES_PER_MB,
        "lote": max(1, windows_per_batch) * win * win * bands * 4 / BYTES_PER_MB,
        # Working copies that the items above do not explain. Measured: see
        # SEMANTIC_WORK_BYTES_PER_PIXEL.
        "trabajo": plane * SEMANTIC_WORK_BYTES_PER_PIXEL / BYTES_PER_MB,
    }
    # El lote se copia una vez al pasar por ONNX Runtime, y la prediccion vuelve con
    # una clase por pixel en vez de una banda.
    detalle["prediccion"] = detalle["lote"] / bands * n_classes
    detalle["total"] = sum(detalle.values())
    return detalle


def plan_rows(width, height, window_radius, windows_per_batch, budget_mb,
              n_classes=4, bands=3, blend=True):
    """Filas por bloque para no pasar del presupuesto. 0 = cabe entero.

    Cada bloque se lee con un margen de window_radius arriba y abajo para que las
    ventanas de su borde tengan el mismo contexto que tendrian sin trocear, asi que
    el bloque util nunca baja de 2 x window_radius: por debajo de eso el margen
    costaria mas que lo que se procesa.
    """
    entero = estimate_semantic(width, height, height, window_radius,
                               windows_per_batch, n_classes, bands, blend)
    if budget_mb <= 0 or entero["total"] <= budget_mb:
        return 0

    minimo = window_radius * 2
    fijo = (estimate_semantic(width, height, 1, window_radius, windows_per_batch,
                              n_classes, bands, blend)["mascara"]
            + estimate_semantic(width, height, 1, window_radius, windows_per_batch,
                                n_classes, bands, blend)["lote"] * (1 + n_classes / float(bands)))
    por_fila = (estimate_semantic(width, height, 2, window_radius, windows_per_batch,
                                  n_classes, bands, blend)["total"]
                - estimate_semantic(width, height, 1, window_radius, windows_per_batch,
                                    n_classes, bands, blend)["total"])
    if por_fila <= 0:
        return 0

    filas = int((budget_mb - fijo) / por_fila)
    # El margen de contexto tambien ocupa: 2 x window_radius arriba y otro tanto abajo.
    filas -= window_radius * 4
    if filas < minimo:
        filas = minimo
    if filas >= height:
        return 0
    return filas


def describe(width, height, window_radius, windows_per_batch, n_classes=4,
             bands=3, blend=True, budget_mb=0.0):
    """Líneas para el registro: lo que cuesta, lo que hay, y qué se va a hacer."""
    entero = estimate_semantic(width, height, height, window_radius,
                               windows_per_batch, n_classes, bands, blend)
    libre = available_mb()
    total = total_mb()
    lineas = [
        "Memoria estimada para la segmentación del ráster completo:",
        "   imagen normalizada  {:>8.0f} MB".format(entero["imagen"]),
        "   puntuaciones        {:>8.0f} MB".format(entero["puntuaciones"]),
        "   cobertura           {:>8.0f} MB".format(entero["cobertura"]),
        "   argmax              {:>8.0f} MB".format(entero["argmax"]),
        "   máscara de salida   {:>8.0f} MB".format(entero["mascara"]),
        "   lote + predicción   {:>8.0f} MB".format(entero["lote"] + entero["prediccion"]),
        "   copias de trabajo   {:>8.0f} MB".format(entero["trabajo"]),
        "   TOTAL               {:>8.0f} MB".format(entero["total"]),
    ]
    if total:
        lineas.append(_t("Memoria del sistema: {:.0f} MB libres de {:.0f} MB",
                         "System memory: {:.0f} MB free of {:.0f} MB").format(libre, total))
    else:
        lineas.append(_t("Memoria del sistema: no se pudo consultar",
                         "System memory: could not be read"))
    if budget_mb > 0:
        lineas.append(_t("Presupuesto de trabajo: {:.0f} MB", "Working budget: {:.0f} MB").format(budget_mb))
    return lineas, entero, libre, total
