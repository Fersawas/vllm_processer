import streamlit as st
import asyncio
import pandas as pd
from pathlib import Path
import time
import os
from orchestra import Orchestra  # Импортируем класс Orchestra из отдельного файла
from validators.validators import file_validator, is_valid_document


def get_directories(path):
    """Получает список подкаталогов в указанной директории"""
    try:
        p = Path(path)
        if p.exists():
            return [d.name for d in p.iterdir() if d.is_dir()]
        else:
            return []
    except:
        return []


def main():
    st.set_page_config(layout="wide", page_title="Орекстартор")

    # Боковая панель для настроек
    with st.sidebar:
        st.header("Настройки")

        # Выбор директории ввода
        st.subheader("Обрабатываемая папка")
        input_base_path = st.text_input("Base Input Path", value=".")
        input_dirs = get_directories(input_base_path)
        selected_input_dir = st.selectbox(
            "Выберите папку для обработки", options=input_dirs, index=None
        )

        # Выбор директории вывода
        st.subheader("Папка с результатми")
        output_base_path = st.text_input("Base Output Path", value=".")
        output_dirs = get_directories(output_base_path)
        selected_output_dir = st.selectbox(
            "Выберите куда сохранить результат", options=output_dirs, index=None
        )

        # Настройка batch_size
        st.subheader("Доп настройки")
        batch_size = st.number_input("размер батча", min_value=1, value=3, step=1)

        # Кнопка инициализации
        if st.button("Инициализация Оркестратора"):
            if selected_input_dir and selected_output_dir:
                input_path = Path(input_base_path) / selected_input_dir
                output_path = Path(output_base_path) / selected_output_dir
                orchestra = Orchestra(
                    path=str(input_path),
                    validator=is_valid_document,
                    file_validator=file_validator,
                    output_dir=str(output_path),
                )
                orchestra.batch_size = batch_size
                st.session_state.orchestra = orchestra
                st.success("Шайтан машина активирована")
            else:
                st.error("Please select both input and output directories!")

    # Центральная область для запуска и результатов
    st.header("Основное окно Оркестратора")

    # Кнопка запуска процесса
    if st.button("Запустить шайтан машину", key="process_btn"):
        if "orchestra" in st.session_state:
            orchestra = st.session_state.orchestra

            # Показываем прогресс
            progress_bar = st.progress(0)
            status_text = st.empty()

            status_text.text("Getting text folder and scans...")
            orchestra.get_txt_folder_and_scans()
            progress_bar.progress(33)

            status_text.text("Processing text documents in batches...")
            asyncio.run(orchestra.process_text_docs_batch())
            progress_bar.progress(66)

            status_text.text("Creating Excel file...")
            orchestra.create_excel()
            progress_bar.progress(100)

            st.success("Уххх готово, шо еще сказать!")

            # Сохраняем результаты в сессионное состояние
            st.session_state.processed_results = orchestra.to_dataframe_list
        else:
            st.error("Please initialize the Orchestra first!")

    # Отображение результатов
    if "processed_results" in st.session_state and st.session_state.processed_results:
        st.subheader("Results")
        df = pd.DataFrame(st.session_state.processed_results)
        st.dataframe(df, use_container_width=True)

        # Кнопка загрузки Excel файла
        excel_filename = f"result_P{time.strftime('%d_%m__%H_%M')}.xlsx"
        if Path(excel_filename).exists():
            with open(excel_filename, "rb") as f:
                st.download_button(
                    label="Download Excel Results",
                    data=f.read(),
                    file_name=excel_filename,
                    mime="application/vnd.ms-excel",
                )


if __name__ == "__main__":
    main()
