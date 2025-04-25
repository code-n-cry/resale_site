from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from database import get_db
import models

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    products = db.query(models.Product).filter(
        models.Product.is_available == True
    ).order_by(models.Product.created_at.desc()).all()
    categories = db.query(models.Category).all()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "products": products,
        "categories": categories,
    })


@router.get("/category/{slug}", response_class=HTMLResponse)
def category(request: Request, slug: str, db: Session = Depends(get_db)):
    category = db.query(models.Category).filter(models.Category.slug == slug).first()
    if not category:
        raise HTTPException(status_code=404, detail="Категория не найдена")
    products = db.query(models.Product).filter(
        models.Product.category_id == category.id,
        models.Product.is_available == True,
    ).order_by(models.Product.created_at.desc()).all()
    categories = db.query(models.Category).all()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "products": products,
        "categories": categories,
        "active_category": category,
    })


@router.get("/product/{slug}", response_class=HTMLResponse)
def product_detail(request: Request, slug: str, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.slug == slug).first()
    if not product:
        raise HTTPException(status_code=404, detail="Товар не найден")
    return templates.TemplateResponse("product.html", {
        "request": request,
        "product": product,
    })
