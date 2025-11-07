import json


class MockModel:
    async def text_file_request(self, text, key):
        # Заглушка для тестирования
        print(f"Processing text file with key: {key}, text length: {len(text)}")
        return {"sample_field": "sample_value", "text_length": len(text)}

    async def process_images(self, image_paths):
        # Заглушка для тестирования
        print(f"Processing {len(image_paths)} images")
        return [f"Text from image {i}\n" for i in range(len(image_paths))]

    async def process_text(self, content):
        doc = """{"dog_numb": "123321", "sanctions": "sanction_1"}"""
        return json.loads(doc)
