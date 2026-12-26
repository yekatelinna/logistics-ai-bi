import json
import re
import pymupdf as fitz  
from rapidocr_onnxruntime import RapidOCR
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import Literal

# Инициализируем OCR-движок один раз при запуске
ocr_engine = RapidOCR()

# Подключаемся к локальному серверу LM Studio
client = OpenAI(
    base_url="http://localhost:1234/v1",
    api_key="lm-studio"  # Для локального сервера подойдет любая строка
)

# 1. Описываем строгую схему данных (Pydantic), которую должен вернуть ИИ-агент
class DepartmentMetrics(BaseModel):
    department: Literal["ЖД-перевозки", "Автоперевозки", "Агентирование судов"]
    period: str = Field(description="Отчетный период, например: Ноябрь 2026")
    revenue_eur: float = Field(description="Общая выручка отдела в EUR")
    cost_eur: float = Field(description="Прямые расходы / себестоимость в EUR")
    gross_profit_eur: float = Field(description="Валовая прибыль (выручка минус расходы) в EUR")
    receivables_eur: float = Field(description="Дебиторская задолженность (неоплачено) в EUR")
    key_operational_metric: str = Field(description="Главный операционный показатель отдела с цифрами (например: 127 вагонов / 8170 т, или 142 рейса / 84500 км, или 2 судозахода)")
    risk_or_note: str = Field(description="Краткий вывод или проблема из отчета (штрафы за простой, рост топлива, долги)")

# 2. Функция умного чтения PDF (Текст + OCR для сканов)
def extract_text_from_pdf(pdf_path: str) -> tuple[str, str]:
    doc = fitz.open(pdf_path)
    full_text = []
    method_used = "Текстовый слой PDF"

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text().strip()

        # Если на странице меньше 50 символов — это скан, запускаем OCR
        if len(text) < 50:
            method_used = "OCR (распознавание скана)"
            # Рендерим страницу в картинку с высоким разрешением (200 DPI)
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
            
            ocr_result, _ = ocr_engine(img_bytes)
            if ocr_result:
                page_text = "\n".join([line[1] for line in ocr_result])
                full_text.append(page_text)
        else:
            full_text.append(text)

    return "\n".join(full_text), method_used

# 3. Агент-экстрактор: превращает сырой текст в чистый JSON
def parse_report_with_llm(raw_text: str, model_name: str = "local-model") -> dict:
    system_prompt = (
        "Ты — точный финансовый ИИ-аналитик транспортной компании. "
        "Твоя задача — извлечь ключевые финансовые и операционные показатели из текста отчета. "
        "Внимательно проверяй арифметику: gross_profit_eur = revenue_eur - cost_eur. "
        "Если текст распознан через OCR, аккуратно игнорируй случайные опечатки в буквах, но точно бери цифры."
    )

    try:
        # Основной способ: строгий структурированный вывод через Pydantic
        response = client.chat.completions.parse(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Извлеки данные из этого отчета:\n\n{raw_text}"}
            ],
            response_format=DepartmentMetrics,
            temperature=0.0
        )
        parsed_object = response.choices[0].message.parsed
        if parsed_object:
            return parsed_object.model_dump()
            
    except Exception:
        # Запасной способ, если модель в LM Studio не поддерживает structured outputs
        example_json = """{
  "department": "ЖД-перевозки",
  "period": "Ноябрь 2026",
  "revenue_eur": 0.0,
  "cost_eur": 0.0,
  "gross_profit_eur": 0.0,
  "receivables_eur": 0.0,
  "key_operational_metric": "текст с цифрами",
  "risk_or_note": "краткий вывод"
}"""
        fallback_prompt = (
            f"{system_prompt}\n"
            f"Верни ответ СТРОГО в виде валидного JSON без пояснений по этому шаблону:\n{example_json}"
        )
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {"role": "system", "content": fallback_prompt},
                {"role": "user", "content": f"Извлеки данные из этого отчета:\n\n{raw_text}"}
            ],
            temperature=0.0
        )
        content = response.choices[0].message.content or ""
        clean_text = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
        match = re.search(r"\{.*\}", clean_text, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Модель вернула некорректный ответ: {repr(content)}")
        return json.loads(match.group(0))

# Тестовый запуск на наших трех документах
if __name__ == "__main__":
    test_files = [
        "test_docs/rail_report_nov.pdf",
        "test_docs/truck_report_nov.pdf",
        "test_docs/ship_agency_scan_nov.pdf"
    ]

    for file_path in test_files:
        print(f"\n--- Обработка: {file_path} ---")
        text, method = extract_text_from_pdf(file_path)
        print(f"Метод чтения: {method}")
        
        structured_data = parse_report_with_llm(text)
        print(json.dumps(structured_data, indent=2, ensure_ascii=False))
