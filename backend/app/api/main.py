from fastapi import FastAPI

from app.api.routes import articles, ops, trends

app = FastAPI(title="easynews", version="0.2.0")

app.include_router(ops.router)
app.include_router(articles.router)
app.include_router(trends.router)
