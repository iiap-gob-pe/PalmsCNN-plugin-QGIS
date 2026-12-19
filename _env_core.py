# -*- coding: utf-8 -*-
import os, platform, sys
from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QObject, QProcess, pyqtSignal, QTimer, QProcessEnvironment
import hashlib, urllib.request, urllib.parse, shutil, zipfile, socket, glob
try:
    from .palms_lang import t as _t, language as _language
except ImportError:  # imported loose, with the plugin folder on sys.path
    from palms_lang import t as _t, language as _language

_ALLOWED_URL_SCHEMES = ("https",)
_ALLOWED_URL_HOSTS = ("github.com", "objects.githubusercontent.com")


# macOS: gives the environment its own copy of the Python of QGIS.
#
# 'venv' links bin/python to the python3.x inside QGIS.app. That program is signed
# with the hardened runtime and without the entitlement that lets it load libraries
# signed by others, so macOS refuses every library pip installs ("code signature not
# valid for use in process ... different Team IDs"): numpy, onnxruntime, scikit-image.
# The copy is signed ad hoc, without the hardened runtime, and loads them. It needs
# the Frameworks folder of QGIS as rpath, because it no longer sits next to it.
# Arguments: the folder of the environment and the base prefix of the Python of QGIS.
_MACOS_OWN_PYTHON = r'''
import os, shutil, subprocess, sys
venv, frameworks = sys.argv[1], sys.argv[2]
bin_dir = os.path.join(venv, "bin")
name = "python%d.%d" % sys.version_info[:2]
own = os.path.join(bin_dir, name)
real = os.path.realpath(os.path.join(bin_dir, "python"))
if os.path.realpath(bin_dir) == os.path.dirname(real):
    print("@ALREADY@", real)
    sys.exit(0)
def is_script(path):
    with open(path, "rb") as stream:
        return stream.read(2) == b"#!"
if is_script(real):
    # Contents/MacOS/python is a script that starts the program next to it.
    real = os.path.join(os.path.dirname(real), name)
    if not os.path.isfile(real) or is_script(real):
        sys.exit("@NOTFOUND@" + real)
for link in ("python", "python3", name):
    path = os.path.join(bin_dir, link)
    if os.path.islink(path) or os.path.exists(path):
        os.remove(path)
shutil.copy2(real, own)
os.chmod(own, 0o755)
for link in ("python", "python3"):
    if link != name:
        os.symlink(name, os.path.join(bin_dir, link))
print("@COPIED@", real, "@TO@", own)
try:
    done = subprocess.run(["install_name_tool", "-add_rpath", frameworks, own],
                          capture_output=True, text=True)
    print("install_name_tool:", done.returncode, (done.stdout + done.stderr).strip())
except OSError as error:
    # Without the command line tools of Xcode the library of Python is still found
    # through DYLD_FALLBACK_LIBRARY_PATH, which the plugin sets.
    print("@NOTOOL@", error)
done = subprocess.run(["codesign", "--force", "--sign", "-", own],
                      capture_output=True, text=True)
print("codesign:", done.returncode, (done.stdout + done.stderr).strip())
sys.exit(done.returncode)
'''
for _mark, _text in (
        ("@ALREADY@", _t("El entorno ya tiene su propio Python:",
                         "The environment already has its own Python:")),
        ("@NOTFOUND@", _t("No se encontró el programa de Python junto al script de QGIS: ",
                          "Program of Python not found next to the script of QGIS: ")),
        ("@COPIED@", _t("Se copió", "Copied")),
        ("@TO@", _t("en", "to")),
        ("@NOTOOL@", _t("install_name_tool no está disponible:",
                        "install_name_tool not available:"))):
    _MACOS_OWN_PYTHON = _MACOS_OWN_PYTHON.replace(_mark, _text)


def _safe_urlopen(url, timeout=60):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in _ALLOWED_URL_SCHEMES:
        raise ValueError(_t(f"Esquema de URL rechazado: {parsed.scheme!r}",
                            f"Rejected URL scheme: {parsed.scheme!r}"))
    if parsed.hostname not in _ALLOWED_URL_HOSTS:
        raise ValueError(_t(f"Servidor de URL rechazado: {parsed.hostname!r}",
                            f"Rejected URL host: {parsed.hostname!r}"))
    req = urllib.request.Request(url, method="GET")
    return urllib.request.urlopen(req, timeout=timeout)  # nosec B310 - scheme/host validated above

