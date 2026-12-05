#!/usr/bin/env python3
# coding=utf-8
"""Measures the run time and the peak memory of PalmsCNN on a set of rasters.

Each raster is processed in a separate process with scripts/run_headless.py,
the same algorithm the QGIS interface runs. While it works, the memory of that
process and of its children (the isolated environment that runs the models) is
sampled once per second. One row per run is appended to a CSV file, so an
interrupted benchmark continues where it stopped.

    python-qgis-ltr.bat scripts/benchmark.py --output runs.csv DATA/*.tif
    python3 scripts/benchmark.py --output runs.csv --low-memory DATA/*.tif

It needs nothing beyond the Python of QGIS, on Windows and on Linux.
"""

import argparse
import csv
import glob
import json
import os
import platform
import shutil
import subprocess  # nosec B404 - starts this repository's own script
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ['file', 'width_px', 'height_px', 'megapixels', 'pixel_cm', 'file_mb', 'mode',
          'time_s', 'peak_ram_gb', 'n_mauritia', 'n_euterpe', 'n_oenocarpus', 'status']


def raster_info(path):
    from osgeo import gdal
    ds = gdal.Open(path)
    return {'width_px': ds.RasterXSize, 'height_px': ds.RasterYSize,
            'megapixels': round(ds.RasterXSize * ds.RasterYSize / 1e6, 1),
            'pixel_cm': round(abs(ds.GetGeoTransform()[1]) * 100, 2),
            'file_mb': round(os.path.getsize(path) / 1048576.0, 1)}


if os.name == 'nt':
    import ctypes
    from ctypes import wintypes

    class _ProcessEntry(ctypes.Structure):
        _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD),
                    ('th32ProcessID', wintypes.DWORD),
                    ('th32DefaultHeapID', ctypes.c_size_t),
                    ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD),
                    ('th32ParentProcessID', wintypes.DWORD),
                    ('pcPriClassBase', ctypes.c_long), ('dwFlags', wintypes.DWORD),
                    ('szExeFile', ctypes.c_char * 260)]

    class _MemoryCounters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD),
                    ('PeakWorkingSetSize', ctypes.c_size_t),
                    ('WorkingSetSize', ctypes.c_size_t),
                    ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                    ('PagefileUsage', ctypes.c_size_t),
                    ('PeakPagefileUsage', ctypes.c_size_t)]

    class _MemoryStatus(ctypes.Structure):
        _fields_ = [('dwLength', wintypes.DWORD), ('dwMemoryLoad', wintypes.DWORD),
                    ('ullTotalPhys', ctypes.c_ulonglong)] + [
                        (name, ctypes.c_ulonglong) for name in
                        ('a', 'b', 'c', 'd', 'e', 'f')]

    _kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    _kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _kernel.OpenProcess.restype = wintypes.HANDLE
    _kernel.Process32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
    _kernel.Process32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
    _kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]

    def _parents():
        """{pid: parent pid} of every process."""
        table = {}
        snapshot = _kernel.CreateToolhelp32Snapshot(0x2, 0)
        entry = _ProcessEntry()
        entry.dwSize = ctypes.sizeof(_ProcessEntry)
        more = _kernel.Process32First(snapshot, ctypes.byref(entry))
        while more:
            table[entry.th32ProcessID] = entry.th32ParentProcessID
            more = _kernel.Process32Next(snapshot, ctypes.byref(entry))
        _kernel.CloseHandle(snapshot)
        return table

    def _memory(pid):
        handle = _kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return 0
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(_MemoryCounters)
        ok = _kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        _kernel.CloseHandle(handle)
        return counters.WorkingSetSize if ok else 0

    def total_ram():
        status = _MemoryStatus()
        status.dwLength = ctypes.sizeof(_MemoryStatus)
        _kernel.GlobalMemoryStatusEx(ctypes.byref(status))
        return status.ullTotalPhys

    def cpu_name():
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r'HARDWARE\DESCRIPTION\System\CentralProcessor\0')
        return winreg.QueryValueEx(key, 'ProcessorNameString')[0].strip()
