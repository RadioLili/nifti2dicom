import os
import numpy as np
import nibabel as nib
import pydicom
from pydicom import dcmread
from pydicom.uid import generate_uid, ExplicitVRLittleEndian, SecondaryCaptureImageStorage
import matplotlib
matplotlib.use('Agg')  # backend fijado ANTES de importar pyplot (evita crash headless)
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.backends.backend_agg import FigureCanvasAgg
from scipy.ndimage import distance_transform_edt
from PIL import Image, ImageDraw, ImageFont

class ImageProcessor:
    """Maneja la carga y el procesamiento volumétrico de NIfTI."""
    def __init__(self, img_path, mask_path):
        """
        img_path: str, localización de la imagen anatomica en formato nifti
        mask_path: str, localización de la mascara con los z score alineada con la imagen anatómica en formato nifti
        """
        self.img_nii = nib.as_closest_canonical(nib.load(img_path))
        self.mask_nii = nib.as_closest_canonical(nib.load(mask_path))
        self.img_data = self.img_nii.get_fdata()
        self.mask_raw = self.mask_nii.get_fdata()
        self.header = self.img_nii.header
        self.affine = self.img_nii.affine

    def get_normalized_img(self):
        """
        Normalización de los valores para la fusión de las mascaras 
        """
        return (self.img_data - self.img_data.min()) / (self.img_data.max() - self.img_data.min() + 1e-8)

    def get_smoothed_mask_data(self, vmin):
        """
        evalaución morfológica de los contornos para realizar suavizado de la mascara
        """
        binary_mask = (self.mask_raw >= vmin).astype(float)
        dt_3d = distance_transform_edt(binary_mask)
        dt_smooth = dt_3d / dt_3d.max() if dt_3d.max() > 0 else dt_3d
        
        # Filtrar valores superores a 2.3 para el colormap
        filtered_mask = np.where(self.mask_raw >= vmin, self.mask_raw, 0)
        return filtered_mask, dt_smooth

