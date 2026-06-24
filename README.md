# Loss Predictor System

Информационная система для прогнозирования и сокращения списаний в розничной торговле.

## Технологии
- Python 3.12, FastAPI, Streamlit
- SQLite, SQLAlchemy
- Statsmodels (ETS, SARIMA), scikit-learn

## Запуск
1. Создать виртуальное окружение: `python -m venv venv`
2. Активировать: `venv\Scripts\activate` (Windows) или `source venv/bin/activate` (Linux/Mac)
3. Установить зависимости: `pip install -r requirements.txt`
4. Запустить сервер: `uvicorn app.main:app --reload`
5. Запустить дашборд: `streamlit run dashboard.py`


## Лицензия
MIT