class _Cancelled(Exception):
    """El usuario aborto la descarga de modelos."""


class _SeqRunner(QObject):
    log = pyqtSignal(str)
    finished = pyqtSignal(int)
    def __init__(self, parent=None, env_vars=None):
        super().__init__(parent)
        self._cmds=[]; self._idx=-1; self._p=None; self._env=env_vars or {}
        self._aborted=False; self._active=False
    def start(self, commands):
        self._cmds=list(commands); self._idx=-1
        self._aborted=False; self._active=True
        self._next()
    def _apply_env(self, p:QProcess):
        if not self._env: return
        # Se construye desde cero (NO desde systemEnvironment) para que las variables
        # eliminadas en EnvCore.build_env (PYTHONHOME, PYTHONPATH...) no se hereden
        # del proceso de QGIS: si se heredan, el python del venv arranca con el stdlib
        # de QGIS y 'ensurepip' falla con exit status 1.
        env=QProcessEnvironment()
        for k,v in self._env.items(): env.insert(k,v)
        p.setProcessEnvironment(env)
    def _next(self):
        if self._aborted: return          # cancelado mientras el paso estaba encolado
        if self._p: self._p.deleteLater(); self._p=None
        self._idx+=1
        if self._idx>=len(self._cmds):
            self._active=False; self.finished.emit(0); return
        argv=self._cmds[self._idx]; self.log.emit("\n$ "+" ".join(argv)+"\n")
        p=QProcess(); self._apply_env(p)
        p.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        p.readyReadStandardOutput.connect(lambda: self.log.emit(
            p.readAllStandardOutput().data().decode("utf-8","replace").rstrip("\n")
        ))
        p.finished.connect(lambda rc,_s: self._done(p,rc))
        p.errorOccurred.connect(lambda e: self._error(p,e))
        self._p=p; p.start(argv[0], argv[1:])
    def is_running(self):
        # La secuencia sigue viva aunque justo ahora no haya proceso: entre comandos
        # _next() esta encolado en un QTimer.
        return self._active
    def cancel(self):
        """Corta la secuencia y mata el proceso en curso. Se usa kill() y no terminate()
        porque pip en Windows no atiende la peticion suave."""
        if not self._active: return
        self._aborted=True; self._active=False
        p=self._p
        if p is not None and p.state()!=QProcess.ProcessState.NotRunning:
            p.kill(); p.waitForFinished(5000)
        self.log.emit(_t("[cancelado]", "[cancelled]"))
        self.finished.emit(-1)
    def _error(self,p,err):
        # FailedToStart no emite finished(): hay que cortar la secuencia a mano.
        if err==QProcess.ProcessError.FailedToStart and not self._aborted:
            self._aborted=True; self._active=False
            self.log.emit(_t(f"[no se pudo iniciar: {p.program()}]",
                             f"[could not start: {p.program()}]"))
            self.finished.emit(1)
    def _done(self,p,rc):
        if self._aborted: return
        self.log.emit(_t(f"[código de salida: {rc}]", f"[exit code: {rc}]"))
        if rc!=0:
            self._aborted=True; self._active=False; self.finished.emit(rc)
        else: QTimer.singleShot(10, self._next)

