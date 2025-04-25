import os
import uuid
import re
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Request, Form, File, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from database import get_db
import models

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="templates")

UPLOAD_DIR = Path("static/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def slugify(text: str) -> str:
    text = text.lower().strip()
    # транслит базовый
    translit = {
        'а':'a','б':'b','в':'v','г':'g','д':'d','е':'e','ё':'yo','ж':'zh',
        'з':'z','и':'i','й':'y','к':'k','л':'l','м':'m','н':'n','о':'o',
        'п':'p','р':'r','с':'s','т':'t','у':'u','ф':'f','х':'kh','ц':'ts',
        'ч':'ch','ш':'sh','щ':'sch','ъ':'','ы':'y','ь':'','э':'e','ю':'yu','я':'ya',
    }
    result = ""
    for ch in text:
        result += translit.get(ch, ch)
    result = re.sub(r'[^a-z0-9]+', '-', result)
    result = result.strip('-')
    return result


def unique_slug(base: str, db: Session, exclude_id: Optional[int] = None) -> str:
    slug = slugify(base)
    candidate = slug
    i = 1
    while True:
        q = db.query(models.Product).filter(models.Product.slug == candidate)
        if exclude_id:
            q = q.filter(models.Product.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{slug}-{i}"
        i += 1


# ---------- Dashboard ----------

@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    total = db.query(models.Product).count()
    available = db.query(models.Product).filter(models.Product.is_available == True).count()
    sold = db.query(models.Product).filter(models.Product.is_sold == True).count()
    categories = db.query(models.Category).count()
    return templates.TemplateResponse("admin/dashboard.html", {
        "request": request,
        "total": total,
        "available": available,
        "sold": sold,
        "categories": categories,
    })


# ---------- Categories ----------

@router.get("/categories", response_class=HTMLResponse)
def categories_list(request: Request, db: Session = Depends(get_db)):
    cats = db.query(models.Category).all()
    return templates.TemplateResponse("admin/categories.html", {
        "request": request,
        "categories": cats,
    })


@router.post("/categories/create")
def category_create(
    name: str = Form(...),
    db: Session = Depends(get_db),
):
    slug = slugify(name)
    # ensure unique
    base = slug
    i = 1
    while db.query(models.Category).filter(models.Category.slug == slug).first():
        slug = f"{base}-{i}"
        i += 1
    cat = models.Category(name=name, slug=slug)
    db.add(cat)
    db.commit()
    return RedirectResponse("/admin/categories", status_code=303)


@router.post("/categories/{cat_id}/delete")
def category_delete(cat_id: int, db: Session = Depends(get_db)):
    cat = db.query(models.Category).filter(models.Category.id == cat_id).first()
    if cat:
        db.delete(cat)
        db.commit()
    return RedirectResponse("/admin/categories", status_code=303)


# ---------- Products list ----------

@router.get("/products", response_class=HTMLResponse)
def products_list(request: Request, db: Session = Depends(get_db)):
    products = db.query(models.Product).order_by(models.Product.created_at.desc()).all()
    return templates.TemplateResponse("admin/products.html", {
        "request": request,
        "products": products,
    })


# ---------- Product create ----------

@router.get("/products/new", response_class=HTMLResponse)
def product_new(request: Request, db: Session = Depends(get_db)):
    categories = db.query(models.Category).all()
    return templates.TemplateResponse("admin/product_form.html", {
        "request": request,
        "categories": categories,
        "product": None,
        "measurements": None,
    })


@router.post("/products/new")
async def product_create(
    title: str = Form(...),
    description: str = Form(""),
    price: float = Form(...),
    original_price: Optional[float] = Form(None),
    brand: str = Form(""),
    condition: str = Form(""),
    size: str = Form(""),
    category_id: Optional[int] = Form(None),
    is_available: Optional[str] = Form(None),
    # measurements
    chest: Optional[float] = Form(None),
    waist: Optional[float] = Form(None),
    hips: Optional[float] = Form(None),
    length: Optional[float] = Form(None),
    shoulder: Optional[float] = Form(None),
    sleeve: Optional[float] = Form(None),
    inseam: Optional[float] = Form(None),
    rise: Optional[float] = Form(None),
    neck: Optional[float] = Form(None),
    measurement_notes: str = Form(""),
    photos: List[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
):
    slug = unique_slug(title, db)
    product = models.Product(
        title=title,
        slug=slug,
        description=description or None,
        price=price,
        original_price=original_price,
        brand=brand or None,
        condition=condition or None,
        size=size or None,
        category_id=category_id or None,
        is_available=is_available == "on",
    )
    db.add(product)
    db.flush()

    # measurements
    has_measurements = any([
        chest, waist, hips, length, shoulder, sleeve, inseam, rise, neck, measurement_notes
    ])
    if has_measurements:
        m = models.Measurement(
            product_id=product.id,
            chest=chest, waist=waist, hips=hips,
            length=length, shoulder=shoulder, sleeve=sleeve,
            inseam=inseam, rise=rise, neck=neck,
            notes=measurement_notes or None,
        )
        db.add(m)

    # photos
    for i, photo in enumerate(photos):
        if not photo.filename:
            continue
        ext = Path(photo.filename).suffix.lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            continue
        fname = f"{uuid.uuid4().hex}{ext}"
        dest = UPLOAD_DIR / fname
        content = await photo.read()
        dest.write_bytes(content)
        db.add(models.ProductPhoto(
            product_id=product.id,
            filename=fname,
            is_cover=(i == 0),
            order=i,
        ))

    db.commit()
    return RedirectResponse(f"/admin/products/{product.id}/edit", status_code=303)


# ---------- Product edit ----------

@router.get("/products/{product_id}/edit", response_class=HTMLResponse)
def product_edit(request: Request, product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404)
    categories = db.query(models.Category).all()
    return templates.TemplateResponse("admin/product_form.html", {
        "request": request,
        "product": product,
        "measurements": product.measurements,
        "categories": categories,
    })


@router.post("/products/{product_id}/edit")
async def product_update(
    product_id: int,
    title: str = Form(...),
    description: str = Form(""),
    price: float = Form(...),
    original_price: Optional[float] = Form(None),
    brand: str = Form(""),
    condition: str = Form(""),
    size: str = Form(""),
    category_id: Optional[int] = Form(None),
    is_available: Optional[str] = Form(None),
    is_sold: Optional[str] = Form(None),
    chest: Optional[float] = Form(None),
    waist: Optional[float] = Form(None),
    hips: Optional[float] = Form(None),
    length: Optional[float] = Form(None),
    shoulder: Optional[float] = Form(None),
    sleeve: Optional[float] = Form(None),
    inseam: Optional[float] = Form(None),
    rise: Optional[float] = Form(None),
    neck: Optional[float] = Form(None),
    measurement_notes: str = Form(""),
    photos: List[UploadFile] = File(default=[]),
    db: Session = Depends(get_db),
):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404)

    new_slug = unique_slug(title, db, exclude_id=product_id)
    product.title = title
    product.slug = new_slug
    product.description = description or None
    product.price = price
    product.original_price = original_price
    product.brand = brand or None
    product.condition = condition or None
    product.size = size or None
    product.category_id = category_id or None
    product.is_available = is_available == "on"
    product.is_sold = is_sold == "on"

    # measurements upsert
    m = product.measurements
    if not m:
        m = models.Measurement(product_id=product.id)
        db.add(m)
    m.chest = chest
    m.waist = waist
    m.hips = hips
    m.length = length
    m.shoulder = shoulder
    m.sleeve = sleeve
    m.inseam = inseam
    m.rise = rise
    m.neck = neck
    m.notes = measurement_notes or None

    # new photos
    existing_count = db.query(models.ProductPhoto).filter(
        models.ProductPhoto.product_id == product_id
    ).count()
    for i, photo in enumerate(photos):
        if not photo.filename:
            continue
        ext = Path(photo.filename).suffix.lower()
        if ext not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            continue
        fname = f"{uuid.uuid4().hex}{ext}"
        dest = UPLOAD_DIR / fname
        content = await photo.read()
        dest.write_bytes(content)
        db.add(models.ProductPhoto(
            product_id=product.id,
            filename=fname,
            is_cover=(existing_count == 0 and i == 0),
            order=existing_count + i,
        ))

    db.commit()
    return RedirectResponse(f"/admin/products/{product_id}/edit", status_code=303)


# ---------- Photo management ----------

@router.post("/photos/{photo_id}/cover")
def set_cover(photo_id: int, db: Session = Depends(get_db)):
    photo = db.query(models.ProductPhoto).filter(models.ProductPhoto.id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404)
    db.query(models.ProductPhoto).filter(
        models.ProductPhoto.product_id == photo.product_id
    ).update({"is_cover": False})
    photo.is_cover = True
    db.commit()
    return RedirectResponse(f"/admin/products/{photo.product_id}/edit", status_code=303)


@router.post("/photos/{photo_id}/delete")
def delete_photo(photo_id: int, db: Session = Depends(get_db)):
    photo = db.query(models.ProductPhoto).filter(models.ProductPhoto.id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404)
    product_id = photo.product_id
    # delete file
    file_path = UPLOAD_DIR / photo.filename
    if file_path.exists():
        file_path.unlink()
    db.delete(photo)
    db.commit()
    return RedirectResponse(f"/admin/products/{product_id}/edit", status_code=303)


# ---------- Product delete ----------

@router.post("/products/{product_id}/delete")
def product_delete(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404)
    for photo in product.photos:
        file_path = UPLOAD_DIR / photo.filename
        if file_path.exists():
            file_path.unlink()
    db.delete(product)
    db.commit()
    return RedirectResponse("/admin/products", status_code=303)
