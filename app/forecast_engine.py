# app/forecast_engine.py
from sqlalchemy import func
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.database import SessionLocal, Product, Sale, SaleItem, Receipt, DemandForecast
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
import warnings
warnings.filterwarnings('ignore')

def load_sales_history(product_id: int, days_back: int = 90, db: Session = None):
    """Загружает ежедневные продажи товара за указанное количество дней."""
    if db is None:
        db = SessionLocal()
        close_db = True
    else:
        close_db = False
    
    try:
        query = db.query(
            Sale.sale_date.label('date'),
            func.sum(SaleItem.quantity).label('quantity')
        ).join(SaleItem, SaleItem.sale_id == Sale.id)\
         .join(Receipt, Receipt.id == SaleItem.receipt_id)\
         .filter(Receipt.product_id == product_id)\
         .filter(Sale.sale_date >= datetime.now() - timedelta(days=days_back))\
         .group_by(func.date(Sale.sale_date))\
         .order_by('date')
        
        df = pd.read_sql(query.statement, db.bind)
        if df.empty:
            return pd.Series(dtype=float)
        df['date'] = pd.to_datetime(df['date'])
        df = df.set_index('date').asfreq('D', fill_value=0)
        return df['quantity']
    finally:
        if close_db:
            db.close()

def evaluate_models(train, test):
    """Сравнивает несколько моделей на тестовом периоде."""
    results = {}
    
    # 1. Экспоненциальное сглаживание (Holt-Winters)
    try:
        model_ets = ExponentialSmoothing(train, seasonal_periods=7, trend='add', seasonal='add')
        fit_ets = model_ets.fit()
        pred_ets = fit_ets.forecast(len(test))
        results['ETS'] = {
            'mae': mean_absolute_error(test, pred_ets),
            'rmse': np.sqrt(mean_squared_error(test, pred_ets)),
            'predictions': pred_ets,
            'model': fit_ets
        }
    except:
        results['ETS'] = None
    
    # 2. SARIMA (упрощённый, автоматический подбор параметров не делаем, используем фиксированные)
    try:
        model_sarima = SARIMAX(train, order=(1,1,1), seasonal_order=(1,1,1,7))
        fit_sarima = model_sarima.fit(disp=False)
        pred_sarima = fit_sarima.forecast(len(test))
        results['SARIMA'] = {
            'mae': mean_absolute_error(test, pred_sarima),
            'rmse': np.sqrt(mean_squared_error(test, pred_sarima)),
            'predictions': pred_sarima,
            'model': fit_sarima
        }
    except:
        results['SARIMA'] = None
    
    # Выбираем лучшую модель по MAE
    best_model = min([(k, v['mae']) for k, v in results.items() if v is not None], key=lambda x: x[1])
    return results, best_model[0]

def forecast_product(product_id: int, horizon: int = 7, use_best_model: bool = True):
    """
    Полный цикл прогнозирования для одного товара:
    - загружает историю (последние 90 дней)
    - разбивает на train (первые 70%) и test (30%)
    - сравнивает модели, выбирает лучшую
    - делает прогноз на horizon дней вперёд
    - сохраняет прогнозы в БД
    Возвращает словарь с результатами.
    """
    db = SessionLocal()
    try:
        # Загружаем историю
        series = load_sales_history(product_id, days_back=90, db=db)
        if series.empty or series.sum() == 0:
            return {'error': 'Нет данных о продажах для товара'}
        
        # Разбиение на train/test (последние 14 дней — тест)
        train = series[:-14]
        test = series[-14:]
        
        # Оцениваем модели
        results, best_name = evaluate_models(train, test)
        best = results[best_name]
        
        # Обучаем финальную модель на всех данных
        if best_name == 'ETS':
            final_model = ExponentialSmoothing(series, seasonal_periods=7, trend='add', seasonal='add')
            final_fit = final_model.fit()
            forecast = final_fit.forecast(horizon)
            model_used = 'ETS'
        else:  # SARIMA
            final_model = SARIMAX(series, order=(1,1,1), seasonal_order=(1,1,1,7))
            final_fit = final_model.fit(disp=False)
            forecast = final_fit.forecast(horizon)
            model_used = 'SARIMA'
        
        # Сохраняем прогнозы в БД (таблица DemandForecast)
        
        db.query(DemandForecast).filter(DemandForecast.product_id == product_id).delete()
        for i, qty in enumerate(forecast):
            target_date = datetime.now() + timedelta(days=i+1)
            forecast_record = DemandForecast(
                product_id=product_id,
                target_date=target_date,
                predicted_quantity=round(qty, 2),
                model_used=model_used,
                created_at=datetime.now()
            )
            db.add(forecast_record)
        db.commit()
        
        return {
            'product_id': product_id,
            'best_model': best_name,
            'test_mae': best['mae'],
            'test_rmse': best['rmse'],
            'forecast': forecast.tolist(),
            'forecast_dates': [(datetime.now() + timedelta(days=i+1)).strftime('%Y-%m-%d') for i in range(horizon)]
        }
    except Exception as e:
        db.rollback()
        return {'error': str(e)}
    finally:
        db.close()

def forecast_all_products(horizon: int = 7):
    """Прогноз для всех активных товаров."""
    db = SessionLocal()
    products = db.query(Product).filter(Product.is_active == True).all()
    results = []
    for prod in products:
        res = forecast_product(prod.id, horizon)
        results.append(res)
    return results