class EnvCore:
    def __init__(self, plugin_name):
        self.plugin_name=plugin_name
        self.profile_root=QgsApplication.qgisSettingsDirPath()
        #self.venv_path=os.path.join(self.profile_root,"python","venvs",plugin_name)
        plugin_dir = os.path.dirname(__file__)
        # PALMS_ENV_DIR: use an environment created elsewhere (tests, headless runs
        # from a source checkout, containers). Unset, it lives in the plugin folder.
        self.venv_path=(os.environ.get("PALMS_ENV_DIR")
                        or os.path.join(plugin_dir, "trained_models"))
        if platform.system().lower().startswith("win"):
            self.venv_python=os.path.join(self.venv_path,"Scripts","python.exe")
        else:
            self.venv_python=os.path.join(self.venv_path,"bin","python")
        os.makedirs(os.path.dirname(self.venv_path), exist_ok=True)

    def venv_site_packages(self):
        """site-packages del venv (Windows y POSIX)."""
        cands = glob.glob(os.path.join(self.venv_path, "Lib", "site-packages"))
        cands += glob.glob(os.path.join(self.venv_path, "lib", "python*", "site-packages"))
        return cands[0] if cands else ""

    def venv_exists(self):
        # No basta con python.exe: un intento fallido deja el interprete copiado pero
        # sin pip ni dependencias. El .pth del puente osgeo es el ultimo paso de la
        # preparacion, asi que marca un entorno realmente completo.
        if not os.path.exists(self.venv_python):
            return False
        sp = self.venv_site_packages()
        return bool(sp) and os.path.exists(os.path.join(sp, "osgeo_qgis.pth"))

    def bridge_osgeo_commands(self):
        """
        Crea un .pth en site-packages del venv apuntando al site-packages de QGIS
        para que 'from osgeo import gdal' funcione dentro del venv.
        Además, prueba la importación.
        """
        s = self.dll_snippet()
        # El .pth irá en el site-packages del venv (detectado en tiempo de ejecución)
        qgis_sp = self.qgis_site_packages().replace("\\", "/")

        # OJO: site.getsitepackages()[0] es la RAIZ del venv en Windows, y ahi los .pth
        # se ignoran (solo se procesan dentro de site-packages). sysconfig purelib da la
        # carpeta correcta en Windows y en POSIX.
        create_pth = (
            "import sys,os,sysconfig;"
            f"qgis_sp=r'{qgis_sp}';"
            "venv_sp = sysconfig.get_paths()['purelib'];"
            "os.makedirs(venv_sp, exist_ok=True);"
            "stale = os.path.join(sys.prefix, 'osgeo_qgis.pth');"
            "os.path.exists(stale) and os.remove(stale);"
            "pth = os.path.join(venv_sp, 'osgeo_qgis.pth');"
            "open(pth,'w',encoding='utf-8').write(qgis_sp + '\\n');"
            "print(" + repr(_t("Se escribió", "Wrote")) + ", pth)"
        )
        test_import = "import importlib; importlib.import_module('osgeo.gdal'); print('osgeo.gdal OK')"
        return [
            [ self.venv_python, "-c", s + "; " + create_pth ],
            [ self.venv_python, "-c", s + "; " + test_import ],
        ]

    def _python_version_of(self, exe):
        """'3.12' for a Python executable, or None when it cannot be run."""
        import subprocess  # nosec B404 - runs a Python interpreter found on this machine
        env = dict(os.environ)
        for name in ("PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP",
                     "PYTHONEXECUTABLE", "__PYVENV_LAUNCHER__"):
            env.pop(name, None)
        try:
            out = subprocess.run(  # nosec B603
                [exe, "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
                capture_output=True, text=True, timeout=30, env=env)
        except (OSError, subprocess.SubprocessError):
            return None
        return out.stdout.strip() if out.returncode == 0 else None

    def find_macos_python(self):
        """The Python that QGIS runs on macOS, or None.

        QGIS for macOS carries its own Python inside the application bundle, and
        sys.executable is the QGIS program, not that Python. The Python of the
        system (/usr/bin/python3, version 3.9) is another version: the libraries
        QGIS needs do not exist for it, and the GDAL of QGIS cannot be loaded in
        it. Only a Python of the same major.minor version as QGIS is accepted.
        """
        want = "%d.%d" % sys.version_info[:2]
        names = ["python" + want, "python3", "python"]
        folders = []
        for prefix in (sys.exec_prefix, getattr(sys, "base_exec_prefix", ""),
                       getattr(sys, "base_prefix", ""), sys.prefix):
            if prefix:
                folders.append(os.path.join(prefix, "bin"))
        exe_dir = os.path.dirname(sys.executable or "")
        contents = os.path.dirname(exe_dir)
        prefix = QgsApplication.prefixPath()
        for base in (exe_dir, prefix, contents):
            if base:
                folders += [base, os.path.join(base, "bin")]
        for base in (contents, prefix):
            if base:
                framework = os.path.join(base, "Frameworks")
                folders += [
                    os.path.join(base, "MacOS", "bin"),
                    os.path.join(framework, "bin"),
                    os.path.join(framework, "Python.framework", "Versions", want, "bin"),
                    os.path.join(framework, "Python.framework", "Versions", "Current", "bin"),
                    os.path.join(base, "Resources", "python", "bin"),
                ]
        candidates = [getattr(sys, "_base_executable", "") or ""]
        candidates += [os.path.join(folder, name) for folder in folders for name in names]
        # Last, a Python of the same version installed apart from QGIS.
        candidates += [shutil.which("python" + want) or "",
                       "/opt/homebrew/bin/python" + want, "/usr/local/bin/python" + want]
        seen = set()
        for exe in candidates:
            if not exe or exe in seen:
                continue
            seen.add(exe)
            if not os.path.basename(exe).lower().startswith("python"):
                continue
            if os.path.isfile(exe) and os.access(exe, os.X_OK):
                if self._python_version_of(exe) == want:
                    return exe
        return None

    def find_embedded_python(self):
        if sys.platform == "darwin":
            return self.find_macos_python()
        if os.name != "nt":
            # Linux: QGIS uses the Python of the system, there is none embedded.
            exe = sys.executable or ""
            if os.path.basename(exe).lower().startswith("python"):
                return exe
            return shutil.which("python3") or exe
        base=QgsApplication.prefixPath()
        apps_dir=os.path.abspath(os.path.join(base,".."))
        if os.path.isdir(apps_dir):
            for n in sorted(os.listdir(apps_dir)):
                if n.lower().startswith("python3"):
                    c=os.path.join(apps_dir,n,"python.exe")
                    if os.path.exists(c): return c
        return os.path.join(apps_dir,"Python39","python.exe")

    def _qgis_paths(self):
        if os.name != "nt":
            # Linux: the libraries are found by the system loader; no folders to add.
            return "", "", "", ""
        apps_dir=os.path.abspath(os.path.join(QgsApplication.prefixPath(),".."))
        bin_dir=os.path.abspath(os.path.join(apps_dir,"..","bin"))
        py_dir=None
        for n in os.listdir(apps_dir):
            if n.lower().startswith("python3"): py_dir=os.path.join(apps_dir,n); break
        if not py_dir: py_dir=os.path.join(apps_dir,"Python39")
        dlls_dir=os.path.join(py_dir,"DLLs"); qt_bin=os.path.join(apps_dir,"Qt5","bin")
        return bin_dir, py_dir, dlls_dir, qt_bin

    def build_env(self):
        bin_dir, py_dir, dlls_dir, qt_bin = self._qgis_paths()
        env = dict(os.environ)
        sep = ";" if os.name == "nt" else ":"
        qgis_sp = self.qgis_site_packages()
        env["QGIS_PY_SITE"] = qgis_sp
        # SOLO DLLs necesarias para SSL/Qt. NO metemos ...\apps\Python39 en PATH:
        prepend = [p for p in (bin_dir, dlls_dir, qt_bin) if os.path.isdir(p)]
        env["PATH"] = sep.join(prepend) + sep + env.get("PATH", "")

        # MUY IMPORTANTE: sin PYTHONHOME ni PYTHONPATH. QGIS los define apuntando a su
        # propio Python; heredarlas rompe el venv (ensurepip / pip fallan con exit 1).
        for _v in ("PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP",
                   "PYTHONEXECUTABLE", "__PYVENV_LAUNCHER__"):
            env.pop(_v, None)
        env["PYTHONNOUSERSITE"] = "1"
        # The isolated process has no QGIS to ask: it gets the language from here.
        env["PALMS_LANG"] = _language()
        if sys.platform == "darwin":
            # QGIS for macOS: the Python inside the application finds its standard
            # library only through PYTHONHOME (Contents/MacOS/python is a script that
            # sets it). The environment points to that Python directly, so without
            # the variable it stops with "No module named 'encodings'".
            home = getattr(sys, "base_prefix", "") or sys.prefix
            stdlib = os.path.join(home, "lib", "python%d.%d" % sys.version_info[:2])
            if os.path.isdir(stdlib):
                env["PYTHONHOME"] = home
                # The environment runs a copy of that Python (see _MACOS_OWN_PYTHON).
                # Only used when a library is not found where the program says.
                env["DYLD_FALLBACK_LIBRARY_PATH"] = os.pathsep.join(
                    [home, os.path.join(home, "lib"), "/usr/local/lib", "/usr/lib"])

        # Certificados para pip
        cand_cert = os.path.join(qgis_sp, "pip", "_vendor", "certifi", "cacert.pem")
        if os.path.exists(cand_cert):
            env["SSL_CERT_FILE"] = cand_cert
            env["PIP_CERT"] = cand_cert

        # Pip sin build isolation
        env["PIP_NO_BUILD_ISOLATION"] = "1"
        env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
        return env
    
    def models_dir(self):
        # PALMS_MODELS_DIR, then PALMS_ENV_DIR: same override as the environment.
        return (os.environ.get("PALMS_MODELS_DIR") or os.environ.get("PALMS_ENV_DIR")
                or os.path.join(os.path.dirname(__file__), "trained_models"))

    def _model_specs(self):
        """URLs y SHA-256 publicados en Releases (ajustalos cuando cambies version)."""
        base = "https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases/download/v1.0/"
        return {
            "deeplab": {
                "filename": "model_deeplabv3_segmentation_v1.onnx",
                "url": base + "model_deeplabv3_segmentation_v1.onnx",
                "sha256": "3d384dad78b36adeb4b4b5b4b191e7c2bda5d91c9153948780c7fa0ce31ec9bd",  # pragma: allowlist secret
                "compressed": False,   # True si subes .zip
            },
            "converted": {
                "filename": "model_dwt_instance_segmenetation_v1.onnx",
                "url": base + "model_dwt_instance_segmenetation_v1.onnx",
                "sha256": "e184b3ca942c2a0cc6117b8586342b715d161cf0beaac030122b5c5e6a676fe8",  # pragma: allowlist secret
                "compressed": False,   # True si subes .zip
            },
        }

    def models_ready(self):
        """
        Comprobacion barata (solo presencia y tamano) de que estan los .onnx. No calcula
        el SHA-256: eso son cientos de MB y esto se llama desde el hilo de la GUI; la
        verificacion completa la hace ensure_models en su propio hilo.
        """
        trained_dir = self.models_dir()
        for m in self._model_specs().values():
            dst = os.path.join(trained_dir, m["filename"])
            if not os.path.exists(dst) or os.path.getsize(dst) == 0:
                return False
        return True

    def ensure_models(self, log_cb=None, progress_cb=None, cancel_cb=None):
        """
        Verifica/descarga los modelos ONNX despues de crear el venv e instalar librerias.

        Es bloqueante y puede tardar minutos, asi que esta pensada para correr en un hilo
        aparte (ver ModelDownloadWorker): la descarga va por trozos, informa el avance con
        progress_cb(etiqueta, bytes_hechos, bytes_totales) y consulta cancel_cb() entre
        trozos. log_cb recibe los mensajes de texto. Devuelve True si todos los modelos
        quedaron verificados.
        """
        log = log_cb or (lambda m: print(m))
        progress = progress_cb or (lambda label, done, total: None)
        cancelled = cancel_cb or (lambda: False)

        trained_dir = self.models_dir()
        os.makedirs(trained_dir, exist_ok=True)

        # Timeout razonable para descargas
        socket.setdefaulttimeout(60)

        models = self._model_specs()

        CHUNK = 256 * 1024

        def _sha256(path, label):
            h = hashlib.sha256()
            total = os.path.getsize(path)
            done = 0
            with open(path, "rb") as f:
                while True:
                    if cancelled():
                        raise _Cancelled()
                    chunk = f.read(CHUNK)
                    if not chunk:
                        break
                    h.update(chunk)
                    done += len(chunk)
                    progress(_t("Verificando ", "Verifying ") + label, done, total)
            return h.hexdigest()

        def _download(url, dest, label):
            """Descarga a un .part y devuelve el SHA-256 calculado al vuelo."""
            tmp = dest + ".part"
            log(_t(f"⬇️  Descargando el modelo desde:\n{url}",
                   f"⬇️  Downloading model from:\n{url}"))
            h = hashlib.sha256()
            try:
                with _safe_urlopen(url) as r, open(tmp, "wb") as f:
                    total = int(r.headers.get("Content-Length") or 0)
                    done = 0
                    progress(_t("Descargando ", "Downloading ") + label, 0, total)
                    while True:
                        if cancelled():
                            raise _Cancelled()
                        chunk = r.read(CHUNK)
                        if not chunk:
                            break
                        f.write(chunk)
                        h.update(chunk)
                        done += len(chunk)
                        progress(_t("Descargando ", "Downloading ") + label, done, total)
                os.replace(tmp, dest)
                return h.hexdigest()
            except Exception as e:
                try:
                    if os.path.exists(tmp):
                        os.remove(tmp)
                except OSError:
                    pass
                if isinstance(e, _Cancelled):
                    raise
                log(_t(f"❌ Error al descargar el modelo: {e}",
                       f"❌ Error downloading model: {e}"))
                raise

        all_ok = True
        try:
            for key, m in models.items():
                dst = os.path.join(trained_dir, m["filename"])
                label = m["filename"]

                # Si ya existe y el hash coincide -> OK
                if os.path.exists(dst):
                    if _sha256(dst, label).lower() == m["sha256"].lower():
                        log(_t(f"✅ Modelo '{label}' verificado.", f"✅ Model '{label}' verified."))
                        continue
                    log(_t(f"⚠️  El hash de {label} no coincide; se descargará de nuevo.",
                           f"⚠️  Hash does not match for {label}; will be re-downloaded."))
                    try:
                        os.remove(dst)
                    except OSError:
                        pass

                # Descargar (zip o onnx directo)
                if m["compressed"]:
                    zip_dst = dst + ".zip"
                    _download(m["url"], zip_dst, label)
                    try:
                        with zipfile.ZipFile(zip_dst, "r") as z:
                            z.extractall(trained_dir)
                    finally:
                        try:
                            os.remove(zip_dst)
                        except OSError:
                            pass
                    digest = _sha256(dst, label) if os.path.exists(dst) else ""
                else:
                    # El hash se calcula durante la descarga: no hay segunda pasada al fichero.
                    digest = _download(m["url"], dst, label)

                # Verificacion final
                if os.path.exists(dst) and digest.lower() == m["sha256"].lower():
                    log(_t(f"✅ Modelo '{label}' descargado y verificado correctamente.",
                           f"✅ Model '{label}' downloaded and verified correctly."))
                else:
                    all_ok = False
                    try:
                        if os.path.exists(dst):
                            os.remove(dst)
                    except OSError:
                        pass
                    log(_t(f"❌ Falló la verificación SHA-256 de {label}",
                           f"❌ SHA-256 verification failed for {label}"))
        except _Cancelled:
            log(_t("🛑 Descarga de modelos cancelada por el usuario.",
                   "🛑 Model download cancelled by the user."))
            return False

        log(_t("📦 Verificación de modelos completada.",
               "📦 Model verification completed."))
        return all_ok

    def dll_snippet(self):
        if os.name != "nt":
            return "import os"      # os.add_dll_directory exists only on Windows
        bin_dir,py_dir,dlls_dir,_=self._qgis_paths()
        return f"import os; os.add_dll_directory(r'{bin_dir}'); os.add_dll_directory(r'{dlls_dir}')"

    # ------------------------------------------------------------------
    # numpy: el venv y QGIS comparten interprete a traves del puente osgeo,
    # asi que el _gdal_array de QGIS se carga dentro del venv. Ese .pyd esta
    # compilado contra una version concreta de numpy y no cruza el salto de
    # major: numpy 2 en el venv con un QGIS de numpy 1 revienta al importar
    # osgeo.gdal. QGIS 3.40 LTR trae numpy 1.26 y QGIS 3.44 trae numpy 2, de
    # modo que la version no se puede fijar a ciegas: se lee de QGIS.
    # ------------------------------------------------------------------

    @staticmethod
    def _read_numpy_version(site_packages):
        """Version de numpy en un site-packages, sin importarlo."""
        if not site_packages or not os.path.isdir(site_packages):
            return ""
        try:
            entries = sorted(os.listdir(site_packages))
        except OSError:
            return ""
        for name in entries:
            low = name.lower()
            for suffix in (".dist-info", ".egg-info"):
                if not (low.startswith("numpy-") and low.endswith(suffix)):
                    continue
                # El sufijo lleva guion, asi que hay que quitarlo antes de partir:
                # "numpy-1.26.4.dist-info".split("-")[1] daria "1.26.4.dist".
                parts = name[:-len(suffix)].split("-")
                if len(parts) > 1 and parts[1]:
                    return parts[1]
        version_py = os.path.join(site_packages, "numpy", "version.py")
        if os.path.exists(version_py):
            try:
                with open(version_py, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        stripped = line.strip()
                        if stripped.startswith("version") and "=" in stripped:
                            return stripped.split("=", 1)[1].strip().strip("\"'")
            except OSError:
                return ""
        return ""

    @staticmethod
    def _major(version):
        try:
            return int(str(version).split(".")[0])
        except (ValueError, IndexError):
            return 0

    def qgis_numpy_version(self):
        return self._read_numpy_version(self.qgis_site_packages())

    def venv_numpy_version(self):
        return self._read_numpy_version(self.venv_site_packages())

    def numpy_requirement(self):
        """Especificador de pip para numpy, atado al major que usa QGIS."""
        version = self.qgis_numpy_version()
        major = self._major(version)
        if major >= 2:
            return "numpy>={},<{}".format(major, major + 1)
        if major == 1:
            return "numpy=={}".format(version)
        return "numpy<3"

    def numpy_mismatch(self):
        """(version_venv, version_qgis) si los majors difieren; None si encajan.

        Devuelve None tambien cuando falta alguno de los dos datos: sin
        certeza es mejor dejar continuar que bloquear una ejecucion valida.
        """
        venv_version = self.venv_numpy_version()
        qgis_version = self.qgis_numpy_version()
        if not venv_version or not qgis_version:
            return None
        if self._major(venv_version) != self._major(qgis_version):
            return (venv_version, qgis_version)
        return None

    def lock_file(self):
        """El lock con las versiones probadas para este QGIS, o None si no hay.

        requirements/lock-numpy1.txt se probo con QGIS 3.40 y lock-numpy2.txt con
        QGIS 3.44, ambos con Python 3.12: las ruedas fijadas solo existen para esa
        version de Python. Fuera de ahi se vuelve a los rangos de siempre.
        """
        if sys.version_info[:2] != (3, 12):
            return None
        major = self._major(self.qgis_numpy_version())
        path = os.path.join(os.path.dirname(__file__), "requirements",
                            "lock-numpy{}.txt".format(major))
        return path if os.path.exists(path) else None

    def _pip_install_commands(self, force=False):
        """Los pasos de pip, con numpy fijado a lo que admite QGIS."""
        s = self.dll_snippet()
        req = self.numpy_requirement()
        extra = "'--force-reinstall'," if force else ""
        lock = self.lock_file()
        if lock:
            # Un solo paso: el lock fija todo lo demas, numpy va aparte porque
            # depende del QGIS concreto. Con lock se fija la version exacta de QGIS
            # y no solo el major: es la combinacion que se probo.
            qgis_numpy = self.qgis_numpy_version()
            if qgis_numpy:
                req = "numpy=={}".format(qgis_numpy)
            return [
                [self.venv_python, "-c",
                 s + "; import runpy, sys; "
                     "sys.argv=['pip','install','--only-binary=:all:'," + extra +
                     "'" + req + "','-r'," + repr(lock) + "]; "
                     "runpy.run_module('pip', run_name='__main__')"],
            ]
        return [
            [self.venv_python, "-c",
             s + "; import runpy, sys; "
                 "sys.argv=['pip','install','--only-binary=:all:'," + extra +
                 "'" + req + "','scipy>=1.11','matplotlib>=3.8',"
                 "'networkx>=3.0','pillow>=10','imageio','lazy_loader','packaging']; "
                 "runpy.run_module('pip', run_name='__main__')"],
            # numpy se repite aqui para que el resolutor no lo suba al instalar
            # scikit-image u onnxruntime.
            [self.venv_python, "-c",
             s + "; import runpy, sys; "
                 "sys.argv=['pip','install'," + extra +
                 "'" + req + "','scikit-image>=0.23.2','onnxruntime']; "
                 "runpy.run_module('pip', run_name='__main__')"],
        ]

    def dependency_stack_commands(self):
        host = self.find_embedded_python()
        s = self.dll_snippet()
        if not host:
            # macOS without the Python of QGIS: stop with the reason, and do not
            # build an environment on a Python of another version.
            want = "%d.%d" % sys.version_info[:2]
            message = (_t("No se encontró Python {v}. QGIS funciona con Python {v} y el "
                       "entorno necesita la misma versión. Se buscó dentro de la aplicación "
                       "QGIS ({exe}) y python{v} en el PATH.",
                          "Python {v} not found. QGIS runs on Python {v} and the "
                       "environment needs the same version. Looked inside the QGIS "
                       "application ({exe}) and for python{v} on the PATH.")).format(
                           v=want, exe=sys.executable)
            return [[shutil.which("python3") or "/usr/bin/python3", "-c",
                     "import sys; sys.exit({!r})".format(message)]]
        clean = []
        if os.name != "nt":
            # What a failed or older attempt left behind goes first: 'venv' keeps an
            # existing bin/python link, even one to a Python that no longer exists,
            # and such a link also stops QGIS from uninstalling the plugin. The
            # models, in the same folder, stay.
            clean = [[host, "-c",
                      "import os, shutil, sys\n"
                      "for name in ('bin', 'lib', 'lib64', 'include', 'pyvenv.cfg'):\n"
                      "    path = os.path.join(sys.argv[1], name)\n"
                      "    if os.path.islink(path) or os.path.isfile(path):\n"
                      "        os.remove(path)\n"
                      "    elif os.path.isdir(path):\n"
                      "        shutil.rmtree(path)\n",
                      self.venv_path]]
        own_python = []
        if sys.platform == "darwin":
            own_python = [[host, "-c", _MACOS_OWN_PYTHON, self.venv_path,
                           getattr(sys, "base_prefix", "") or sys.prefix]]
        return clean + [
            # --without-pip: 'venv' no lanza ensurepip internamente, de modo que un fallo
            # al instalar pip se ve en el paso siguiente con su mensaje real en el log.
            [host, "-m", "venv", "--without-pip", self.venv_path],
        ] + own_python + [
            [self.venv_python, "-m", "ensurepip", "--upgrade", "--default-pip"],
            [self.venv_python, "-c",
             s + "; import ssl, sys; "
                 "print('SSL OK:', hasattr(ssl,'OPENSSL_VERSION'), getattr(ssl,'OPENSSL_VERSION', None)); "
                 "sys.exit(0 if hasattr(ssl,'OPENSSL_VERSION') else 2)"],
        ] + self._pip_install_commands() + self.bridge_osgeo_commands()

    def repair_numpy_commands(self):
        """Reinstala el stack sobre un venv ya creado, con el numpy correcto."""
        return self._pip_install_commands(force=True) + self.bridge_osgeo_commands()

    def make_seq_runner(self, parent, log_slot):
        r=_SeqRunner(parent=parent, env_vars=self.build_env())
        r.log.connect(log_slot); return r

    def qgis_site_packages(self):
        r"""Devuelve la carpeta ...\apps\Python39\Lib\site-packages de QGIS."""
        if os.name != "nt":
            # Linux: the folder that holds the osgeo package QGIS itself uses
            # (/usr/lib/python3/dist-packages on Debian and Ubuntu).
            import osgeo
            return os.path.dirname(os.path.dirname(os.path.abspath(osgeo.__file__)))
        _, py_dir, _, _ = self._qgis_paths()
        return os.path.join(py_dir, "Lib", "site-packages")


 


class ModelDownloadWorker(QObject):
    """
    Ejecuta EnvCore.ensure_models en un hilo aparte para que el dialogo no se congele
    durante la descarga (los .onnx pesan cientos de MB). Se mueve a un QThread con
    moveToThread y se arranca conectando QThread.started a run().
    """
    log = pyqtSignal(str)
    progress = pyqtSignal(str, int, int)   # etiqueta, bytes hechos, bytes totales (0 = desconocido)
    finished = pyqtSignal(bool)

    def __init__(self, env, parent=None):
        super().__init__(parent)
        self._env = env
        self._cancel = False

    def cancel(self):
        """Se llama desde el hilo de la GUI; run() lo consulta entre trozos."""
        self._cancel = True

    def run(self):
        ok = False
        try:
            ok = self._env.ensure_models(
                log_cb=self.log.emit,
                progress_cb=lambda label, done, total: self.progress.emit(label, done, total),
                cancel_cb=lambda: self._cancel,
            )
        except Exception as e:
            self.log.emit(_t(f"❌ El paso de los modelos informó un error: {e}",
                             f"❌ Model step reported an error: {e}"))
            ok = False
        self.finished.emit(bool(ok))
