import os
from pathlib import Path
import asyncio
import fitz
import time
import pandas as pd
import zipfile
import shutil
from validators.validators import is_valid_document
from typing import List, Optional


class PathMaker:
    def __init__(self, path: Path, validator, error_maker=False) -> None:
        self.path = path
        self.files_to_process = []
        self.validator = validator

    def process_zip(self, file: Path) -> Path:
        with zipfile.ZipFile(file) as zf:
            unzip_path = (file.parent / file.stem).resolve()
            zf.extractall(unzip_path)
            return unzip_path

    def make_path(self, path, validator) -> Optional[Path]:
        try:
            for file in path.iterdir():
                if file.is_dir():
                    result = self.make_path(file, validator)
                    if result is not None:
                        return result
                elif file.is_file() and file.suffix == ".zip":
                    unzip_folder = self.process_zip(file)
                    try:
                        result = self.make_path(unzip_folder, validator)
                        if result is not None:
                            return result
                    except Exception:
                        pass
                    # finally:
                    #     shutil.rmtree(unzip_folder, ignore_errors=True)
                elif file.is_file() and file.suffix.lower() in [".pdf", ".docx"]:
                    if validator(file):
                        return file
        except (OSError, PermissionError, RuntimeError) as e:
            pass
        return None

    def main_process_folders(self) -> List[Path]:
        print("START MAIN PROCESS FOLDERS")
        self.files_to_process = []
        for folder in self.path.iterdir():
            if folder.is_dir():
                file = self.make_path(folder, self.validator)
                if file is not None:
                    self.files_to_process.append(file)
        return self.files_to_process
