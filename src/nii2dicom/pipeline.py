import sys
from .core import ImageProcessor, DicomExporter, VisualRenderer
import os
import argparse

def run_pipeline(img_path, mask_path, ref_dicom, output_dir, texto_encabezado,
                  vmin=2.3, alpha_base=0.8):
    print("--- Pipeline de Conversión fMRI a DICOM ---")
    # Bug original: os.path.exists(None) crashea si output_dir no fue provisto.
    # Corrección: resolver default ANTES de validar existencia.
    output_dir = output_dir or os.path.dirname(img_path) or "."
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    # 1. Configuración de rutas (puedes usar inputs o variables fijas)
    config = {
        "img_path": img_path,
        "mask_path": mask_path,
        "ref_dicom": ref_dicom,
        "output_dir":output_dir,
    }

    # 2. Entrada del usuario
    if not texto_encabezado:
        texto_encabezado = "fMRI ANALYSIS RESULT"

    try:
        # 3. Inicializar Procesador de Imagen
        print("\n[1/3] Cargando volúmenes NIfTI...")
        processor = ImageProcessor(config["img_path"], config["mask_path"])

        # 4. Inicializar Exportador DICOM
        print("[2/3] Leyendo metadatos del DICOM de referencia...")
        exporter = DicomExporter(config["ref_dicom"], config["output_dir"])

        # 5. Ejecutar conversión
        print(f"[3/3] Procesando cortes y generando archivos en {config['output_dir']}...")
        exporter.convert(
            processor, 
            custom_text=texto_encabezado, 
            mask_vmin=vmin,   # Umbral estándar de Z-score
            alpha_base=alpha_base  # Opacidad de la máscara
        )

        print("\n✅ Proceso completado exitosamente.")

    except FileNotFoundError as e:
        print(f"\n❌ Error: No se encontró el archivo: {e.filename}")
    except Exception as e:
        print(f"\n❌ Ocurrió un error inesperado: {e}")

def main():
    parser = argparse.ArgumentParser(
        prog='nifti2dicom',
        description='Convierte archivo los archivos nifti de salida de FSL en dicom')

    parser.add_argument("--anat", required=True,
                         help="Ruta completa de la ubicación de la imagen anatómica de fmriprep")
    parser.add_argument("--mask", required=True,
                         help="Ruta completa de la ubicación de la imagen Z-stats")
    parser.add_argument("--dcmref", required=True,
                         help="Ruta completa de la imagen dicom de referencia")
    parser.add_argument("--outputdir", default=None,
                         help="Directorio de salida (default: mismo del input)")
    parser.add_argument("--text", default=None,
                         help="Nombre y texto de cabecera para la imagen generada")                 
    parser.add_argument("--vmin", default=2.3,
                         help="Valor minimo para el mapa estadístico")
    parser.add_argument("--alpha", default=0.95,
                         help="Transparencia de la mascara del mapa estadístico")           
    
    args = parser.parse_args()

    try:
        # Bug original: llamaba con args.dcmref duplicado en la posición de
        # output_dir, desplazando TODOS los argumentos subsiguientes
        # (texto_encabezado <- outputdir, vmin <- text, alpha_base <- vmin,
        # y sobraba args.alpha -> TypeError). Corregido al orden real de
        # run_pipeline(img, mask, ref_dicom, output_dir, texto, vmin, alpha).
        run_pipeline(
            args.anat, args.mask, args.dcmref, args.outputdir,
            args.text, float(args.vmin), float(args.alpha)
        )
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()