class VisualRenderer:
    """Maneja la fusión de imágenes y elementos gráficos (texto, leyendas)."""
    @staticmethod
    def create_colorbar(vmin, vmax, cmap_name, target_height):
        """ Metodo para la creación e inserción de la barra de escala de referencia"""
        reduced_height = target_height / 2
        fig, ax = plt.subplots(figsize=(0.6, reduced_height / 100), dpi=100, facecolor='black')
        fig.subplots_adjust(left=0.05, right=0.25, top=0.90, bottom=0.10)
        
        norm = mcolors.Normalize(vmin=vmin, vmax=vmax)
        cb = plt.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap_name), 
                          cax=ax, orientation='vertical', ticks=[vmin, vmax])
        ax.tick_params(labelsize=8, colors='white', length=5, width=0.8)
        cb.outline.set_edgecolor('white')
        ax.set_yticklabels([f"{vmin:.1f}", f"{vmax:.1f}"])
        
        canvas = FigureCanvasAgg(fig)
        canvas.draw()
        rgb_array = np.asarray(canvas.buffer_rgba())[:, :, :3]
        plt.close(fig)
        
        img_bar = Image.fromarray(rgb_array)
        method = Image.Resampling.LANCZOS if hasattr(Image, 'Resampling') else Image.ANTIALIAS
        new_w = int(img_bar.width * (reduced_height / img_bar.height))
        img_bar = img_bar.resize((new_w, int(reduced_height)), method)
        
        full_canvas = Image.new('RGB', (new_w, target_height), color='black')
        full_canvas.paste(img_bar, (0, (target_height - int(reduced_height)) // 2))
        return np.array(full_canvas)

    @staticmethod
    def overlay_text(image_array, text):
        """ Metodo para la creación del texto de referencia"""
        img = Image.fromarray(image_array)
        width, height = img.size
        top_margin = 25
        new_img = Image.new('RGB', (width, height + top_margin), color='black')
        new_img.paste(img, (0, top_margin))
        draw = ImageDraw.Draw(new_img)
        try:
            font = ImageFont.truetype("arial.ttf", 10)
        except:
            font = ImageFont.load_default()
        
        bbox = draw.textbbox((0, 0), text, font=font)
        w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((width - w) / 2, (top_margin - h) / 2), text, fill="white", font=font)
        return np.array(new_img)

class DicomExporter:
    """Orquestador para exportar el flujo a DICOM."""
    def __init__(self, dicom_ref_path, output_dir):
        # VALIDACIÓN 1: ¿Existe el archivo?
        if not dicom_ref_path or not os.path.exists(dicom_ref_path):
            raise FileNotFoundError(f"El archivo DICOM de referencia no fue proporcionado o no existe: {dicom_ref_path}")

        self.ref_dcm = dcmread(dicom_ref_path)
        
        # VALIDACIÓN 2: ¿Tiene AccessionNumber?
        # Usamos .get() para evitar que el código explote si la etiqueta no existe
        acc_number = self.ref_dcm.get("AccessionNumber", None)
        if not acc_number or str(acc_number).strip() == "":
            raise ValueError("El archivo DICOM de referencia no contiene un 'AccessionNumber'. El proceso no puede continuar.")

        self.output_dir = output_dir
        if not os.path.exists(output_dir): 
            os.makedirs(output_dir)
            
        self.series_uid = generate_uid()
        self.study_uid = self.ref_dcm.get("StudyInstanceUID", generate_uid())

    def convert(self, processor, custom_text, mask_vmin=2.3, alpha_base=0.6):
        """ Metodo para la creación y almacenamiento en dormato DICOM de la imagen fusionada con el texto y la barra de color"""
        img_norm = processor.get_normalized_img()
        mask_vals, dt_weights = processor.get_smoothed_mask_data(mask_vmin)
        mask_vmax = mask_vals.max() if mask_vals.max() > mask_vmin else mask_vmin * 3
        
        norm = mcolors.Normalize(vmin=mask_vmin, vmax=mask_vmax)
        cm = plt.get_cmap('jet')

        for i in range(processor.img_data.shape[2]):
            # 1. Fusionar Capas
            slice_gray = img_norm[:, :, i]
            slice_mask = mask_vals[:, :, i]
            slice_weight = dt_weights[:, :, i]
            
            bg_rgb = np.stack([slice_gray] * 3, axis=-1)
            mask_rgb = cm(norm(slice_mask))[:, :, :3]
            
            combined = bg_rgb.copy()
            idx = slice_mask > 0
            alpha = alpha_base * slice_weight[idx]
            
            for c in range(3):
                combined[idx, c] = (1 - alpha) * bg_rgb[idx, c] + alpha * mask_rgb[idx, c]
            
            # 2. Orientación Axial
            pixel_slice = np.fliplr(np.flipud(np.transpose(combined, (1, 0, 2))))
            pixel_slice = (pixel_slice * 255).astype(np.uint8)
            
            # 3. Elementos Visuales (Barra + Texto)
            cb_img = VisualRenderer.create_colorbar(mask_vmin, mask_vmax, 'jet', pixel_slice.shape[0])
            final_data = VisualRenderer.overlay_text(np.concatenate([pixel_slice, cb_img], axis=1), custom_text)

            # 4. Creación de Archivo DICOM
            self._save_slice(final_data, i, processor, custom_text)

        print(f"Exportación completada en: {self.output_dir}")

    def _save_slice(self, pixel_array, index, processor, text):
        # 1. Crear meta información del archivo
        file_meta = pydicom.dataset.FileMetaDataset()
        file_meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
        file_meta.MediaStorageSOPInstanceUID = generate_uid() 
        file_meta.TransferSyntaxUID = ExplicitVRLittleEndian
        file_meta.ImplementationClassUID = generate_uid()

        # 2. Crear el FileDataset (Solo UNA vez)
        ds = pydicom.dataset.FileDataset(
            None, 
            {}, 
            file_meta=file_meta, 
            preamble=b"\0" * 128
        )
        
        # === MÓDULO SOP COMMON (Obligatorio para PACS) ===
        ds.SOPClassUID = file_meta.MediaStorageSOPClassUID
        ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID

        # === MÓDULO DE EQUIPO (Requerido para Captura Secundaria) ===
        ds.Manufacturer = "MediAnalytica_Tool"
        ds.ConversionType = "SYN"  # Imagen sintética o derivada

        # === DATOS DEL PACIENTE Y ESTUDIO ===
        ds.PatientName = self.ref_dcm.get("PatientName", "Anonymized")
        ds.PatientID = self.ref_dcm.get("PatientID", "000000")
        ds.AccessionNumber = self.ref_dcm.get("AccessionNumber", "")
        ds.Modality = "SC"
        ds.ImageType = ["DERIVED", "SECONDARY"]
        ds.SeriesDescription = text
        ds.SeriesInstanceUID = self.series_uid
        ds.StudyInstanceUID = self.study_uid
        ds.InstanceNumber = index + 1
        
        # === CONFIGURACIÓN DE PÍXELES ===
        ds.SamplesPerPixel = 3
        ds.PhotometricInterpretation = "RGB"
        ds.Rows, ds.Columns = pixel_array.shape[0], pixel_array.shape[1]
        ds.BitsAllocated = 8
        ds.BitsStored = 8
        ds.HighBit = 7
        ds.PixelRepresentation = 0
        ds.PlanarConfiguration = 0
        
        # === GEOMETRÍA DE LA IMAGEN ===
        ds.PixelSpacing = [float(processor.header['pixdim'][2]), float(processor.header['pixdim'][1])]
        ds.SliceThickness = float(processor.header['pixdim'][3])
        
        pos = processor.affine @ np.array([0, 0, index, 1])
        ds.ImagePositionPatient = [float(pos[0]), float(pos[1]), float(pos[2])]
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]

        ds.PixelData = pixel_array.tobytes()

        # Guardar archivo
        ds.save_as(os.path.join(self.output_dir, f"slice_{index:03d}.dcm"))
