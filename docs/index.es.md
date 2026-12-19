# PalmsCNN - Palm Tree Detection RPAs { #palmscnn-palm-tree-detection-rpas }

[![Versión 1.2.0](https://img.shields.io/badge/version-1.2.0-blue.svg)](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/releases)
[![QGIS 3.40 o posterior](https://img.shields.io/badge/QGIS-3.40%2B-green.svg)](https://qgis.org)
[![Licencia: GPL v3 o posterior](https://img.shields.io/badge/license-GPL%20v3%2B-blue.svg)](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS/blob/main/LICENSE)
[![Descargar desde el repositorio de complementos de QGIS](https://img.shields.io/badge/download-QGIS%20Plugin%20Repository-brightgreen.svg)](https://plugins.qgis.org/plugins/deteccion_de_palmeras/)
[![Probado en Windows, Linux y macOS](https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20macOS-informational.svg)](installation.md#requirements)
[![Código fuente en GitHub](https://img.shields.io/badge/source-GitHub-lightgrey.svg)](https://github.com/iiap-gob-pe/PalmsCNN-plugin-QGIS)
[![Modelos: Nature Communications](https://img.shields.io/badge/models-10.1038%2Fs41467--025--58358--5-orange.svg)](https://doi.org/10.1038/s41467-025-58358-5)

PalmsCNN es un complemento de QGIS que detecta y delimita tres especies de palmeras amazónicas en ortomosaicos RGB adquiridos con aeronaves pilotadas a distancia (RPA):

| Nombre científico | Nombre común (español / portugués) |
|---|---|
| *Mauritia flexuosa* | aguaje / buriti |
| *Euterpe precatoria* | huasaí / açaí |
| *Oenocarpus bataua* | ungurahui / patawa |

Solo necesita un ortomosaico RGB: ni bandas multiespectrales ni un modelo de altura del dosel.

![Un ortomosaico, la cobertura por especie y las copas individuales](images/examples/loreto_preview.jpg)

*De izquierda a derecha: el ortomosaico, la cobertura de cada especie y las copas individuales con su contorno y su centroide. El naranja es* M. flexuosa*, el cian* E. precatoria*, el magenta* O. bataua*. Este es el recorte de Loreto de los [ejemplos](examples.md).*

## Cómo funciona { #how-it-works }

Dos redes neuronales convolucionales en formato ONNX se ejecutan una después de la otra en la CPU:

1. La **segmentación semántica** (DeepLabv3) ubica dónde está cada especie.
2. La **segmentación de instancias** (Deep Watershed Transform) separa esa cobertura en copas individuales.

Luego el complemento escribe las copas como polígonos y puntos, con una tabla de atributos y un resumen de conteos y hectáreas por especie. Los modelos se describen en Tagle Casapia et al. (2025), [*Nature Communications*](https://doi.org/10.1038/s41467-025-58358-5).

![Arquitectura del complemento](images/architecture.svg)

## Características { #features }

- Se ejecuta desde la Caja de herramientas de Procesos de QGIS, por lo que puede usarse en modelos y en ejecuciones por lotes.
- Salidas ráster y vectoriales georreferenciadas, además de tablas CSV.
- Configura su propio entorno de Python con versiones probadas de las bibliotecas; el Python de QGIS no se modifica.
- Se ejecuta en la CPU. No se necesita GPU.
- Procesa ortomosaicos grandes por franjas cuando la memoria es escasa.

## Por dónde empezar { #where-to-start }

| Quiero... | Ir a |
|---|---|
| Instalar el complemento y sus bibliotecas | [Instalación](installation.md) |
| Ejecutarlo por primera vez con datos de muestra | [Inicio rápido](quickstart.md) |
| Saber qué necesitan mis imágenes y qué significa cada salida | [Entrada, parámetros y salidas](usage.md) |
| Ver resultados con imágenes reales | [Ejemplos](examples.md) |
| Saber hasta qué punto confiar en los conteos | [Exactitud y limitaciones](limitations.md) |
| Corregir un error | [Solución de problemas](troubleshooting.md) |

## Agradecimientos { #acknowledgements }

El complemento se desarrolló en el marco de los proyectos *"Supervisiones Optimizadas"* y *"New approaches to understand the state of biodiversity and contribute to social well-being: studying the distribution and degradation of Mauritia flexuosa in the Amazon"*, mediante la colaboración de OSINFOR, el IIAP, el SERNANP, la Universidad de Leeds, la Universidad de Brescia y la Universidad de Wageningen, con financiamiento del Newton Fund, la Embajada Británica en Lima, FONDECYT Perú, el programa Russell E. Train Education for Nature de WWF, GIZ y USAID.

Lo mantiene el Laboratorio de Inteligencia Artificial del programa BOSQUES, Instituto de Investigaciones de la Amazonía Peruana (IIAP), Iquitos, Perú.
