from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
import models
from database import engine
from routers import products, admin

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Laur — resale shop")

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(products.router)
app.include_router(admin.router)
