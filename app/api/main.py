from fastapi import FastAPI
from app.api.routers import upload

app = FastAPI(
    title="LED Screen Monitoring System API",
    description="API для приема и анализа снимков с LED-экранов.",
    version="1.0.0"
)

app.include_router(upload.router)

@app.get("/", tags=["root"])
async def read_root():
    return {"message": "Welcome to the LED Screen Monitoring System API!"}

# Для удобства разработки, uvicorn можно запускать прямо отсюда.
# В продакшене рекомендуется использовать gunicorn + uvicorn workers.
if __name__ == "__main__":
    import uvicorn
    # Запускаем из корневой директории проекта: python -m app.api.main
    uvicorn.run("app.api.main:app", host="0.0.0.0", port=8000, reload=True)