else:
    def _parents():
        table = {}
        for name in os.listdir('/proc'):
            if name.isdigit():
                try:
                    with open('/proc/{}/stat'.format(name)) as f:
                        table[int(name)] = int(f.read().rsplit(')', 1)[1].split()[1])
                except (OSError, IndexError, ValueError):
                    pass
        return table

    def _memory(pid):
        try:
            with open('/proc/{}/statm'.format(pid)) as f:
                return int(f.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')
        except (OSError, IndexError, ValueError):
            return 0

    def total_ram():
        return os.sysconf('SC_PHYS_PAGES') * os.sysconf('SC_PAGE_SIZE')

    def cpu_name():
        with open('/proc/cpuinfo') as f:
            for line in f:
                if line.startswith('model name'):
                    return line.split(':', 1)[1].strip()
        return ''


def descendants(root):
    """The process and everything it started, as a list of pids."""
    children = {}
    for pid, parent in _parents().items():
        children.setdefault(parent, []).append(pid)
    found, queue = [], [root]
    while queue:
        pid = queue.pop()
        found.append(pid)
        queue.extend(c for c in children.get(pid, []) if c not in found and c != pid)
    return found


def tree_memory(root):
    """Resident memory of a process and all its descendants, in bytes."""
    return sum(_memory(pid) for pid in descendants(root))


def run_one(path, low_memory, keep_outputs, timeout):
    out_dir = tempfile.mkdtemp(prefix='palms_benchmark_')
    command = [sys.executable, os.path.join(HERE, 'run_headless.py'), path, out_dir]
    if low_memory:
        command.append('--low-memory')
    log_path = os.path.join(out_dir, 'run.log')
    peak = [0]
    start = time.time()
    with open(log_path, 'w', encoding='utf-8', errors='replace') as log:
        child = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)  # nosec B603

        def sample():
            while child.poll() is None:
                peak[0] = max(peak[0], tree_memory(child.pid))
                time.sleep(1.0)

        sampler = threading.Thread(target=sample, daemon=True)
        sampler.start()
        try:
            code = child.wait(timeout=timeout or None)
        except subprocess.TimeoutExpired:
            for pid in descendants(child.pid)[1:]:
                try:
                    os.kill(pid, 9)
                except OSError:
                    pass
            child.kill()
            child.wait()
            code = 'timeout'
        sampler.join(5)
    elapsed = time.time() - start

    row = {'time_s': round(elapsed, 1), 'peak_ram_gb': round(peak[0] / 1073741824.0, 2)}
    with open(log_path, encoding='utf-8', errors='replace') as log:
        text = log.read()
    if code == 0 and '"NMAURITIA"' in text:
        result = json.loads(text[text.rindex('\n{'):])
        row.update(status='ok', n_mauritia=result['NMAURITIA'],
                   n_euterpe=result['NEUTERPE'], n_oenocarpus=result['NOENOCARPUS'])
    elif code == 'timeout':
        row['status'] = 'timeout'
    elif 'MemoryError' in text or 'bad_alloc' in text or code in (-9, 137):
        row['status'] = 'out of memory'
    else:
        row['status'] = 'failed (exit {})'.format(code)
        print(text[-2000:], file=sys.stderr)
    if not keep_outputs:
        shutil.rmtree(out_dir, ignore_errors=True)
    return row


def machine():
    info = {'platform': platform.platform(), 'processor': cpu_name(),
            'cpu_logical': os.cpu_count(),
            'ram_gb': round(total_ram() / 1073741824.0, 1),
            'python': platform.python_version()}
    try:
        from qgis.core import Qgis
        info['qgis'] = Qgis.QGIS_VERSION
    except ImportError:
        pass
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('rasters', nargs='+', help='rasters or glob patterns')
    parser.add_argument('--output', required=True, help='CSV file; rows are appended')
    parser.add_argument('--low-memory', action='store_true',
                        help='run with "Optimise memory use"')
    parser.add_argument('--repeat', type=int, default=1, help='runs per raster')
    parser.add_argument('--timeout', type=float, default=0, help='seconds per run; 0 = none')
    parser.add_argument('--keep-outputs', action='store_true')
    args = parser.parse_args()

    paths = []
    for pattern in args.rasters:
        paths.extend(sorted(glob.glob(pattern)) or [pattern])
    paths.sort(key=os.path.getsize)
    mode = 'low memory' if args.low_memory else 'normal'

    done = {}
    if os.path.exists(args.output):
        with open(args.output, newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                key = (row['file'], row['mode'])
                done[key] = done.get(key, 0) + 1
    else:
        with open(args.output, 'w', newline='', encoding='utf-8') as f:
            csv.DictWriter(f, FIELDS).writeheader()
        with open(os.path.splitext(args.output)[0] + '_machine.json', 'w',
                  encoding='utf-8') as f:
            json.dump(machine(), f, indent=2)

    for path in paths:
        name = os.path.basename(path)
        for _ in range(done.get((name, mode), 0), args.repeat):
            row = {'file': name, 'mode': mode}
            row.update(raster_info(path))
            print('{} ({} Mpx, {})...'.format(name, row['megapixels'], mode), flush=True)
            row.update(run_one(path, args.low_memory, args.keep_outputs, args.timeout))
            with open(args.output, 'a', newline='', encoding='utf-8') as f:
                csv.DictWriter(f, FIELDS).writerow(row)
            print('  {status}: {time_s} s, peak {peak_ram_gb} GB'.format(**row), flush=True)


if __name__ == '__main__':
    main()
