from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks
from datetime import datetime
from typing import Annotated
import aiofiles

from app.infrastructure import storage

app = FastAPI(title="LED Screen Monitoring System API")

async def process_snapshot_background(screen_id: int, timestamp: datetime, file_content: bytes):
    """
    Background task to save the snapshot and trigger further analysis.
    """
    file_path = await storage.save_snapshot(screen_id, timestamp, file_content)
    print(f"Snapshot saved to: {file_path}")
    # TODO: Trigger analysis service here

@app.post("/upload")
async def upload_snapshot(
    background_tasks: BackgroundTasks,
    screen_id: Annotated[int, Form()],
    timestamp: Annotated[datetime, Form()],
    file: UploadFile = File(...)
):
    """
    Receives a JPEG snapshot from a camera, along with screen ID and timestamp.
    The actual image saving and processing are delegated to a background task.
    """
    file_content = await file.read()
    background_tasks.add_task(process_snapshot_background, screen_id, timestamp, file_content)

    return {
        "message": "Snapshot received and queued for processing",
        "screen_id": screen_id,
        "timestamp": timestamp.isoformat(),
        "filename": file.filename,
        "content_type": file.content_type,
        "file_size": file.size,
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
