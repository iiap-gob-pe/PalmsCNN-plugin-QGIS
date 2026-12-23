# Instalación { #installation }

La instalación tiene dos pasos: el complemento en sí y luego, una sola vez, las bibliotecas y los modelos con los que funciona.

## Requisitos { #requirements }

| | Mínimo compatible | Probado |
|---|---|---|
| QGIS | 3.40 | 3.40.0, 3.40.11 LTR, 3.44.5 (Windows 11, [benchmark](reproducibility.md#benchmark)), 3.44.14 LTR, 3.44.16 (macOS) |
| Python | 3.12 (viene con QGIS) | 3.12.11, 3.12.12, 3.12.14 |
| Sistema operativo | Windows de 64 bits, Linux x86-64 o macOS en Apple Silicon | Windows 11 Home (builds 26200 y 26300), Windows 10 Pro (build 19045), Ubuntu 24.04 LTS, macOS 26.6 |
| Hardware | Cualquier CPU x86-64 o Apple Silicon; no se necesita GPU | Intel Core i9-13980HX con 16 GB de RAM; Intel Xeon E5-1620 v4 con 128 GB de RAM |
| Internet | Una sola vez, para instalar las bibliotecas y descargar los modelos | |

- **Memoria:** depende del tamaño del ortomosaico. Uno grande se procesa por partes automáticamente; también puede marcar *Optimizar el uso de memoria* (vea los [parámetros](usage.md#parameters)). Con 16 GB de RAM, el ortomosaico más grande probado tiene 683 megapíxeles; vea el [rendimiento](reproducibility.md#benchmark).
- **GPU:** la inferencia usa el proveedor de CPU de ONNX Runtime. Si hay una GPU, no se usa.
- **Linux:** probado en Ubuntu 24.04 con QGIS 3.44.14 desde la imagen de contenedor oficial `qgis/qgis`, sin pantalla: el entorno se crea, las pruebas pasan y el ejemplo da los mismos conteos y áreas que en Windows. En Debian y Ubuntu, instale primero el paquete `python3-venv` (`sudo apt install python3-venv`); el entorno aislado lo necesita. Vea [Contenedor Docker](reproducibility.md#docker-container).
- **macOS:** probado en macOS 26.6 (Apple Silicon, M5) con QGIS 3.44.16: instalado desde el ZIP, el entorno se crea en aproximadamente un minuto y el ejemplo da los mismos conteos que en Windows. El equipo de prueba tenía las herramientas de línea de comandos de Xcode, que el complemento usa cuando prepara el entorno; instálelas con `xcode-select --install` si **Preparar entorno** informa que `install_name_tool` no está disponible y la ejecución falla a continuación. No se han probado los Mac con procesador Intel.

### Bibliotecas de Python { #python-libraries }

El complemento las instala en su propio entorno con **Preparar entorno**; no hay que instalar nada a mano.

| Biblioteca | Uso | Probada con QGIS 3.40.11 | Probada con QGIS 3.44.14 |
|---|---|---|---|
| ONNX Runtime | Ejecuta los dos modelos | 1.30.0 | 1.30.0 |
| scikit-image | Watershed y morfología de las copas | 0.26.0 | 0.26.0 |
| SciPy | Filtros de imagen y etiquetado | 1.17.1 | 1.18.1 |
| NumPy | Arreglos (la misma versión que el NumPy de QGIS) | 1.26.4 | 2.4.6 |
| GDAL | Lectura y escritura de rásteres (se toma de QGIS, no se instala) | la de QGIS | la de QGIS |

La lista completa de versiones probadas, con las dependencias indirectas, está en [`requirements/lock-numpy1.txt`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/requirements/lock-numpy1.txt) (QGIS 3.40) y [`requirements/lock-numpy2.txt`](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/requirements/lock-numpy2.txt) (QGIS 3.44). El complemento elige el archivo que corresponde al NumPy del QGIS en uso.

## 1. Instalar el complemento { #1-install-the-plugin }

### Desde el repositorio de complementos de QGIS { #from-the-qgis-plugin-repository }

1. Instale QGIS 3.40 o posterior desde [qgis.org](https://qgis.org/download/).
2. En QGIS, abra **Plugins > Manage and Install Plugins**.
3. Busque **PalmsCNN** y haga clic en **Install Plugin**.

### Desde un archivo ZIP { #from-a-zip-file }

Use esta opción en una computadora que no pueda acceder al repositorio de complementos, o para instalar una versión específica.

1. Descargue `deteccion_de_palmeras-<version>.zip` desde la [página del complemento](https://plugins.qgis.org/plugins/deteccion_de_palmeras/) o desde las [versiones publicadas](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases) del repositorio.
2. En QGIS, abra **Plugins > Manage and Install Plugins > Install from ZIP**.
3. Elija el archivo y haga clic en **Install Plugin**. Acepte la advertencia de seguridad.

### Comprobar que está instalado { #check-that-it-is-installed }

- Aparece un ícono de palmera en la barra de herramientas, y **Plugins > Palmeras > Detección de palmeras** en el menú.
- **PalmsCNN - Palm Tree Detection RPAs** aparece en la **Processing Toolbox** (**Processing > Toolbox**).
- El complemento figura en **Plugins > Manage and Install Plugins > Installed**.

## 2. Preparar el entorno { #2-prepare-the-environment }

Los modelos necesitan bibliotecas que QGIS no incluye (ONNX Runtime, scikit-image, SciPy). El complemento las instala en un entorno virtual aislado propio, de modo que el Python de QGIS queda tal como está. Esto requiere acceso a Internet y se hace una sola vez.

1. Haga clic en el ícono de palmera de la barra de herramientas. La primera vez se abre el diálogo **Dependencias de palmeras**.

    ![El diálogo de dependencias antes de que exista el entorno](images/ui_dependencies.png)

2. Haga clic en **Preparar entorno**. El registro muestra cada paso:
    - se crea el entorno virtual;
    - se instalan las bibliotecas, en las versiones con las que se probó el complemento;
    - se descargan los dos modelos ONNX (unos 160 MB) y se verifican mediante SHA-256.

3. Espere los mensajes *Entorno configurado correctamente* y *Verificación de modelos completada*. Esto toma unos minutos, según la conexión.
4. Haga clic en **Cerrar**. Se abre el diálogo del algoritmo y el complemento está listo.

El entorno y los modelos se guardan en la carpeta `trained_models` del complemento y se reutilizan en todas las sesiones posteriores. Si algo falla en este paso, vea [Solución de problemas](troubleshooting.md#installing-the-environment).

!!! note "Actualización del complemento"
    Actualizar o reinstalar el complemento reemplaza su carpeta, y con ella el entorno. Después de una actualización, haga clic en el ícono de palmera y nuevamente en **Preparar entorno**.

## Instalar desde el código fuente { #install-from-source }

Para desarrolladores:

```bash
git clone https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS.git
cd PalmsCNN-plugin-QGIS
python scripts/package_plugin.py    # writes dist/deteccion_de_palmeras-<version>.zip
```

Instale el ZIP resultante como se indicó arriba. Vea [Desarrolladores](developers.md) para conocer la estructura del código.
