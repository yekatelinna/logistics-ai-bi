import os
import random
from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# Создаем папку для тестовых документов
os.makedirs("test_docs", exist_ok=True)

FONT_PATH = r"C:\Windows\Fonts\arial.ttf"
FONT_BOLD_PATH = r"C:\Windows\Fonts\arialbd.ttf"

def create_base_pdf():
    pdf = FPDF()
    pdf.add_page()
    pdf.add_font("ArialRus", "", FONT_PATH)
    pdf.add_font("ArialRus", "B", FONT_BOLD_PATH)
    return pdf

# 1. ОТЧЕТ ЖД-ОТДЕЛА (текстовый PDF)
def generate_rail_pdf():
    pdf = create_base_pdf()
    pdf.set_font("ArialRus", "B", 14)
    pdf.cell(0, 10, "ОПЕРАТИВНО-ФИНАНСОВЫЙ ОТЧЕТ: ЖД-ПЕРЕВОЗКИ (Ноябрь 2026)", ln=True)
    pdf.set_font("ArialRus", "", 10)
    pdf.cell(0, 8, "Отдел: Железнодорожная логистика | Валюта: EUR | Статус: Утвержден", ln=True)
    pdf.ln(5)

    headers = ["Маршрут", "Вагоны/TEU", "Тоннаж (т)", "Простои (сут)", "Выручка", "Расходы (Тариф)"]
    rows = [
        ["Мууга - Тарту", "45 / 90 TEU", "2 850", "2 (штраф 400)", "68 400", "49 200"],
        ["Силламяэ - Валга", "30 / 60 TEU", "1 920", "0", "45 100", "31 800"],
        ["Палдиски - Нарва", "52 / 104 TEU", "3 400", "5 (штраф 1100)", "81 500", "62 400"],
    ]

    col_widths = [40, 28, 25, 35, 30, 32]
    pdf.set_font("ArialRus", "B", 9)
    for i, h in enumerate(headers):
        pdf.cell(col_widths[i], 8, h, border=1)
    pdf.ln()

    pdf.set_font("ArialRus", "", 9)
    for row in rows:
        for i, item in enumerate(row):
            pdf.cell(col_widths[i], 8, item, border=1)
        pdf.ln()

    pdf.ln(6)
    pdf.set_font("ArialRus", "B", 10)
    pdf.cell(0, 8, "ИТОГО ПО ОТДЕЛУ: Выручка: 195 000 EUR | Расходы: 143 400 EUR | Дебиторка: 18 500 EUR", ln=True)
    pdf.output("test_docs/rail_report_nov.pdf")

# 2. ОТЧЕТ АВТООТДЕЛА (текстовый PDF)
def generate_truck_pdf():
    pdf = create_base_pdf()
    pdf.set_font("ArialRus", "B", 14)
    pdf.cell(0, 10, "СВОДКА ПО АВТОПЕРЕВОЗКАМ (FTL/LTL) - Ноябрь 2026", ln=True)
    pdf.set_font("ArialRus", "", 10)
    pdf.cell(0, 8, "Отдел: Международные и региональные автоперевозки | Валюта: EUR", ln=True)
    pdf.ln(5)

    lines = [
        "1. Выполнено рейсов (FTL): 142 рейса | Общий пробег: 84 500 км",
        "2. Перевезено грузов: 2 640 тонн | Средняя ставка: 1.85 EUR/км",
        "3. Выручка по выставленным счетам: 156 325 EUR (оплачено 132 000 EUR, долг 24 325 EUR)",
        "4. Прямые расходы: 128 900 EUR (в т.ч. топливо 54 200 EUR, платные дороги 11 400 EUR)",
        "5. Примечание: В ноябре выросли цены на дизель на 4.2%, что снизило маржу на рейсах в Польшу."
    ]
    for line in lines:
        pdf.cell(0, 8, line, ln=True)

    pdf.output("test_docs/truck_report_nov.pdf")

# 3. ИМИТАЦИЯ СКАНА: АГЕНТИРОВАНИЕ СУДОВ (картинка внутри PDF для теста OCR)
def generate_ship_agency_scan_pdf():
    width, height = 1240, 1754  # Формат A4 при 150 DPI
    img = Image.new("RGB", (width, height), color=(248, 246, 240))  # Слегка желтоватая бумага
    draw = ImageDraw.Draw(img)

    font_title = ImageFont.truetype(FONT_BOLD_PATH, 32)
    font_text = ImageFont.truetype(FONT_PATH, 24)

    text_lines = [
        "FINAL DISBURSEMENT ACCOUNT (FDA) / СВОДКА АГЕНТИРОВАНИЯ",
        "Порт: Мууга / Таллинн | Период: Ноябрь 2026",
        "---------------------------------------------------------------------",
        "Судно 1: m/v BALTIC STAR (Судозаход #104, стоянка 48 часов)",
        "   - Портовые и лоцманские сборы: 18 400 EUR",
        "   - Буксирные услуги: 6 200 EUR",
        "   - Агентское вознаграждение (Agency Fee): 3 500 EUR",
        "   - Итого по счету (FDA): 28 100 EUR (Оплачено судовладельцем)",
        "",
        "Судно 2: m/v NORDIC WIND (Судозаход #105, стоянка 72 часа)",
        "   - Портовые и лоцманские сборы: 24 900 EUR",
        "   - Буксирные услуги и швартовка: 8 100 EUR",
        "   - Агентское вознаграждение (Agency Fee): 4 200 EUR",
        "   - Итого по счету (FDA): 37 200 EUR (Ожидается оплата: 12 000 EUR)",
        "---------------------------------------------------------------------",
        "ВСЕГО ПО ОТДЕЛУ АГЕНТИРОВАНИЯ СУДОВ:",
        "Общая сумма счетов (Выручка): 65 300 EUR | Прямые портовые расходы: 57 600 EUR",
        "Чистый доход отдела (Agency Fee): 7 700 EUR | Дебиторская задолженность: 12 000 EUR"
    ]

    y = 100
    for i, line in enumerate(text_lines):
        font = font_title if i == 0 else font_text
        draw.text((80, y), line, fill=(35, 35, 40), font=font)
        y += 55

    # Добавляем шум (точки) и легкий наклон, как при реальном сканировании
    for _ in range(3500):
        rx = random.randint(0, width - 1)
        ry = random.randint(0, height - 1)
        draw.point((rx, ry), fill=(150, 150, 150))

    img = img.rotate(-1.2, resample=Image.BICUBIC, expand=False, fillcolor=(248, 246, 240))
    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))

    temp_img = "test_docs/temp_scan.png"
    img.save(temp_img)

    pdf = FPDF()
    pdf.add_page()
    pdf.image(temp_img, x=0, y=0, w=210, h=297)
    pdf.output("test_docs/ship_agency_scan_nov.pdf")
    os.remove(temp_img)

if __name__ == "__main__":
    generate_rail_pdf()
    generate_truck_pdf()
    generate_ship_agency_scan_pdf()
    print("Готово! 3 тестовых PDF созданы в папке test_docs.")