# fMRI to DICOM Fusion Tool 🧠☢️
Esta herramienta automatiza el flujo de trabajo para convertir resultados estadísticos de fMRI (como mapas de Z-stats de FSL) en una serie de imágenes DICOM fusionadas con su respectiva anatomía. Incluye técnicas avanzadas de procesamiento de imágenes como Transformada de Distancia 3D para bordes suavizados y elementos de visualización profesional.


## ✨ Características Principales
Suavizado 3D (Distance Transform): Aplica distance_transform_edt a la máscara para generar bordes orgánicos y evitar el aliasing pixelado en las zonas de activación.

Fusión de Capas: Superpone mapas paramétricos sobre imágenes anatómicas con control dinámico de transparencia (Alpha Blending).

Cumplimiento de Estándares Clínicos:

Valida la existencia del archivo DICOM de referencia.

Obligatoriedad de AccessionNumber: Asegura que los resultados puedan ser indexados correctamente en sistemas PACS/RIS.

Interfaz Visual Dinámica: Genera automáticamente una barra de escala de color (jet colormap) y encabezados de texto personalizados.

Exportación a DICOM SC: Crea una nueva serie de Secondary Capture preservando los metadatos esenciales del paciente (Nombre, ID, Estudio).


## 🛠️ Estructura del Proyecto
El proyecto sigue una arquitectura Orientada a Objetos (POO) para facilitar su mantenimiento:

### nii2dcm.py: Contiene el motor lógico.

- ImageProcessor: Maneja la carga de volúmenes NIfTI y normalización.

- VisualRenderer: Genera la barra de color y superposición de texto con Pillow.

- DicomExporter: Orquesta la creación del volumen fusionado y la escritura de archivos DICOM.

### pipeline.py: Interfaz de ejecución que gestiona las rutas, entradas de usuario y el manejo de errores del flujo.

## 🚀 Instalación

```bash
pip install git+https://github.com/RadioLili/nii2dicom.git
```

Modo desarrollo (repo clonado):

```bash
git clone https://github.com/RadioLili/nii2dicom.git
cd nii2dicom
pip install -e .
```

## ▶️ Uso

```bash
nifti2dicom \
  --anat sub-01_desc-preproc_T1w.nii.gz \
  --mask sub-01_task-visual_zstat1.nii.gz \
  --dcmref sub-01_ref.dcm \
  --outputdir ./out_dicom \
  --text "Mapeo Visual" \
  --vmin 2.3 \
  --alpha 0.8
```

## ⚠️ Requisitos del DICOM de Referencia
Para garantizar la integridad de los datos en entornos hospitalarios, el script fallará intencionalmente si:

El archivo DICOM de referencia no existe.

El archivo DICOM no contiene la etiqueta AccessionNumber, necesaria para la trazabilidad clínica.

## 🔧 Correcciones aplicadas en el empaquetado (v0.1.0)

- `pipeline.py`: la llamada a `run_pipeline` en `main()` pasaba `args.dcmref`
  duplicado en la posición de `output_dir`, desplazando todos los argumentos
  siguientes (bug de desalineación posicional). Corregido a mapeo explícito.
- `pipeline.py`: `os.path.exists(output_dir)` se evaluaba antes de resolver
  el valor por defecto, causando crash si `--outputdir` no se proporcionaba.
- `nii2dcm.py`: `matplotlib.use('Agg')` se declaraba después de importar
  `pyplot`; puede fallar en entornos headless/contenedores. Reordenado.
- Removidas rutas absolutas de paciente identificable del bloque `__main__`
  de ejemplo — riesgo de PHI en control de versiones.
