import os
import streamlit as st
import pandas as pd
import plotly.express as px
from extractor2 import extract_text_from_pdf, parse_report_with_llm, ask_bi_analyst

st.set_page_config(page_title="Logistics AI BI Analyst", page_icon="🚢", layout="wide")

st.title("🚢 ИИ-аналитик транспортной компании (BI + OCR)")
st.markdown("Автоматический сбор финансовой и оперативной отчетности из PDF и сканов по отделам: **ЖД**, **Авто** и **Агентирование судов**.")

# Инициализируем хранилище данных в сессии браузера
if "reports_data" not in st.session_state:
    st.session_state["reports_data"] = []

# Боковая панель: загрузка данных
with st.sidebar:
    st.header("📂 Источники данных")
    
    if st.button("🚀 Загрузить тестовые PDF (Ноябрь 2026)", use_container_width=True):
        test_files = [
            "test_docs/rail_report_nov.pdf",
            "test_docs/truck_report_nov.pdf",
            "test_docs/ship_agency_scan_nov.pdf"
        ]
        results = []
        with st.spinner("Агенты читают PDF, запускают OCR и считают метрики..."):
            for path in test_files:
                if os.path.exists(path):
                    raw_text, method = extract_text_from_pdf(path)
                    parsed = parse_report_with_llm(raw_text)
                    parsed["file_name"] = os.path.basename(path)
                    parsed["read_method"] = method
                    results.append(parsed)
        st.session_state["reports_data"] = results
        st.success("Тестовые отчеты обработаны!")

    st.divider()
    uploaded_files = st.file_uploader(
        "Или загрузите свои PDF / сканы отчетов",
        type=["pdf"],
        accept_multiple_files=True
    )

    if uploaded_files and st.button("📊 Обработать загруженные файлы", use_container_width=True):
        results = []
        with st.spinner("Распознавание текста (OCR) и извлечение показателей..."):
            for up_file in uploaded_files:
                raw_text, method = extract_text_from_pdf(up_file.read())
                parsed = parse_report_with_llm(raw_text)
                parsed["file_name"] = up_file.name
                parsed["read_method"] = method
                results.append(parsed)
        st.session_state["reports_data"] = results
        st.success(f"Обработано файлов: {len(results)}")

# Основная область: отображение BI-аналитики
data = st.session_state["reports_data"]

if not data:
    st.info("👈 Нажмите **«Загрузить тестовые PDF»** в меню слева или перетащите свои документы в формате PDF, чтобы построить отчет.")
else:
    df = pd.DataFrame(data)
    df["margin_pct"] = (df["gross_profit_eur"] / df["revenue_eur"] * 100).round(1)

    # 1. Верхние карточки KPI
    total_rev = df["revenue_eur"].sum()
    total_cost = df["cost_eur"].sum()
    total_profit = df["gross_profit_eur"].sum()
    total_rec = df["receivables_eur"].sum()
    avg_margin = (total_profit / total_rev * 100) if total_rev > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Общая выручка", f"{total_rev:,.0f} €")
    col2.metric("Валовая прибыль", f"{total_profit:,.0f} €", f"Маржа {avg_margin:.1f}%")
    col3.metric("Прямые расходы", f"{total_cost:,.0f} €")
    col4.metric("Дебиторская задолженность", f"{total_rec:,.0f} €", delta_color="inverse")

    st.divider()

    # 2. Графики
    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.subheader("Финансовые показатели по отделам (EUR)")
        df_melted = df.melt(
            id_vars=["department"],
            value_vars=["revenue_eur", "cost_eur", "gross_profit_eur"],
            var_name="Показатель",
            value_name="Сумма (EUR)"
        )
        name_map = {
            "revenue_eur": "Выручка",
            "cost_eur": "Расходы",
            "gross_profit_eur": "Валовая прибыль"
        }
        df_melted["Показатель"] = df_melted["Показатель"].map(name_map)
        fig_bar = px.bar(
            df_melted,
            x="department",
            y="Сумма (EUR)",
            color="Показатель",
            barmode="group",
            text_auto=".2s",
            color_discrete_sequence=["#2E86C1", "#E74C3C", "#2ECC71"]
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with chart_col2:
        st.subheader("Доля отделов в валовой прибыли")
        fig_pie = px.pie(
            df,
            values="gross_profit_eur",
            names="department",
            hole=0.45,
            color_discrete_sequence=px.colors.qualitative.Set2
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    # 3. Сводная управленческая таблица
    st.subheader("📋 Сводная таблица по отделам")
    display_df = df[[
        "department", "period", "revenue_eur", "cost_eur",
        "gross_profit_eur", "margin_pct", "receivables_eur",
        "key_operational_metric", "risk_or_note", "read_method"
    ]].rename(columns={
        "department": "Отдел",
        "period": "Период",
        "revenue_eur": "Выручка (€)",
        "cost_eur": "Расходы (€)",
        "gross_profit_eur": "Прибыль (€)",
        "margin_pct": "Маржа (%)",
        "receivables_eur": "Дебиторка (€)",
        "key_operational_metric": "Операционные KPI",
        "risk_or_note": "Заметки и риски",
        "read_method": "Метод чтения"
    })
    st.dataframe(display_df, use_container_width=True, hide_index=True)

    st.divider()

    # 4. Чат с ИИ-аналитиком
    st.subheader("💬 Задать вопрос ИИ-аналитику по этим данным")
    user_q = st.text_input(
        "Например: Сделай краткий вывод для директора, какой отдел сработал хуже всего и почему?",
        placeholder="Введите ваш вопрос..."
    )
    if user_q:
        with st.spinner("Аналитик изучает цифры..."):
            answer = ask_bi_analyst(user_q, data)
            st.markdown(answer)