"""Section-aware, bounded text chunks with stable source locations."""

import hashlib
import os
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Chunk:
    heading: str
    page_number: int | None
    index: int
    content: str
    content_sha256: str


def chunk_settings() -> tuple[int, int]:
    size = max(300, min(int(os.getenv("CHUNK_CHARS", "900")), 3000))
    overlap = max(0, min(int(os.getenv("CHUNK_OVERLAP", "100")), size // 4))
    return size, overlap


def split_sections(text: str, default_heading: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    heading = default_heading
    lines: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^#{1,3}\s+(.+)$", line.strip())
        if match:
            if "\n".join(lines).strip():
                sections.append((heading, "\n".join(lines).strip()))
            heading = match.group(1).strip()[:160]
            lines = []
        else:
            lines.append(line)
    if "\n".join(lines).strip():
        sections.append((heading, "\n".join(lines).strip()))
    return sections


def make_chunks(pages: list[tuple[int | None, str]], default_heading: str) -> list[Chunk]:
    size, overlap = chunk_settings()
    result: list[Chunk] = []
    for page_number, page_text in pages:
        for heading, section in split_sections(page_text, default_heading if page_number is None else f"Page {page_number}"):
            clean = "\n".join(" ".join(line.split()) for line in section.splitlines()).strip()
            if not clean:
                continue
            start = 0
            while start < len(clean):
                end = min(start + size, len(clean))
                if end < len(clean):
                    boundary = clean.rfind(" ", start + size // 2, end)
                    if boundary > start:
                        end = boundary
                content = clean[start:end].strip()
                if content:
                    result.append(Chunk(heading, page_number, len(result), content, hashlib.sha256(content.encode()).hexdigest()))
                if end == len(clean):
                    break
                start = max(start + 1, end - overlap)
    return result
