from pathlib import PurePath

from fastapi import UploadFile

from app.errors import AppError

SIGNATURES = {
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
    "application/pdf": (b"%PDF-",),
    "text/plain": (),
}
CHUNK = 64 * 1024


class FileTooLargeError(AppError):
    status_code = 413
    error_type = "file-too-large"


class UnsupportedFileError(AppError):
    status_code = 415
    error_type = "unsupported-file-type"


class EmptyFileError(AppError):
    status_code = 422
    error_type = "empty-file"


async def read_limited(upload: UploadFile, limit: int) -> bytes:
    parts, total = [], 0
    while chunk := await upload.read(CHUNK):
        total += len(chunk)
        if total > limit:
            raise FileTooLargeError(f"File is larger than {limit // (1024 * 1024)} MB")
        parts.append(chunk)
    data = b"".join(parts)
    if not data:
        raise EmptyFileError("File is empty")
    return data


def check_type(content_type: str | None, data: bytes) -> str:
    kind = (content_type or "").split(";")[0].strip().lower()
    if kind not in SIGNATURES:
        allowed = ", ".join(SIGNATURES)
        raise UnsupportedFileError(f"Type '{kind or 'unknown'}' is not allowed. Allowed: {allowed}")
    signatures = SIGNATURES[kind]
    if signatures and not data.startswith(signatures):
        raise UnsupportedFileError(f"File content does not match declared type '{kind}'")
    if kind == "text/plain" and not is_text(data):
        raise UnsupportedFileError("File content does not match declared type 'text/plain'")
    return kind


def is_text(data: bytes) -> bool:
    if b"\x00" in data:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def clean_filename(name: str | None) -> str:
    base = PurePath((name or "").replace("\\", "/")).name.strip()
    return base[:255] or "file"
