import os
import json
import re
import pymupdf
from rapidocr_onnxruntime import RapidOCR
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import Literal, Union

ocr_engine = RapidOCR()

# Настройка подключения: берем из переменных окружения (для облака) или используем локальный LM Studio
API_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:1234/v1")
API_KEY = os.getenv("LLM_API_KEY", "lm-studio")
MODEL_NAME = os.getenv("LLM_MODEL_NAME", "local-model")

client = OpenAI(base_url=API_BASE_URL, api_key=API_KEY)

class DepartmentMetrics(BaseModel):
    department: Literal["ЖД-перевозки", "Автоперевозки", "Агентирование судов"]
    period: str = Field(description="Отчетный период, например: Ноябрь 2026")
    revenue_eur: float = Field(description="Общая выручка отдела в EUR")
    cost_eur: float = Field(description="Прямые расходы / себестоимость в EUR")
    gross_profit_eur: float = Field(description="Валовая прибыль (выручка минус расходы) в EUR")
    receivables_eur: float = Field(description="Дебиторская задолженность (неоплачено) в EUR")
    key_operational_metric: str = Field(description="Главный операционный показатель отдела с цифрами")
    risk_or_note: str = Field(description="Краткий вывод или проблема из отчета")

def extract_text_from_pdf(source: Union[str, bytes]) -> tuple[str, str]:
    if isinstance(source, bytes):
        doc = pymupdf.open(stream=source, filetype="pdf")
    else:
        doc = pymupdf.open(source)

    full_text = []
    method_used = "Текстовый слой PDF"

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text().strip()

        if len(text) < 50:
            method_used = "OCR (скан)"
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
            ocr_result, _ = ocr_engine(img_bytes)
            if ocr_result:
                page_text = "\n".join([line[1] for line in ocr_result])
                full_text.append(page_text)
        else:
            full_text.append(text)

    return "\n".join(full_text), method_used

def parse_report_with_llm(raw_text: str) -> dict:
    system_prompt = (
        "Ты — точный финансовый ИИ-аналитик транспортной компании. "
        "Извлеки ключевые показатели из отчета. Проверяй арифметику: gross_profit_eur = revenue_eur - cost_eur. "
        "Если текст после OCR, игнорируй опечатки в словах, но точно сохраняй цифры."
    )

    try:
        # Основной надежный способ через Pydantic
        response = client.chat.completions.parse(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Отчет:\n\n{raw_text}"}
            ],
            response_format=DepartmentMetrics,
            temperature=0.0
        )
        parsed_object = response.choices[0].message.parsed
        if parsed_object:
            return parsed_object.model_dump()

    except Exception:
        # Запасной способ с наглядным примером JSON, если модель в LM Studio не поддерживает .parse()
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
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": fallback_prompt},
                {"role": "user", "content": f"Отчет:\n\n{raw_text}"}
            ],
            temperature=0.0
        )
        content = response.choices[0].message.content or ""
        clean_text = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
        match = re.search(r"\{.*\}", clean_text, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Модель вернула некорректный ответ: {repr(content)}")
        return json.loads(match.group(0))

def ask_bi_analyst(question: str, context_data: list[dict]) -> str:
    system_prompt = (
        "Ты — директор по аналитике (BI) в транспортно-логистической компании (ЖД, авто, судовое агентирование). "
        "Отвечай на вопросы руководства четко, структурированно и с опорой ТОЛЬКО на предоставленные JSON-данные. "
        "Приводи точные цифры в EUR, считай доли и маржинальность, подсвечивай операционные риски."
    )
    user_prompt = f"Данные по отделам:\n{json.dumps(context_data, ensure_ascii=False, indent=2)}\n\nВопрос руководства: {question}"

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2
    )
    return response.choices[0].message.content