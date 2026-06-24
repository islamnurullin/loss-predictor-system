# app/recommendation_engine.py
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta
from app.database import Product, Receipt, Recommendation, DemandForecast, SaleItem, SessionLocal

def calculate_current_stock(product_id: int, db: Session) -> float:
    total_received = db.query(func.sum(Receipt.quantity)).filter(Receipt.product_id == product_id).scalar() or 0
    total_sold = db.query(func.sum(SaleItem.quantity)).join(Receipt).filter(Receipt.product_id == product_id).scalar() or 0
    return total_received - total_sold

def get_expiring_batches(product_id: int, days_threshold: int, db: Session):
    today = datetime.now()
    expiry_limit = today + timedelta(days=days_threshold)
    batches = db.query(Receipt).filter(
        Receipt.product_id == product_id,
        Receipt.expiry_date <= expiry_limit,
        Receipt.expiry_date > today,
        Receipt.is_completely_sold == False
    ).all()
    return batches

def generate_recommendations_for_product(product_id: int, db: Session):
    created_recs = []
    stock = calculate_current_stock(product_id, db)
    if stock <= 0:
        return created_recs

    forecast_data = db.query(DemandForecast).filter(
        DemandForecast.product_id == product_id,
        DemandForecast.target_date >= datetime.now(),
        DemandForecast.target_date <= datetime.now() + timedelta(days=3)
    ).order_by(DemandForecast.target_date).all()
    if not forecast_data:
        return created_recs
    total_forecast = sum(f.predicted_quantity for f in forecast_data)

    expiring_batches = get_expiring_batches(product_id, 3, db)
    for batch in expiring_batches:
        existing = db.query(Recommendation).filter(
            Recommendation.receipt_id == batch.id,
            Recommendation.status == 'pending'
        ).first()
        if existing:
            continue
        days_left = (batch.expiry_date - datetime.now()).days
        sold_qty = db.query(func.sum(SaleItem.quantity)).filter(SaleItem.receipt_id == batch.id).scalar() or 0
        remaining_in_batch = batch.quantity - sold_qty
        if remaining_in_batch <= 0:
            continue

        action_type = None
        discount = None
        
        reason = ""
        if days_left <= 1:
            action_type = "discount"
            discount = 50
            reason = f"Истекает завтра, остаток {round(remaining_in_batch,2)} кг"
        elif days_left <= 3 and remaining_in_batch > total_forecast * 0.5:
            action_type = "discount"
            discount = 30
            reason = f"Истекает через {days_left} дня, остаток превышает спрос"
        else:
            action_type = "relocate"
            reason = f"Рекомендуется выложить на переднюю полку, срок {days_left} дня"

        rec = Recommendation(
            product_id=product_id,
            receipt_id=batch.id,
            action_type=action_type,
            discount_percent=discount,
            reason=reason,
            status="pending"
        )
        db.add(rec)
        created_recs.append(rec)
    db.commit()
    return created_recs

def generate_all_recommendations():
    db = SessionLocal()
    try:
        products = db.query(Product).filter(Product.is_active == True).all()
        total_recs = 0
        for product in products:
            recs = generate_recommendations_for_product(product.id, db)
            total_recs += len(recs)
        return {"message": f"Сгенерировано {total_recs} рекомендаций"}
    finally:
        db.close()


def apply_recommendation(rec_id: int, user: str = "system"):
    """Отметить рекомендацию как выполненную."""
    db = SessionLocal()
    try:
        rec = db.query(Recommendation).filter(Recommendation.id == rec_id).first()
        if not rec:
            return {"error": "Рекомендация не найдена"}
        rec.status = "applied"
        rec.executed_at = datetime.now()
        rec.executed_by = user
        db.commit()
        return {"message": f"Рекомендация {rec_id} выполнена пользователем {user}"}
    finally:
        db.close()