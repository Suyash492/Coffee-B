"""FastAPI application: wiring, startup and error handling."""
import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .db import connect, ensure_indexes
from .routers import account, admin, catalog, payments
from .seed import seed_catalog
from .services.auth import OtpError
from .services.orders import OrderError
from .services.pricing import PricingError

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    client, db = connect(settings.mongo_url, settings.db_name)
    app.state.db = db
    if settings.dev_otp_visible:
        logging.getLogger("elysian").warning(
            "SMS_PROVIDER=console: login codes are shown on screen. Connect an SMS provider before real customers use the site.")
    await ensure_indexes(db)
    await seed_catalog(db)
    yield
    client.close()


app = FastAPI(title="Elysian Roasters API", lifespan=lifespan)

api = APIRouter(prefix="/api")
api.include_router(catalog.router)
api.include_router(account.router)
api.include_router(admin.router)
api.include_router(payments.router)
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=False,  # auth uses a bearer token, not cookies
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(PricingError)
@app.exception_handler(OrderError)
async def _business_error(_: Request, exc: Exception):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(OtpError)
async def _otp_error(_: Request, exc: OtpError):
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})
