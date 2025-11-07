import fitz
from pathlib import Path
import os
from PIL import Image
import io
import os
import base64
import shutil


class ImageProcessor:
    def create_images(self, file, temp_folder):
        image_paths = []
        with fitz.open(file) as doc:
            for page in doc:
                pix = page.get_pixmap(matrix=fitz.Matrix(450 / 72, 450 / 72))

                img_path = temp_folder / f"{page.number + 1:03d}.png"
                print(f"make image - {img_path}")
                pix.save(img_path)
                image_paths.append(img_path)
        return image_paths

    async def process_scan(self, file):
        temp_folder = file.parent / Path(f"temp_images_{file.stem}")
        temp_folder.mkdir(exist_ok=True)
        image_paths = self.create_images(file, temp_folder)
        return image_paths, temp_folder

    async def remove_created_images(self, temp_folder):
        shutil.rmtree(temp_folder, ignore_errors=True)
