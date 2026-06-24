from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Index, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime, date
import os

Base = declarative_base()

# ---------- Справочники ----------
class Product(Base):
    __tablename__ = 'products'
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)          # Название товара
    category = Column(String(100))                      # Категория (мясо, молочка...)
    shelf_life_days = Column(Integer)                   # Срок годности в днях
    purchase_price = Column(Float)                      # Закупочная цена (руб)
    sale_price = Column(Float)                          # Розничная цена (руб)
    is_active = Column(Boolean, default=True)           # Активен ли товар
    created_at = Column(DateTime, default=datetime.now)

    # Связи
    receipts = relationship("Receipt", back_populates="product")
    recommendations = relationship("Recommendation", back_populates="product")

class Supplier(Base):
    __tablename__ = 'suppliers'
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    contact_person = Column(String(100))
    phone = Column(String(50))
    email = Column(String(100))

# ---------- Учет движения ----------


class Receipt(Base):
    __tablename__ = 'receipts'
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    supplier_id = Column(Integer, ForeignKey('suppliers.id'), nullable=True)
    quantity = Column(Float, nullable=False)            # Количество (кг, шт)
    production_date = Column(DateTime, default=datetime.now)  # Дата производства
    expiry_date = Column(DateTime, nullable=False)      # Дата истечения срока
    purchase_price = Column(Float)                      # Цена закупки для этой партии
    receipt_date = Column(DateTime, default=datetime.now)
    is_completely_sold = Column(Boolean, default=False) # Флаг для оптимизации

    # Связи
    product = relationship("Product", back_populates="receipts")
    supplier = relationship("Supplier")
    sale_items = relationship("SaleItem", back_populates="receipt")

class Sale(Base):
    __tablename__ = 'sales'
    id = Column(Integer, primary_key=True)
    sale_date = Column(DateTime, default=datetime.now, index=True)  # Дата продажи
    total_amount = Column(Float)                         # Общая сумма чека (опционально)

    # Связи
    items = relationship("SaleItem", back_populates="sale")

class SaleItem(Base):
    __tablename__ = 'sale_items'
    id = Column(Integer, primary_key=True)
    sale_id = Column(Integer, ForeignKey('sales.id'), nullable=False)
    receipt_id = Column(Integer, ForeignKey('receipts.id'), nullable=False)  # Привязка к конкретной партии
    quantity = Column(Float, nullable=False)
    price = Column(Float, nullable=False)                # Цена продажи (может быть со скидкой)

    # Связи
    sale = relationship("Sale", back_populates="items")
    receipt = relationship("Receipt", back_populates="sale_items")

# ---------- Прогнозы и рекомендации ----------
class DemandForecast(Base):
    __tablename__ = 'demand_forecasts'
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    forecast_date = Column(DateTime, default=datetime.now)  # Дата, когда сделан прогноз
    target_date = Column(DateTime, nullable=False)          # На какой день прогноз
    predicted_quantity = Column(Float, nullable=False)      # Прогнозируемый спрос
    model_used = Column(String(50))                         # Какая модель (ARIMA, Prophet...)
    created_at = Column(DateTime, default=datetime.now)

    product = relationship("Product")

class Recommendation(Base):
    __tablename__ = 'recommendations'
    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey('products.id'), nullable=False)
    receipt_id = Column(Integer, ForeignKey('receipts.id'), nullable=True)  # Для какой партии (если применимо)
    created_at = Column(DateTime, default=datetime.now)
    action_type = Column(String(50), nullable=False)       # discount, relocate, donate, write_off
    discount_percent = Column(Integer, nullable=True)      # Если скидка
    reason = Column(String(200))                           # Причина (например, "истекает срок 3 дня")
    status = Column(String(20), default='pending')         # pending, applied, ignored, expired
    executed_at = Column(DateTime, nullable=True)
    executed_by = Column(String(100), nullable=True)       # Кто выполнил

    product = relationship("Product")
    receipt = relationship("Receipt")

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    hashed_password = Column(String(200), nullable=False)
    role = Column(String(20), default='manager')  # 'admin', 'manager', 'cashier'
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)

# ---------- Индексы для производительности ----------
Index('idx_receipt_expiry', Receipt.expiry_date)
Index('idx_sale_date', Sale.sale_date)
Index('idx_recommendation_status', Recommendation.status)

# ---------- Создание движка и сессии ----------
# Определяем путь к БД (SQLite для начала)
DB_PATH = os.getenv("DB_PATH", "sqlite:///loss_predictor.db")
engine = create_engine(DB_PATH, echo=False)  # echo=True для отладки SQL
Base.metadata.create_all(engine)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)