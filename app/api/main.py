from app.api.routers import upload
from fastapi import FastAPI

app = FastAPI(title="LED Screen Monitoring System API")

# Подключаем роутер из модуля upload
app.include_router(upload.router)

if __name__ == "__main__":
    import uvicorn

    # Запускаем приложение с помощью uvicorn,
    # reload=True автоматически перезапускает сервер при изменениях в коде
    uvicorn.run("app.api.main:app", host="0.0.0.0", port=8000, reload=True)
