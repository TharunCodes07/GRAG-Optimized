"""Compact source headers shared by both retrieval systems."""
from urllib.parse import urlparse


def source_evidence_block(text: str, *, source: str, title: str | None = None) -> str:
    title = " ".join(str(title or "").split())[:180]
    host = urlparse(source).netloc if "://" in source else ""
    label = f"{title} | {host}" if title and host else title or source
    return f"[Source {label}]\n{text}"
