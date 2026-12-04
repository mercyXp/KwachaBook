import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.copy import NOT_A_PARTNERSHIP
from app.core.config import settings

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="KwachaBook API",
    version="0.1.0",
    description=NOT_A_PARTNERSHIP,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/health")
def health_root():
    return {"status": "ok"}
