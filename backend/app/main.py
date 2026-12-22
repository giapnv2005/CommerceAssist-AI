import os
from fastapi import APIRouter, FastAPI, Request, status
from fastapi.concurrency import asynccontextmanager
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from .extensions import limiter
from .features.accounts import routes as shop_accounts
from .features.assistant import routes as shop_assistant
from .features.backoffice import routes as shop_backoffice
from .features.cart import routes as shop_cart
from .features.catalog import routes as shop_catalog
from .features.orders import routes as shop_orders
from .features.support import routes as shop_support
from .routers import auth
from .services.image_service import ImageService

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.image_service = ImageService()
    yield


app = FastAPI(title="CommerceAssist AI", lifespan=lifespan)
app.include_router(auth.router)

shop = APIRouter(prefix="/api/shop")
for feature in (shop_catalog, shop_cart, shop_orders, shop_support, shop_assistant, shop_accounts, shop_backoffice):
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
    expose_headers=["X-Total-Count"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded"})


@app.get("/health", status_code=status.HTTP_200_OK)
async def health_check():
    return {"status": "ok"}


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors: dict = {}
    for err in exc.errors():
        loc = err.get("loc", [])
        field = loc[1] if len(loc) >= 2 and loc[0] == "body" else (loc[-1] if loc else None)
        msg = err.get("msg")
        if field and field not in errors:
            errors[field] = msg
    return JSONResponse(status_code=400, content={"errors": errors})
