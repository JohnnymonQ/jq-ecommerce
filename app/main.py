from fastapi import FastAPI

from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.security import register_user_loader
from app.modules.catalog.handlers import register_handlers as register_catalog_handlers
from app.modules.catalog.router import router as catalog_router
from app.modules.users import api as users_api
from app.modules.users.handlers import register_handlers as register_users_handlers
from app.modules.users.router import router as users_router

configure_logging()
register_user_loader(users_api.load_current_user)
register_users_handlers()
register_catalog_handlers()

app = FastAPI()
register_exception_handlers(app)
app.include_router(users_router)
app.include_router(catalog_router)


@app.get("/")
def home():
    return {"message": "Welcome to the ecommerce API"}
