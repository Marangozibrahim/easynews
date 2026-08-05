from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import articles, ops, search, trends
from app.config import get_settings

app = FastAPI(title="easynews", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(ops.router)
app.include_router(articles.router)
app.include_router(search.router)
app.include_router(trends.router)
