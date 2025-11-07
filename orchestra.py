from pathlib import Path
import asyncio
import time
import pandas as pd
from vllm_client.vll_client import MockModel
from filesystem.folders_processer import PathMaker
from filesystem.document_classifier import DocumentClassifier
from filesystem.images_processor import ImageProcessor
from config import BASE_TEXT_FOLDER, BASE_SCAN_FOLDER
from validators.validators import file_validator, is_valid_document


class Orchestra:
    def __init__(
        self,
        path,
        validator,
        file_validator,
        error_maker=False,
        scan_dir=BASE_SCAN_FOLDER,
        output_dir=BASE_TEXT_FOLDER,
    ) -> None:
        self.path_maker = PathMaker(Path(path), validator)
        self.vllm_client = MockModel()
        self.vllm_ocr = MockModel()
        self.scan_documents = []
        self.path = Path(path)
        self.error_maker = error_maker
        self.classifier = DocumentClassifier(
            output_dir=output_dir, file_validator=file_validator
        )
        self.image_processor = ImageProcessor()
        self.txt_dir = Path(output_dir)
        self.txt_dir.mkdir(exist_ok=True)
        self.batch_size = 3
        self.to_dataframe_list = []

    def get_txt_folder_and_scans(self) -> None:
        """
        Функция проходит по заданной директории и берет первый файл подходящий по
        валидации. Затем создает список файлов из документов сканов и директорию
        с текстовыми файлами (*.txt) из файлов не являющихся сканами.
        """
        try:
            files_to_process = self.path_maker.main_process_folders()
            self.scan_documents = self.classifier.main_checker(files_to_process)
        except Exception as e:
            print(e)

    async def make_scans_process(self):
        """
        Функция запускает обработку документов-сканов, отправляет в OCR и
        сохраняет текстовые документы в папку со всеми обрабатываемыми файлами
        """
        if self.scan_documents:
            for scan in self.scan_documents:
                image_paths, temp_folder = await self.image_processor.process_scan(scan)
                try:
                    text_content = await self.vllm_ocr.process_images(image_paths)
                    with open(f"{self.txt_dir}/{scan.stem}.txt", "w") as file:
                        file.write(text_content)
                finally:
                    self.image_processor.remove_created_images(temp_folder)

    async def process_text_docs_batch(self):
        """
        Функция батчами отправляет на анализ нейронке, файлы из
        директории с обработанными файлами .txt, размер батча
        определяется в init класса.
        """

        print("i am here in batch")
        text_files = list(Path(self.txt_dir).glob("*.txt"))

        if not text_files:
            return None
        for i in range(0, len(text_files), self.batch_size):
            batch = text_files[i : i + self.batch_size]
            tasks = []
            for file_path in batch:
                with open(file_path, "r") as f:
                    content = f.read()
                task = self.vllm_client.process_text(content)
                tasks.append(task)

            results = await asyncio.gather(*tasks)
            print("RESULTS")
            print(results)
            for result, file_path in zip(results, batch):
                try:
                    result["file_name"] = file_path.stem
                    self.to_dataframe_list.append(result)
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")

    def create_excel(self):
        """
        Создает excel файл из полученных результатов.
        """
        df = pd.DataFrame(self.to_dataframe_list)
        df.to_excel(f"result_P{time.strftime("%d_%m__%H_%M")}.xlsx", index=False)


async def main():

    orchestra = Orchestra(
        path="docs",
        validator=is_valid_document,
        file_validator=file_validator,
        output_dir="text_documents",
    )
    orchestra.get_txt_folder_and_scans()
    await orchestra.process_text_docs_batch()
    orchestra.create_excel()


if __name__ == "__main__":
    asyncio.run(main())
