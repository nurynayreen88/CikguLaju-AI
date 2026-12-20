"""Server-only file source. Stage with existing business gates; do not mount directly."""

from dataclasses import dataclass
from hashlib import sha256
from tempfile import SpooledTemporaryFile
from time import monotonic
import re

_TYPES = {
    "pdf": "application/pdf", "zip": "application/zip",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "mp3": "audio/mpeg", "m4a": "audio/mp4", "wav": "audio/wav", "mp4": "video/mp4",
    "png": "image/png", "jpg": "image/jpeg", "webp": "image/webp",
}
MAX_BYTES = 300 * 1024 * 1024
MEMORY_BYTES = 512 * 1024
BLOCK_BYTES = 64 * 1024

class Unavailable(RuntimeError):
    """Safe generic failure; never forward upstream errors or identifiers."""


@dataclass(frozen=True)
class ApprovedBlob:
    file_id: str
    filename: str
    size: int
    digest: str

    def __post_init__(self):
        if not isinstance(self.file_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", self.file_id):
            raise ValueError("invalid approved ID")
        if (not isinstance(self.filename, str) or not 1 <= len(self.filename) <= 140
                or not self.filename.isprintable() or not self.filename.strip()
                or any(c in self.filename for c in '/\\:') or not self.filename.strip(".")):
            raise ValueError("invalid approved filename")
        if self.filename.rsplit(".", 1)[-1].lower() not in _TYPES:
            raise ValueError("unsupported approved file type")
        if type(self.size) is not int or not 0 < self.size <= MAX_BYTES:
            raise ValueError("invalid approved size")
        if not isinstance(self.digest, str) or not re.fullmatch(r"[a-f0-9]{64}", self.digest):
            raise ValueError("invalid approved integrity pin")

    @property
    def mimetype(self):
        return _TYPES[self.filename.rsplit(".", 1)[-1].lower()]


def verified_stream(blob, drive_session):
    """Call only after the existing server-side entitlement and product gate."""
    if not isinstance(blob, ApprovedBlob):
        raise Unavailable("Bahan belum tersedia")
    file = SpooledTemporaryFile(max_size=MEMORY_BYTES, mode="w+b")
    downloaded = 0
    digest = sha256()
    started = monotonic()
    try:
        with drive_session.get(
            "https://www.googleapis.com/drive/v3/files/" + blob.file_id,
            params={"alt": "media", "supportsAllDrives": "true"},
            stream=True, allow_redirects=False, timeout=(4, 12),
        ) as upstream:
            if upstream.status_code != 200:
                raise Unavailable("Bahan belum tersedia")
            for part in upstream.iter_content(chunk_size=BLOCK_BYTES):
                if not part:
                    continue
                downloaded += len(part)
                if downloaded > blob.size or monotonic() - started > 45:
                    raise Unavailable("Bahan belum tersedia")
                digest.update(part)
                file.write(part)
        if downloaded != blob.size or digest.hexdigest() != blob.digest:
            raise Unavailable("Bahan belum tersedia")
        file.seek(0)
        return file
    except Exception:
        file.close()
        raise Unavailable("Bahan belum tersedia") from None


def deliver_approved(blob, *, authorize, session_factory):
    """Inject only a server-built authorization callback and approved registry entry.

    Returns None on denied access, Unavailable for bad/unavailable data. Checks
    current authorization again immediately before sending (e.g. revoked or
    expired during staging). Keep quota reservation/idempotency in the caller,
    never in authorize or in this helper. Never pass a client's raw ID or name.
    """
    from flask import send_file

    if authorize() is not True:
        return None
    with session_factory() as session:
        f = verified_stream(blob, session)
    try:
        if authorize() is not True:
            f.close()
            return None
        response = send_file(f, mimetype=blob.mimetype, as_attachment=True,
                             download_name=blob.filename, conditional=False,
                             etag=False, max_age=0)
        response.content_length = blob.size
        response.headers.update({"Cache-Control":"private, no-store",
            "Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff"})
        return response
    except Exception:
        f.close()
        raise
