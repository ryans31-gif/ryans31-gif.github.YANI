"""Safe document parser and structure-aware chunking adapters."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import PurePosixPath
from typing import Any, Protocol

from yani_backend.application.memory.exceptions import UnsupportedDocumentError


@dataclass(frozen=True, slots=True)
class ParsedSegment:
    content: str
    heading_path: str | None = None
    page_number: int | None = None
    start_line: int | None = None
    end_line: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    parser_name: str
    parser_version: str
    media_type: str
    segments: tuple[ParsedSegment, ...]


class DocumentParser(Protocol):
    name: str
    version: str

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument: ...


def _lines(content: str, *, metadata: dict[str, Any] | None = None) -> ParsedDocument:
    lines = content.splitlines()
    return ParsedDocument(
        parser_name="text",
        parser_version="1",
        media_type="text/plain",
        segments=(
            ParsedSegment(
                content=content, start_line=1, end_line=max(1, len(lines)), metadata=metadata or {}
            ),
        ),
    )


class TextHandler:
    name = "text"
    version = "1"

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument:
        del relative_path
        text = content.decode("utf-8", errors="replace")
        parsed = _lines(text)
        return ParsedDocument(
            self.name, self.version, media_type or parsed.media_type, parsed.segments
        )


class MarkdownHandler:
    name = "markdown"
    version = "1"

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument:
        del relative_path
        lines = content.decode("utf-8", errors="replace").splitlines()
        segments: list[ParsedSegment] = []
        current: list[str] = []
        heading: list[str] = []
        start = 1
        for number, line in enumerate(lines, 1):
            match = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
            if match and current:
                segments.append(
                    ParsedSegment(
                        "\n".join(current).strip(),
                        "/".join(heading) or None,
                        start_line=start,
                        end_line=number - 1,
                    )
                )
                current = []
            if match:
                level = len(match.group(1))
                heading = [*heading[: level - 1], match.group(2)]
                start = number
            current.append(line)
        if current:
            segments.append(
                ParsedSegment(
                    "\n".join(current).strip(),
                    "/".join(heading) or None,
                    start_line=start,
                    end_line=len(lines),
                )
            )
        return ParsedDocument(
            self.name,
            self.version,
            media_type or "text/markdown",
            tuple(segment for segment in segments if segment.content),
        )


class CodeHandler:
    name = "code"
    version = "1"
    _symbol = re.compile(
        r"^\s*(?:async\s+def|def|class|function|interface|type|struct|fn)\s+([A-Za-z_][\w]*)"
    )
    _imports = re.compile(r"^\s*(?:import\s+|from\s+\S+\s+import|#include\s+|require\()")

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument:
        text = content.decode("utf-8", errors="replace")
        lines = text.splitlines()
        symbols: list[tuple[int, str]] = []
        imports: list[str] = []
        for number, line in enumerate(lines, 1):
            match = self._symbol.match(line)
            if match:
                symbols.append((number, match.group(1)))
            if self._imports.match(line):
                imports.append(line.strip())
        metadata = {
            "language": PurePosixPath(relative_path).suffix.lstrip("."),
            "imports": imports,
            "symbols": [name for _, name in symbols],
        }
        segments: list[ParsedSegment] = []
        if symbols:
            for index, (start, name) in enumerate(symbols):
                end = symbols[index + 1][0] - 1 if index + 1 < len(symbols) else len(lines)
                segments.append(
                    ParsedSegment(
                        "\n".join(lines[start - 1 : end]).strip(),
                        heading_path=name,
                        start_line=start,
                        end_line=end,
                        metadata=metadata,
                    )
                )
        else:
            segments.append(
                ParsedSegment(text, metadata=metadata, start_line=1, end_line=max(1, len(lines)))
            )
        return ParsedDocument(self.name, self.version, media_type or "text/plain", tuple(segments))


class JsonHandler:
    name = "json"
    version = "1"

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument:
        del relative_path
        try:
            normalized = json.dumps(json.loads(content.decode("utf-8")), indent=2, sort_keys=True)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UnsupportedDocumentError("Invalid JSON document") from exc
        return ParsedDocument(
            self.name, self.version, media_type or "application/json", (ParsedSegment(normalized),)
        )


class YamlHandler:
    name = "yaml"
    version = "1"

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument:
        del relative_path
        text = content.decode("utf-8", errors="replace")
        return ParsedDocument(
            self.name, self.version, media_type or "application/yaml", (ParsedSegment(text),)
        )


class PdfHandler:
    name = "pdf"
    version = "1"

    def parse(self, *, content: bytes, relative_path: str, media_type: str) -> ParsedDocument:
        del relative_path
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise UnsupportedDocumentError("PDF parser dependency is not installed") from exc
        import io

        pages = []
        for number, page in enumerate(PdfReader(io.BytesIO(content)).pages, 1):
            pages.append(ParsedSegment(page.extract_text() or "", page_number=number))
        return ParsedDocument(
            self.name, self.version, media_type or "application/pdf", tuple(pages)
        )


class ParserRegistry:
    def __init__(self) -> None:
        self._handlers: dict[str, DocumentParser] = {
            ".md": MarkdownHandler(),
            ".markdown": MarkdownHandler(),
            ".txt": TextHandler(),
            ".json": JsonHandler(),
            ".yaml": YamlHandler(),
            ".yml": YamlHandler(),
            ".pdf": PdfHandler(),
        }
        self._code = CodeHandler()

    def for_path(self, relative_path: str, media_type: str | None = None) -> DocumentParser:
        suffix = PurePosixPath(relative_path).suffix.lower()
        if suffix in {
            ".py",
            ".ts",
            ".tsx",
            ".js",
            ".jsx",
            ".java",
            ".go",
            ".rs",
            ".c",
            ".cpp",
            ".h",
            ".cs",
            ".sql",
        }:
            return self._code
        try:
            return self._handlers[suffix]
        except KeyError as exc:
            raise UnsupportedDocumentError(
                f"No parser is registered for {media_type or suffix}"
            ) from exc


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    content: str
    heading_path: str | None
    page_number: int | None
    start_line: int | None
    end_line: int | None
    token_count: int
    checksum: str
    metadata: dict[str, Any]


class StructureAwareChunker:
    def __init__(self, *, max_tokens: int = 450, overlap_tokens: int = 50) -> None:
        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens

    def chunk(self, document: ParsedDocument) -> tuple[ChunkDraft, ...]:
        chunks: list[ChunkDraft] = []
        for segment in document.segments:
            words = segment.content.split()
            if not words:
                continue
            step = max(1, self.max_tokens - self.overlap_tokens)
            for offset in range(0, len(words), step):
                text = " ".join(words[offset : offset + self.max_tokens])
                chunks.append(
                    ChunkDraft(
                        content=text,
                        heading_path=segment.heading_path,
                        page_number=segment.page_number,
                        start_line=segment.start_line,
                        end_line=segment.end_line,
                        token_count=max(1, len(text) // 4),
                        checksum=sha256(text.encode("utf-8")).hexdigest(),
                        metadata=segment.metadata,
                    )
                )
                if offset + self.max_tokens >= len(words):
                    break
        return tuple(chunks)
