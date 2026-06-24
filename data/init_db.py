import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, Product, Supplier, Receipt, Sale, SaleItem
from datetime import datetime, timedelta
import random
import pandas as pd

def init_demo_data():
    db = SessionLocal()
    
    # 1. Добавляем поставщиков
    suppliers = [
        Supplier(name="Мясокомбинат №1", contact_person="Иванов И.И.", phone="+7-123-4567890"),
        Supplier(name="Фермерское хозяйство «Рассвет»", contact_person="Петрова А.С."),
        Supplier(name="Молочный завод «Веселый молочник»"),
    ]
    db.add_all(suppliers)
    db.commit()
    
    # 2. Добавляем товары (специфика мясного магазина)
    products_data = [
        {"name": "Говядина (вырезка)", "category": "мясо", "shelf_life_days": 5, "purchase_price": 350, "sale_price": 550},
        {"name": "Свинина (лопатка)", "category": "мясо", "shelf_life_days": 5, "purchase_price": 280, "sale_price": 450},
        {"name": "Куриное филе", "category": "птица", "shelf_life_days": 4, "purchase_price": 180, "sale_price": 300},
        {"name": "Фарш домашний", "category": "полуфабрикаты", "shelf_life_days": 2, "purchase_price": 250, "sale_price": 400},
        {"name": "Молоко 3.2%", "category": "молочка", "shelf_life_days": 7, "purchase_price": 45, "sale_price": 79},
        {"name": "Кефир 2.5%", "category": "молочка", "shelf_life_days": 7, "purchase_price": 55, "sale_price": 89},
    ]
    products = []
    for p in products_data:
        prod = Product(**p)
        db.add(prod)
        products.append(prod)
    db.commit()
    
    # 3. Генерируем поступления (партии) за последние 90 дней с разными датами
    start_date = datetime.now() - timedelta(days=90)
    random.seed(42)
    for product in products:
        # Каждые 3-7 дней поступает новая партия
        num_receipts = random.randint(15, 25)
        for _ in range(num_receipts):
            receipt_date = start_date + timedelta(days=random.randint(0, 89))
            quantity = random.uniform(10, 50) if product.category == "мясо" else random.uniform(20, 100)
            production_date = receipt_date - timedelta(days=random.randint(0, 2))  # свежее
            expiry_date = production_date + timedelta(days=product.shelf_life_days)
            receipt = Receipt(
                product_id=product.id,
                supplier_id=random.choice(suppliers).id if suppliers else None,
                quantity=quantity,
                production_date=production_date,
                expiry_date=expiry_date,
                purchase_price=product.purchase_price,
                receipt_date=receipt_date
            )
            db.add(receipt)
    db.commit()
    
    # 4. Генерируем продажи (на основе случайного спроса, но с учётом остатков)
    # Для простоты: создадим файл CSV с продажами, как ранее, но теперь заполним таблицы.
    # Здесь сделаем упрощённо: спрос зависит от дня недели и сезона.
    
    all_receipts = db.query(Receipt).all()
    sale_id_counter = 1
    for receipt in all_receipts:
        # Для каждой партии продаём от 0 до полного количества
        sold_qty = random.uniform(0, receipt.quantity)
        if sold_qty <= 0:
            continue
        # Разбиваем на несколько чеков (продаж)
        days_range = (datetime.now() - receipt.receipt_date).days
        # Даты продаж между приходом и сроком годности
        sale_dates = []
        current_date = receipt.receipt_date
        while current_date < receipt.expiry_date and current_date < datetime.now():
            sale_dates.append(current_date)
            current_date += timedelta(days=1)
        random.shuffle(sale_dates)
        remaining = sold_qty
        for sale_date in sale_dates[:random.randint(1, 5)]:
            if remaining <= 0:
                break
            qty_in_sale = random.uniform(0.5, min(remaining, 5))
            if qty_in_sale <= 0:
                continue
            # Создаём Sale
            sale = Sale(sale_date=sale_date, total_amount=0)
            db.add(sale)
            db.flush()  # чтобы получить sale.id
            sale_item = SaleItem(
                sale_id=sale.id,
                receipt_id=receipt.id,
                quantity=qty_in_sale,
                price=receipt.product.sale_price
            )
            db.add(sale_item)
            remaining -= qty_in_sale
        # Обновляем остаток партии не требуется, его будем вычислять
        receipt.is_completely_sold = (remaining <= 0)
    db.commit()
    
    print("Демо-данные успешно добавлены")

if __name__ == "__main__":
    init_demo_data()