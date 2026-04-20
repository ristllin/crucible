"""Code upload endpoint for static analysis."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

router = APIRouter(prefix="/upload", tags=["upload"])

UPLOAD_DIR = Path("data/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50MB


@router.post("")
async def upload_code(file: UploadFile) -> dict:
    """Upload a code archive (zip/tar.gz) for static analysis."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    valid_extensions = {".zip", ".tar.gz", ".tgz", ".tar"}
    if not any(file.filename.endswith(ext) for ext in valid_extensions):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Accepted: {', '.join(valid_extensions)}",
        )

    upload_id = str(uuid.uuid4())[:8]
    upload_path = UPLOAD_DIR / upload_id
    upload_path.mkdir(parents=True, exist_ok=True)

    # Save the uploaded file
    file_path = upload_path / file.filename
    total_size = 0

    with open(file_path, "wb") as f:
        while chunk := await file.read(8192):
            total_size += len(chunk)
            if total_size > MAX_UPLOAD_SIZE:
                # Clean up and reject
                shutil.rmtree(upload_path, ignore_errors=True)
                max_mb = MAX_UPLOAD_SIZE // 1024 // 1024
                raise HTTPException(status_code=413, detail=f"File too large. Max size: {max_mb}MB")
            f.write(chunk)

    # Extract the archive
    extract_dir = upload_path / "source"
    extract_dir.mkdir(parents=True, exist_ok=True)

    try:
        if file.filename.endswith(".zip"):
            import zipfile

            with zipfile.ZipFile(file_path, "r") as zf:
                zf.extractall(extract_dir)
        elif file.filename.endswith((".tar.gz", ".tgz", ".tar")):
            import tarfile

            with tarfile.open(file_path, "r:*") as tf:
                tf.extractall(extract_dir, filter="data")
    except Exception as e:
        shutil.rmtree(upload_path, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Failed to extract archive: {e}")

    # Count files
    file_count = sum(1 for _ in extract_dir.rglob("*") if _.is_file())

    return {
        "upload_id": upload_id,
        "filename": file.filename,
        "size_bytes": total_size,
        "file_count": file_count,
        "source_path": str(extract_dir),
    }
