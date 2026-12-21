import os
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi import APIRouter
from .features.accounts import routes as shop_accounts
from .features.assistant import routes as shop_assistant
from .features.catalog import routes as shop_catalog
from .features.orders import routes as shop_orders
from .features.support import routes as shop_support
from fastapi.concurrency import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .services.image_service import ImageService
from .routers import users, payment, auth, admin, products, carts
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import Request, status
from .extensions import limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

load_dotenv()

UPLOADS_DIR = Path(__file__).parent.parent / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)

@asynccontextmanager
async def lifespan(app: FastAPI) :
    app.state.image_service = ImageService()
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.include_router(payment.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin.router)
app.include_router(products.router)
app.include_router(carts.router)
shop = APIRouter(prefix="/api/shop")
for feature in (shop_catalog, shop_orders, shop_support, shop_assistant, shop_accounts):
    shop.include_router(feature.router)
app.include_router(shop)

raw_origins = os.getenv("ALLOWED_ORIGINS", "")
if raw_origins:
    origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
else:
    origins = [os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})

@app.get("/health", status_code=status.HTTP_200_OK)
@limiter.limit("5/minute")
async def health_check(request: Request):
    return {"status": "ok"}

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors: dict = {}
    for err in exc.errors():
        loc = err.get("loc", [])

        field = None
        if len(loc) >= 2 and loc[0] == "body":
            field = loc[1]
        elif len(loc) > 0:
            field = loc[-1]
        msg = err.get("msg")
        if field:
            if field not in errors:
                errors[field] = msg

    return JSONResponse(status_code=400, content={"errors": errors})
