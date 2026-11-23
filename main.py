from fastapi import FastAPI

app = FastAPI(title="Telkonusa HRM")

@app.get("/health")
def check_health() -> dict[str, str]:
    return {
        "status": "ok"
        }