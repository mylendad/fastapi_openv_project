import yaml
from pathlib import Path
from datetime import datetime
from typing import List, Optional

# Load configuration
try:
    with open("config.yml", "r") as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print("config.yml not found. Please create it.")
    exit(1)

STORAGE_BASE_DIR = Path(config.get("storage", {}).get("base_dir", "storage"))

async def save_snapshot(screen_id: int, timestamp: datetime, file_content: bytes) -> Path:
    """
    Saves a JPEG snapshot to the storage directory.
    Path format: storage/<screen_id>/<YYYY-MM-DD>/<timestamp>.jpg
    """
    date_str = timestamp.strftime("%Y-%m-%d")
    time_str = timestamp.strftime("%H-%M-%S-%f")[:-3] # Milliseconds up to 3 digits
    
    screen_dir = STORAGE_BASE_DIR / str(screen_id) / date_str
    screen_dir.mkdir(parents=True, exist_ok=True)
    
    file_path = screen_dir / f"{time_str}.jpg"
    
    async with aiofiles.open(file_path, "wb") as out_file:
        await out_file.write(file_content)
        
    return file_path

async def get_previous_snapshots(screen_id: int, current_timestamp: datetime, count: int = 5) -> List[Path]:
    """
    Retrieves paths to the 'count' most recent snapshots for a given screen_id,
    prior to (or including if `count` is adjusted) the current_timestamp.
    """
    screen_dir_base = STORAGE_BASE_DIR / str(screen_id)
    
    all_snapshots = []
    # Iterate through possible date directories in reverse chronological order
    # This is a simplification; a more robust solution would iterate through existing dates
    # For now, let's just collect all and sort.
    
    if not screen_dir_base.exists():
        return []

    # Walk through all directories to find image files
    for date_dir in sorted(screen_dir_base.iterdir(), reverse=True):
        if date_dir.is_dir():
            for img_file in sorted(date_dir.glob("*.jpg"), reverse=True):
                try:
                    # Extract timestamp from filename (HH-MM-SS-ms.jpg)
                    time_str_parts = img_file.stem.split('-')
                    if len(time_str_parts) == 4: # HH-MM-SS-ms
                        extracted_time_str = ":".join(time_str_parts[:3]) + "." + time_str_parts[3]
                    else: # Fallback for older formats if any
                        extracted_time_str = ":".join(time_str_parts)
                    
                    img_timestamp_str = f"{date_dir.name} {extracted_time_str}"
                    img_timestamp = datetime.strptime(img_timestamp_str, "%Y-%m-%d %H:%M:%S.%f")

                    if img_timestamp < current_timestamp:
                        all_snapshots.append((img_timestamp, img_file))
                except ValueError:
                    # Ignore files with non-standard naming
                    continue
    
    # Sort by timestamp in descending order and return the paths
    all_snapshots.sort(key=lambda x: x[0], reverse=True)
    return [path for _, path in all_snapshots[:count]]

