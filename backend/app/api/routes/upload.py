import re
import zipfile
from pathlib import Path, PureWindowsPath

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from backend.app.core.validation import validate_session_id

router = APIRouter(tags=["Upload"])

MAX_RESUME_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_SUFFIXES = {".pdf", ".docx", ".doc"}
ALLOWED_CONTENT_TYPES = {
    ".pdf": {"application/pdf", "application/octet-stream", ""},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
        "",
    },
    ".doc": {"application/msword", "application/octet-stream", ""},
}
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def _storage_dir() -> Path:
    from backend.app.core.storage import get_storage_dir

    return get_storage_dir()


def _sanitize_filename(raw_name: str | None) -> str:
    """Strip POSIX/Windows path segments and unsafe characters from upload filenames."""
    base_name = PureWindowsPath(raw_name or "resume").name
    base_name = Path(base_name).name
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(base_name).stem).strip("._-") or "resume"
    suffix = Path(base_name).suffix.lower()
    return f"{stem[:100]}{suffix}"


def _validate_magic_bytes(path: Path, suffix: str) -> None:
    with path.open("rb") as f:
        header = f.read(8)
    if suffix == ".pdf" and not header.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupt PDF file (missing %PDF- header).",
        )
    if suffix == ".docx" and (not header.startswith(b"PK\x03\x04") or not zipfile.is_zipfile(path)):
        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupt DOCX file (invalid ZIP signature).",
        )
    if suffix == ".doc" and not header.startswith(_OLE2_MAGIC):
        raise HTTPException(
            status_code=400,
            detail="Invalid or corrupt DOC file (invalid OLE2 signature).",
        )


class UploadResponse(BaseModel):
    filename: str
    session_id: str


@router.post("/upload/resume", response_model=UploadResponse)
async def upload_resume(session_id: str = Form(...), file: UploadFile = File(...)):
    validate_session_id(session_id)
    base = _storage_dir() / session_id / "resumes"
    if not base.exists():
        raise HTTPException(status_code=404, detail="Session not found. Create a session first.")

    # Sanitise filename — prevent POSIX/Windows path traversal and unsafe characters
    safe_filename = _sanitize_filename(file.filename)
    suffix = Path(safe_filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{suffix}'. Only PDF, DOC, and DOCX are accepted.",
        )

    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in ALLOWED_CONTENT_TYPES[suffix]:
        raise HTTPException(
            status_code=415,
            detail=f"Mismatched content type '{content_type}' for '{suffix}' upload.",
        )

    out_path = (base / safe_filename).resolve()
    temp_path = (base / f".uploading_{safe_filename}").resolve()
    base_resolved = base.resolve()
    try:
        out_path.relative_to(base_resolved)
        temp_path.relative_to(base_resolved)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid upload filename.")

    size = 0

    # Stream with size cap — prevents OOM from huge uploads
    too_large = False
    try:
        with temp_path.open("wb") as f:
            chunk_size = 64 * 1024
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_RESUME_SIZE_BYTES:
                    too_large = True
                    break
                f.write(chunk)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    if too_large:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=413,
            detail="Resume file too large. Maximum allowed size is 10 MB.",
        )

    if size == 0:
        temp_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded resume file is empty.")

    try:
        _validate_magic_bytes(temp_path, suffix)
    except HTTPException:
        temp_path.unlink(missing_ok=True)
        raise

    # Keep one authoritative resume per session to avoid parsing stale uploads later.
    for existing in base.iterdir():
        if existing.is_file() and existing.resolve() != temp_path:
            existing.unlink(missing_ok=True)
    temp_path.replace(out_path)

    return {"filename": safe_filename, "session_id": session_id}
