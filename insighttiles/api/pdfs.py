"""Serves the pinned local copy of PDF source documents that claims cite.

The evidence pipeline extracted every claim and page number from these exact
files (see Data/), so they're served from disk here rather than re-fetched
from the original publisher on every request: a live fetch would make every
citation click depend on a third party's uptime, and risks the source
drifting out of sync with what claims actually say if the publisher
republishes the file.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

router = APIRouter()

PDF_DOCUMENTS: dict[str, dict[str, str]] = {
    "medpac-july-2026": {
        "filename": "July2026_MedPAC_DataBook_SEC.pdf",
        "local_path": "Data/MedPAC_DataBook_SEC.pdf",
    },
}

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")
_CHUNK_SIZE = 1024 * 1024


def _parse_range(range_header: Optional[str], size: int) -> Optional[tuple[int, int]]:
    """Parses a single-range `Range: bytes=start-end` header."""
    if not range_header:
        return None
    match = _RANGE_RE.match(range_header.strip())
    if not match:
        return None

    start_str, end_str = match.groups()
    if not start_str and not end_str:
        return None

    if not start_str:
        # Suffix range: last N bytes.
        suffix_length = int(end_str)
        start = max(0, size - suffix_length)
        end = size - 1
    else:
        start = int(start_str)
        end = int(end_str) if end_str else size - 1

    if start > end or start < 0 or end >= size:
        return None
    return start, end


def _iter_file(path: Path, start: int, end: int) -> Iterator[bytes]:
    with open(path, "rb") as f:
        f.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            chunk = f.read(min(_CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


@router.get("/api/pdfs/{document_id}")
def get_pdf(document_id: str, request: Request) -> Response:
    """Streams a pinned PDF from disk, honoring Range requests."""
    doc = PDF_DOCUMENTS.get(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Unknown document ID.")

    path = Path(doc["local_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF is not available locally.")

    size = path.stat().st_size
    range_header = request.headers.get("range")
    parsed = _parse_range(range_header, size)

    headers = {
        "Content-Disposition": f'inline; filename="{doc["filename"]}"',
        "Cache-Control": "public, max-age=86400, immutable",
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
    }

    if range_header and not parsed:
        headers["Content-Range"] = f"bytes */{size}"
        return Response(status_code=416, headers=headers)

    if parsed:
        start, end = parsed
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        headers["Content-Length"] = str(end - start + 1)
        return StreamingResponse(
            _iter_file(path, start, end),
            status_code=206,
            media_type="application/pdf",
            headers=headers,
        )

    headers["Content-Length"] = str(size)
    return StreamingResponse(
        _iter_file(path, 0, size - 1),
        status_code=200,
        media_type="application/pdf",
        headers=headers,
    )
