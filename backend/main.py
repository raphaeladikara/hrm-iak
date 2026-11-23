from fastapi import FastAPI

from routes.health import router as health_router

app = FastAPI(title="Telconusa HRM")
app.include_router(health_router)