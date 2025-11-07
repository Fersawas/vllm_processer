import asyncio

# from openai import AsyncOpenAI
import base64
import fitz
from pathlib import Path
from PIL import Image
import io
import os
import re
import zipfile
import time
import pandas as pd

# Импорты закомментированы, так как файлы могут отсутствовать
# from model import Model
# from vllm_server import vllm_server_mngr


class PathMaker:
    def __init__(self, dog_path, spec_path, udp_path, model, error_marker=False):
        self.dog_path = dog_path
        self.spec_path = spec_path
        self.udp_path = udp_path
        self.all_paths = {
            "dog": self.dog_path,
            "udp": self.udp_path,
            "spec": self.spec_path,
        }
        self.model = model
        self.SCAN = 0
        self.taked_files = 0
        self.TEXT = 0
        self.dog_text_files = []
        self.spec_text_files = []
        self.udp_text_files = []

        self.to_pandas_dog = []
        self.to_pandas_spec = []
        self.to_pandas_udp = []
        self.zdp_list = []
        self.error_marker = error_marker

    @property
    def dog_path(self):
        return self._dog_path

    @dog_path.setter
    def dog_path(self, dog_path):
        path = Path(dog_path)
        if not path.exists():
            print("HERE IS A PROBLEM WITH DOG_PATH")
            raise FileNotFoundError(f"No such directory {dog_path}")
        self._dog_path = path

    @property
    def spec_path(self):
        return self._spec_path

    @spec_path.setter
    def spec_path(self, spec_path):
        path = Path(spec_path)
        if not path.exists():
            print("HERE IS A PROBLEM WITH SPEC_PATH")
            raise FileNotFoundError(f"No such directory {spec_path}")
        self._spec_path = path

    @property
    def udp_path(self):
        return self._udp_path

    @udp_path.setter
    def udp_path(self, udp_path):
        path = Path(udp_path)
        if not path.exists():
            print("HERE IS A PROBLEM WITH UDP_PATH")
            raise FileNotFoundError(f"No such directory {udp_path}")
        self._udp_path = path

    async def analyze_document_type(self, content):
        if not content or len(content.strip()) == 0:
            return False
        clean_text = content.strip()
        text_length = len(clean_text)

        word_count = len(re.findall(r"\b\w+\b", clean_text))
        line_count = len(clean_text.split("\n"))
        avg_word_length = text_length / max(word_count, 1)

        is_scan = (
            text_length < 100
            or word_count < 20
            or (line_count > 50 and word_count < 100)
            or avg_word_length > 15
        )
        return is_scan

    async def check_pdf_skan_or_not(self, doc):
        content = ""
        for page in doc:
            page_text = page.get_text()
            content += page_text + "\n"
        return await self.analyze_document_type(content)

    def validate_pdf(self, file, len_):
        if len_ <= 25:
            to_remeber = file.as_posix().split("/")[-1] + "\n"
            with open("maybe_specs.txt", "a") as file:
                file.write(to_remeber)
                return False
        return True

    async def process_pdf_file(self, file, key):
        print()
        print(f"process file {file}")
        try:
            doc = fitz.open(file)
            print()
            validation = self.validate_pdf(file, len(doc))
            validation = True
            if validation:
                check_scan = await self.check_pdf_skan_or_not(doc)
                check_scan = True  # Принудительно отключаем проверку скана

                if check_scan:
                    self.SCAN += 1
                    print(f"SCAN - {file}")
                    temp_folder = file.parent / Path(
                        f"temp_images_{file.name.split('.')[0]}"
                    )
                    temp_folder.mkdir(exist_ok=True)
                    await self.process_scan_pdf(doc, temp_folder, file)
                else:
                    self.TEXT += 1
                    print(f"TEXT - {file}")
                    text_file = self.create_text_file(file, doc)
                    if text_file:
                        match key:
                            case "dog":
                                self.dog_text_files.append(text_file)
                            case "spec":
                                self.spec_text_files.append(text_file)
                            case "udp":
                                self.udp_text_files.append(text_file)
        except Exception as e:
            print(f"CRITICAL ERROR {file}: {e}")
            return
        finally:
            if doc:
                doc.close()

    def check_zdp(self, file):
        zdp_match = re.search(r"ZDP\d+", file.as_posix())
        if zdp_match:
            zdp_name = zdp_match.group(0)
            if zdp_name not in self.zdp_list:
                self.zdp_list.append(zdp_name)
            return zdp_name
        return False

    def create_text_file(self, file, doc):
        # Создаем папку processed_dogs если её нет
        processed_dogs_dir = Path("processed_dogs")
        processed_dogs_dir.mkdir(exist_ok=True)

        file_name = file.name.split(".")[0]
        file_str = ""
        marker = self.check_zdp(file)

        # Упростим условие для тестирования
        if marker:  # Убрал условие с 'EDO_' для тестирования
            self.taked_files += 1
            for page in doc.pages():
                file_str += page.get_text()
            text_file = processed_dogs_dir / f"{marker}___{file_name}.txt"
            with open(text_file, "w", encoding="utf-8") as f:
                f.write(file_str)
            return str(text_file)
        return None

    async def start_process_text_files(self, key):
        iterations = (
            self.dog_text_files
            if key == "dog"
            else self.udp_text_files if key == "udp" else self.spec_text_files
        )
        for f in iterations:
            print(f"analysis {f}")
            try:
                with open(f, "r", encoding="utf-8") as file:
                    full_str = file.read()
                file_str = full_str[:-15000] if key == "dog" else full_str

                # Заглушка для model.text_file_request
                to_pandas = await self.model.text_file_request(file_str, key)

                if to_pandas:
                    match key:
                        case "dog":
                            self.to_pandas_dog.append([to_pandas, f])
                        case "spec":
                            self.to_pandas_spec.append([to_pandas, f])
                        case "udp":
                            self.to_pandas_udp.append([to_pandas, f])
            except Exception as e:
                print(f"Error processing file {f}: {e}")

    async def create_dataframe(self, key):
        # Создаем папку result_dog если её нет
        result_dog_dir = Path("result_dog")
        result_dog_dir.mkdir(exist_ok=True)

        res_list = []
        iterations = (
            self.to_pandas_dog
            if key == "dog"
            else self.to_pandas_udp if key == "udp" else self.to_pandas_spec
        )

        for el in iterations:
            if isinstance(el[0], list):
                for elem in el[0]:
                    if isinstance(elem, dict):
                        elem["dog_numb"] = str(el[1])
                res_list.extend(el[0])
            else:
                if isinstance(el[0], dict):
                    el[0]["dog_numb"] = str(el[1])
                    res_list.append(el[0])

        try:
            print(res_list)
            if res_list:
                df = pd.DataFrame(res_list)
                print(df.head())
                df.to_excel(f"result_dog/{key}_2_500.xlsx", index=False)
            else:
                print(f"No data to create DataFrame for {key}")
        except Exception as e:
            print(f"Error creating DataFrame for {key}: {e}")
            print(iterations)

    def create_images(self, doc, temp_folder):
        image_paths = []
        for page in doc:
            pix = page.get_pixmap(matrix=fitz.Matrix(450 / 72, 450 / 72))

            img_path = temp_folder / f"{page.number + 1:03d}.png"
            print(f"make image - {img_path}")
            pix.save(img_path)
            image_paths.append(img_path)

    async def process_scan_pdf(self, doc, temp_folder, file):
        # Создаем папку new_txt_udp если её нет
        new_txt_udp_dir = Path("new_txt_udp")
        new_txt_udp_dir.mkdir(exist_ok=True)

        file_name = file.name.split(".")[0]
        marker = self.check_zdp(file)
        # any("EDO_" in part for part in file.parts) and marker
        if True:
            self.taked_files += 1
            print("process_scan_pdf")
            try:
                image_paths = self.create_images(doc, temp_folder)
                # Заглушка для model.process_images
                results = await self.model.process_images(image_paths)

                output_file = new_txt_udp_dir / (file_name + ".txt")

                with open(output_file, "w", encoding="utf-8") as output_text:
                    for res in results:
                        output_text.write(res)

                print(f"Created text file: {output_file}")
            except Exception as e:
                print("PROCESS SCAN PDF ERROR {file}: {e}")
            finally:
                # Очистка временных файлов
                for temp_file in temp_folder.glob("*"):
                    if temp_file.is_file() and temp_file.suffix.lower() in [
                        ".png",
                        ".jpg",
                    ]:
                        print(f"DELETE {temp_file}")
                        temp_file.unlink()

            try:
                temp_folder.rmdir()
            except OSError:
                print(f"Could not remove directory {temp_folder}")

    async def process_zip(self, file, key):
        loop = asyncio.get_running_loop()
        folder_name = await loop.run_in_executor(None, self._sync_extract, file)
        await self.process_folders(path=folder_name, key=key)

    def _sync_extract(self, file):
        with zipfile.ZipFile(file) as zf:
            print(f"extracted zip archive {file}")
            folder_name = file.name.split(".")[0]
            save_path = (file.parent / folder_name).resolve()
            zf.extractall(save_path)
            return save_path

    async def process_folders(self, key, path=None):
        if path is None:
            return

        for object in path.iterdir():
            if object.is_file() and object.suffix.lower() == ".pdf":
                await self.process_pdf_file(object, key)
            elif object.is_file() and object.suffix == ".zip":
                await self.process_zip(object, key)
            elif object.is_dir():
                await self.process_folders(path=object, key=key)

    async def make_scans_process(self):
        if self.error_marker:
            self.error_marker_process()

        for key, value in self.all_paths.items():
            if key == "dog":  # Обрабатываем только dog для тестирования
                print("START MAKE DOG")
                print(key)
                try:
                    await self.process_folders(key=key, path=value)
                    await self.start_process_text_files(key)
                    await self.create_dataframe(key)
                except Exception as e:
                    print(f"Error processing {key}: {e}")

        self.save_processed_files()

    async def create_text_spec_upd(self):
        if self.error_marker:
            self.error_marker_process()

        for key, value in self.all_paths.items():
            if key == "spec":  # Обрабатываем только dog для тестирования
                print("START MAKE SPEC OR UPD")
                print(key)
                try:
                    await self.process_folders(key=key, path=value)
                except Exception as e:
                    print(f"Error processing {key}: {e}")

    async def process_clear_spec_upd(self):
        if self.error_marker:
            self.error_marker_process()

        for key, value in self.all_paths.items():
            if key == "spec":
                print("START MAKE SCANS")
                try:
                    await self.kalovichok(value)
                    await self.start_process_text_files(key)
                    await self.create_dataframe(key)
                except Exception as e:
                    self.save_processed_files()
                    await self.create_dataframe(key)

    def save_processed_files(self):
        processed_files = ",".join(self.zdp_list)
        with open("PROCESSED_FILES.txt", "w", encoding="utf-8") as file:
            file.write(processed_files)
        print("PROCESSED FILE SAVED")

    def error_marker_process(self):
        if Path("PROCESSED_FILES.txt").exists():
            with open("PROCESSED_FILES.txt", "r", encoding="utf-8") as file:
                f = file.read()
                self.zdp_list.extend(f.split(","))

    async def kalovichok(self, path):
        for file in path.iterdir():
            if file.as_posix().endswith("txt"):
                self.spec_text_files.append(file)


# Заглушка для класса Model
class MockModel:
    async def text_file_request(self, text, key):
        # Заглушка для тестирования
        print(f"Processing text file with key: {key}, text length: {len(text)}")
        return {"sample_field": "sample_value", "text_length": len(text)}

    async def process_images(self, image_paths):
        # Заглушка для тестирования
        print(f"Processing {len(image_paths)} images")
        return [f"Text from image {i}\n" for i in range(len(image_paths))]


# Функция для запуска
async def main():
    # Укажите свои пути к папкам
    dog_path = "./docs"  # Замените на ваш путь
    spec_path = "./docs"  # Замените на ваш путь
    udp_path = "./docs"  # Замените на ваш путь

    # Создаем необходимые папки если их нет
    for path in [dog_path, spec_path, udp_path]:
        Path(path).mkdir(exist_ok=True)

    # Используем заглушку модели
    model = MockModel()

    path_maker = PathMaker(dog_path, spec_path, udp_path, model)
    await path_maker.make_scans_process()


if __name__ == "__main__":
    # nest_asyncio.apply()  # Раскомментируйте если нужно
    asyncio.run(main())
