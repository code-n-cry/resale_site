from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    slug = Column(String(100), unique=True, nullable=False)
    products = relationship("Product", back_populates="category")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    slug = Column(String(200), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    original_price = Column(Float, nullable=True)  # цена до скидки
    brand = Column(String(100), nullable=True)
    condition = Column(String(50), nullable=True)  # новое / б/у
    size = Column(String(50), nullable=True)
    is_available = Column(Boolean, default=True)
    is_sold = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    category = relationship("Category", back_populates="products")

    photos = relationship("ProductPhoto", back_populates="product", cascade="all, delete-orphan")
    measurements = relationship("Measurement", back_populates="product", uselist=False, cascade="all, delete-orphan")


class ProductPhoto(Base):
    __tablename__ = "product_photos"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    is_cover = Column(Boolean, default=False)
    order = Column(Integer, default=0)

    product = relationship("Product", back_populates="photos")


class Measurement(Base):
    __tablename__ = "measurements"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, unique=True)

    # Общие замеры (см)
    chest = Column(Float, nullable=True)       # обхват груди
    waist = Column(Float, nullable=True)       # обхват талии
    hips = Column(Float, nullable=True)        # обхват бёдер
    length = Column(Float, nullable=True)      # длина изделия
    shoulder = Column(Float, nullable=True)    # ширина плеч
    sleeve = Column(Float, nullable=True)      # длина рукава
    inseam = Column(Float, nullable=True)      # шаговый шов (брюки)
    rise = Column(Float, nullable=True)        # высота посадки (брюки)
    neck = Column(Float, nullable=True)        # обхват шеи
    notes = Column(Text, nullable=True)        # доп. заметки по замерам

    product = relationship("Product", back_populates="measurements")
