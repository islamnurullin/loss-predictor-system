from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List, Dict

from app.database import SessionLocal, Product, DemandForecast, Recommendation, Receipt, User
from app.forecast_engine import forecast_product, forecast_all_products
from app.recommendation_engine import generate_all_recommendations, apply_recommendation
from app.auth import get_current_active_user, role_required, authenticate_user, create_access_token

from fastapi_cache import FastAPICache
from fastapi_cache.decorator import cache
from fastapi_cache.backends.inmemory import InMemoryBackend

app = FastAPI(title="Loss Predictor System", description="Прогнозирование списаний в рознице")

@app.on_event("startup")
async def startup():
    FastAPICache.init(InMemoryBackend(), prefix="fastapi-cache")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==================== Публичные эндпоинты (без авторизации) ====================

@app.get("/")
def root():
    return {"message": "Loss Predictor System is running"}

@app.post("/token")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer", "role": user.role}

# ==================== Защищённые эндпоинты (требуют авторизации) ====================

@app.get("/users/me")
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    return {"username": current_user.username, "role": current_user.role}

@app.get("/forecast/{product_id}", dependencies=[Depends(role_required("manager"))])
@cache(expire=3600)
def get_forecast(product_id: int, horizon: int = 7):
    result = forecast_product(product_id, horizon)
    if 'error' in result:
        raise HTTPException(status_code=404, detail=result['error'])
    return result

@app.post("/forecast/all", dependencies=[Depends(role_required("admin"))])
def run_forecast_all(horizon: int = 7):
    results = forecast_all_products(horizon)
    return {"message": f"Прогнозы для {len(results)} товаров сохранены", "details": results}

@app.get("/products")
@cache(expire=600)
def list_products(db: Session = Depends(get_db)):
    # Можно оставить публичным или защитить
    products = db.query(Product).filter(Product.is_active == True).all()
    return [{"id": p.id, "name": p.name, "category": p.category} for p in products]

@app.post("/recommendations/generate", dependencies=[Depends(role_required("manager"))])
def generate_recommendations():
    result = generate_all_recommendations()
    return result

@app.get("/recommendations", dependencies=[Depends(role_required("manager"))])
def list_recommendations(db: Session = Depends(get_db), status: str = "pending"):
    recs = db.query(Recommendation).filter(Recommendation.status == status).all()
    return [
        {
            "id": r.id,
            "product_id": r.product_id,
            "product_name": r.product.name if r.product else None,
            "action_type": r.action_type,
            "discount_percent": r.discount_percent,
            "reason": r.reason,
            "created_at": r.created_at,
            "status": r.status
        }
        for r in recs
    ]

@app.post("/recommendations/{rec_id}/apply", dependencies=[Depends(role_required("manager"))])
async def mark_recommendation_applied(rec_id: int, user: str = "manager"):
    await FastAPICache.clear(namespace="fastapi-cache")
    result = apply_recommendation(rec_id, user)
    return result

@app.get("/dashboard", dependencies=[Depends(role_required("manager"))])
@cache(expire=60)
def dashboard_stats(db: Session = Depends(get_db)):
    soon_expiring = db.query(Receipt).filter(
        Receipt.expiry_date <= datetime.now() + timedelta(days=3),
        Receipt.expiry_date > datetime.now(),
        Receipt.is_completely_sold == False
    ).count()
    active_recs = db.query(Recommendation).filter(Recommendation.status == 'pending').count()
    products_count = db.query(Product).filter(Product.is_active == True).count()
    return {
        "products_active": products_count,
        "soon_expiring_batches": soon_expiring,
        "active_recommendations": active_recs
    }