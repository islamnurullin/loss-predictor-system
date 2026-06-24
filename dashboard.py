import streamlit as st
import requests
import pandas as pd
import plotly.express as px
from datetime import datetime

API_URL = "http://localhost:8000"

# ==================== Кешируемые функции запросов к API ====================

@st.cache_data(ttl=300)  # Кеш на 5 минут
def get_products(token: str):
    """Получить список активных товаров."""
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(f"{API_URL}/products", headers=headers)
    if resp.status_code == 200:
        return resp.json()
    return []

@st.cache_data(ttl=3600)  # Кеш на 1 час
def get_forecast(token: str, product_id: int, horizon: int = 7):
    """Получить прогноз для товара."""
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(f"{API_URL}/forecast/{product_id}?horizon={horizon}", headers=headers)
    if resp.status_code == 200:
        return resp.json()
    return None

@st.cache_data(ttl=60)  # Кеш на 1 минуту
def get_recommendations(token: str):
    """Получить список активных рекомендаций."""
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(f"{API_URL}/recommendations", headers=headers)
    if resp.status_code == 200:
        return resp.json()
    return []

@st.cache_data(ttl=60)  # Кеш на 1 минуту
def get_dashboard(token: str):
    """Получить KPI для дашборда."""
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(f"{API_URL}/dashboard", headers=headers)
    if resp.status_code == 200:
        return resp.json()
    return {}

# ==================== Функции-обёртки без кеша (для изменяющих операций) ====================

def api_post(endpoint: str, token: str, data: dict = None):
    """POST-запрос без кеширования (для мутирующих операций)."""
    headers = {"Authorization": f"Bearer {token}"}
    return requests.post(f"{API_URL}{endpoint}", headers=headers, json=data)

# ==================== Интерфейс ====================

st.set_page_config(page_title="Loss Predictor", layout="wide")
st.title("📉 Система прогнозирования и сокращения списаний")

# Инициализация сессии
if "token" not in st.session_state:
    st.session_state.token = None

# ==================== Авторизация ====================

if not st.session_state.token:    
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.subheader("Авторизация")
        username = st.text_input("Логин")
        password = st.text_input("Пароль", type="password")
        if st.button("Войти"):
            resp = requests.post(
                f"{API_URL}/token",
                data={"username": username, "password": password}
            )
            if resp.status_code == 200:
                st.session_state.token = resp.json()["access_token"]
                st.cache_data.clear()  # Очищаем кеш при входе
                st.success("Успешный вход")
                st.rerun()
            else:
                st.error("Неверный логин или пароль")
        st.stop()

token = st.session_state.token

# ==================== Боковая панель ====================

st.sidebar.success("Вы вошли в систему")
if st.sidebar.button("Выйти"):
    st.cache_data.clear()  # Очищаем кеш при выходе
    st.session_state.token = None
    st.rerun()

# ==================== Вкладки ====================

tab1, tab2, tab3 = st.tabs(["📋 Рекомендации", "📈 Прогнозы", "📊 Дашборд KPI"])

# ---------- Вкладка 1: Рекомендации ----------
with tab1:
    st.header("Активные рекомендации")
    
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("🔄 Сгенерировать новые"):
            resp = api_post("/recommendations/generate", token)
            if resp.status_code == 200:
                st.cache_data.clear()  # Очищаем кеш после генерации
                st.success(resp.json().get("message", "Готово"))
                st.rerun()
            else:
                st.error("Ошибка генерации")
    
    recs = get_recommendations(token)
    if recs:
        for rec in recs:
            with st.container():
                col1, col2, col3 = st.columns([2, 2, 1])
                col1.write(f"**{rec['product_name']}**")
                col2.write(
                    f"{rec['action_type']} – {rec['reason']} (скидка {rec['discount_percent']}%)"
                    if rec['discount_percent']
                    else rec['reason']
                )
                if col3.button("✅ Выполнить", key=rec['id']):
                    apply_resp = api_post(f"/recommendations/{rec['id']}/apply", token)
                    if apply_resp.status_code == 200:
                        st.cache_data.clear()  # Очищаем кеш после выполнения
                        st.success("Отмечено выполнено")
                        st.rerun()
                    else:
                        st.error("Ошибка")
                st.divider()
    else:
        st.info("Нет активных рекомендаций")

# ---------- Вкладка 2: Прогнозы ----------
with tab2:
    st.header("Прогноз спроса")
    
    products = get_products(token)
    if products:
        product_names = {p["id"]: p["name"] for p in products}
        selected_id = st.selectbox(
            "Выберите товар",
            list(product_names.keys()),
            format_func=lambda x: product_names[x]
        )
        
        if st.button("Показать прогноз"):
            data = get_forecast(token, selected_id, horizon=7)
            if data:
                df = pd.DataFrame({
                    "Дата": data["forecast_dates"],
                    "Прогноз (кг)": data["forecast"]
                })
                st.dataframe(df, use_container_width=True)
                fig = px.line(
                    df,
                    x="Дата",
                    y="Прогноз (кг)",
                    title=f"Прогноз для {product_names[selected_id]}"
                )
                st.plotly_chart(fig, use_container_width=True)
                
                
            else:
                st.error("Ошибка получения прогноза")
    else:
        st.error("Не удалось загрузить список товаров")

# ---------- Вкладка 3: Дашборд KPI ----------
with tab3:
    st.header("Ключевые показатели")
    stats = get_dashboard(token)
    if stats:
        col1, col2, col3 = st.columns(3)
        col1.metric("Активных товаров", stats.get("products_active", 0))
        col2.metric(
            "Партий с истекающим сроком (≤3 дня)",
            stats.get("soon_expiring_batches", 0)
        )
        col3.metric(
            "Активных рекомендаций",
            stats.get("active_recommendations", 0)
        )
    else:
        st.error("Не удалось загрузить статистику")