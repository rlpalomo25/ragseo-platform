"""Read and normalise SERP exports from the shared Google Drive folder.

The research workflow writes two generations of exports into one folder:

* ``SERP Intelligence COMPLETE ANALYSIS`` JSON files: a structured analysis of
  one keyword on one date (page-type dominance, top URLs, content gaps, AI
  Overview coverage, competitor themes).
* SerpApi-style text exports: organic results, related questions, AI Overview
  markdown and a small position tracker. These only exist for some older runs.

Both shapes are normalised into the same run record so the reporting view can
show every keyword without knowing which era of export produced it. The module
keeps a short-lived in-process cache; Drive remains the source of truth and
nothing is ever written back to it.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from app.services.google_drive import DriveClient, DriveError, DriveFile

ANALYSIS_MARKER = "serp intelligence complete analysis"
CACHE_TTL_SECONDS = 10 * 60

FOLDER_RE = re.compile(r"^(?P<date>\d{4}-\d{2}-\d{2})_(?P<keyword>.+)$")
SECTION_RE = re.compile(r"^-\s+\*\*(?P<section>[^*]+)\*\*:\s*$")
BLOCK_START_RE = re.compile(r"^\s{2}-\s*$")
FIELD_RE = re.compile(r"^\s{4}-\s+\*\*(?P<key>[^*]+)\*\*:\s?(?P<value>.*)$")
CITATION_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+)\)")

_cache_lock = threading.Lock()
_build_lock = threading.Lock()
_cache: dict[str, Any] = {"built_at": 0.0, "report": None}
_thread_state = threading.local()


# --------------------------------------------------------------------------- #
# JSON repair
# --------------------------------------------------------------------------- #

def _strip_wrapper(text: str) -> str | None:
    value = text.lstrip("\ufeff \t\r\n")
    if value.startswith("```"):
        newline = value.find("\n")
        if newline != -1:
            value = value[newline + 1 :]
    start = value.find("{")
    if start == -1:
        return None
    value = value[start:]
    fence = value.rfind("```")
    if fence != -1:
        value = value[:fence]
    return value.rstrip() or None


def _drop_stray_quotes(text: str) -> str:
    """Drop an accidental quote between a closer and the next delimiter.

    A few analyses contain ``"…"]", "next"``. JSON sees that quote as the
    start of a new string and then fails on the comma. Only the narrow pattern
    after ``]``/``}`` is touched.
    """
    out: list[str] = []
    in_string = False
    escaped = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            previous = next((item for item in reversed(out) if not item.isspace()), "")
            lookahead = index + 1
            while lookahead < len(text) and text[lookahead].isspace():
                lookahead += 1
            following = text[lookahead] if lookahead < len(text) else ""
            if previous in "]}" and (following in ",}]" or following == ""):
                index += 1
                continue
            in_string = True
        out.append(char)
        index += 1
    return "".join(out)


def _escape_control_characters(text: str) -> str:
    """Escape raw newlines/tabs that appear inside a JSON string."""
    out: list[str] = []
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                out.append(char)
                escaped = False
                continue
            if char == "\\":
                out.append(char)
                escaped = True
                continue
            if char == '"':
                out.append(char)
                in_string = False
                continue
            if char == "\n":
                out.append("\\n")
                continue
            if char == "\r":
                out.append("\\r")
                continue
            if char == "\t":
                out.append("\\t")
                continue
            if ord(char) < 0x20:
                out.append(" ")
                continue
            out.append(char)
        else:
            if char == '"':
                in_string = True
            out.append(char)
    return "".join(out)


def _balance_structures(text: str) -> str:
    """Drop unmatched closers and close containers left open by truncation."""
    stack: list[str] = []
    out: list[str] = []
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            out.append(char)
            continue
        if char in "{[":
            stack.append("}" if char == "{" else "]")
            out.append(char)
            continue
        if char in "}]":
            if stack and stack[-1] == char:
                stack.pop()
                out.append(char)
            continue
        out.append(char)
    value = "".join(out).rstrip()
    if in_string:
        value += '"'
    value = value.rstrip()
    while value.endswith(",") or value.endswith(":"):
        value = value[:-1].rstrip()
    return value + "".join(reversed(stack))


def _strip_trailing_commas(text: str) -> str:
    out: list[str] = []
    in_string = False
    escaped = False
    index = 0
    while index < len(text):
        char = text[index]
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == ",":
            lookahead = index + 1
            while lookahead < len(text) and text[lookahead].isspace():
                lookahead += 1
            if lookahead < len(text) and text[lookahead] in "}]":
                index += 1
                continue
        out.append(char)
        index += 1
    return "".join(out)


def parse_json_document(text: str) -> dict[str, Any] | None:
    """Return the first JSON object in ``text``, repairing common export noise."""
    value = _strip_wrapper(text)
    if not value:
        return None
    decoder = json.JSONDecoder()
    dequoted = _drop_stray_quotes(value)
    candidates = [
        value,
        dequoted,
        _strip_trailing_commas(_balance_structures(_escape_control_characters(dequoted))),
    ]
    for candidate in candidates:
        try:
            parsed, _ = decoder.raw_decode(candidate)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


# --------------------------------------------------------------------------- #
# Small normalisers
# --------------------------------------------------------------------------- #

def _as_text(value: Any, default: str = "") -> str:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or default
    if value is None:
        return default
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return default


def _as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "present", "1"}:
            return True
        if lowered in {"false", "no", "absent", "none", "0", ""}:
            return False
    if value is None:
        return None
    return bool(value)


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            return None
    return None


def _text_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        text = _as_text(item)
        if text:
            out.append(text)
    return out


def _text_map(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    out: dict[str, str] = {}
    for key, item in value.items():
        text = _as_text(item)
        if text:
            out[str(key)] = text
    return out


def _domain_of(url: str | None) -> str | None:
    if not url:
        return None
    try:
        host = urlparse(url).netloc.lower()
    except ValueError:
        return None
    if host.startswith("www."):
        host = host[4:]
    return host or None


def _kind_of(name: str) -> str:
    lowered = name.lower()
    if ANALYSIS_MARKER in lowered:
        return "analysis"
    if "ai overview" in lowered:
        return "ai_overview"
    if "all websites position" in lowered:
        return "positions"
    if "h1-h3" in lowered:
        return "headings"
    if "organic results" in lowered:
        return "organic"
    if "related questions" in lowered:
        return "questions"
    return "other"


def _folder_meta(folder: str) -> tuple[str | None, str]:
    top = folder.split("/", 1)[0].strip()
    match = FOLDER_RE.match(top)
    if match:
        return match.group("date"), match.group("keyword").strip().strip('"')
    return None, top or "Unfiled"


def _run_id(folder: str) -> str:
    return hashlib.sha256(folder.encode("utf-8")).hexdigest()[:16]


# --------------------------------------------------------------------------- #
# SerpApi text exports
# --------------------------------------------------------------------------- #

def _section_lines(text: str, section: str) -> list[str]:
    lines = text.splitlines()
    start = None
    pattern = re.compile(rf"^-\s+\*\*{re.escape(section)}\*\*:\s*$")
    for index, line in enumerate(lines):
        if pattern.match(line):
            start = index + 1
            break
    if start is None:
        return []
    end = len(lines)
    for index in range(start, len(lines)):
        if SECTION_RE.match(lines[index]):
            end = index
            break
    return lines[start:end]


def _blocks(lines: list[str]) -> list[dict[str, str]]:
    blocks: list[dict[str, str]] = []
    current: list[str] | None = None
    for line in lines:
        if BLOCK_START_RE.match(line):
            if current is not None:
                blocks.append(_fields(current))
            current = []
            continue
        if current is not None:
            current.append(line)
    if current is not None:
        blocks.append(_fields(current))
    return [block for block in blocks if block]


def _fields(lines: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in lines:
        match = FIELD_RE.match(line)
        if not match:
            continue
        key = match.group("key").strip()
        value = match.group("value").strip()
        if value:
            fields[key] = value
    return fields


def parse_organic_results(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for block in _blocks(_section_lines(text, "organic_results")):
        url = block.get("link")
        rows.append(
            {
                "rank": _as_int(block.get("position")),
                "url": url,
                "domain": _domain_of(url),
                "title": block.get("title"),
                "snippet": block.get("snippet"),
                "page_type": None,
                "content_format": None,
                "authority_signatures": None,
                "key_points": [],
            }
        )
    rows.sort(key=lambda row: row["rank"] if row["rank"] is not None else 999)
    return rows


def parse_related_questions(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for block in _blocks(_section_lines(text, "related_questions")):
        question = block.get("question")
        if not question:
            continue
        rows.append(
            {
                "question": question,
                "type": block.get("type"),
                "snippet": block.get("snippet"),
                "title": block.get("title"),
                "link": block.get("link"),
            }
        )
    return rows


def parse_ai_overview(text: str) -> dict[str, Any]:
    value = text.strip()
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        # Some exports are a JSON-quoted string with escaped newlines rather
        # than literal markdown, so decode the string before splitting it.
        try:
            decoded = json.loads(value)
        except (json.JSONDecodeError, ValueError):
            decoded = value[1:-1].replace("\\n", "\n").replace("\\r", "\r").replace("\\t", "\t")
        value = decoded if isinstance(decoded, str) else value[1:-1]
    splitter = re.compile(r"(?im)^#{1,6}\s*Sources?\s*&\s*Citations\s*$")
    parts = splitter.split(value, maxsplit=1)
    summary = parts[0].strip()
    citations: list[dict[str, str]] = []
    seen: set[str] = set()
    for title, url in CITATION_RE.findall(parts[1] if len(parts) > 1 else ""):
        if url in seen:
            continue
        seen.add(url)
        citations.append({"title": title.strip(), "url": url})
    summary = re.sub(r"(?im)^#{1,6}\s*.*AI Overview.*\n+", "", summary, count=1).strip()
    return {
        "present": bool(summary or citations),
        "summary": summary,
        "cited_sources": [item["url"] for item in citations],
        "citations": citations,
    }


# --------------------------------------------------------------------------- #
# Analysis normalisation
# --------------------------------------------------------------------------- #

def _normalise_urls(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    rows: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        url = _as_text(item.get("url") or item.get("link"))
        domain = _as_text(item.get("domain")) or _domain_of(url)
        rows.append(
            {
                "rank": _as_int(item.get("rank") if item.get("rank") is not None else item.get("position")),
                "url": url or None,
                "domain": domain or None,
                "title": _as_text(item.get("title")) or None,
                "page_type": _as_text(item.get("page_type")) or None,
                "content_format": _as_text(item.get("content_format")) or None,
                "authority_signatures": _as_text(item.get("authority_signatures")) or None,
                "key_points": _text_list(item.get("key_points")),
                "snippet": _as_text(item.get("snippet")) or None,
            }
        )
    rows.sort(key=lambda row: row["rank"] if row["rank"] is not None else 999)
    return rows


def _normalise_competitors(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    rows: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        point = _as_text(item.get("point"))
        if not point:
            continue
        rows.append(
            {
                "point": point,
                "made_by": _text_list(item.get("made_by")),
                "frequency": _as_int(item.get("frequency")),
            }
        )
    rows.sort(key=lambda row: (-(row["frequency"] or 0), row["point"].lower()))
    return rows


def _normalise_formats(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    rows: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        label = _as_text(item.get("format"))
        if not label:
            continue
        rows.append(
            {
                "format": label,
                "count": _as_int(item.get("count")),
                "example_urls": _text_list(item.get("example_urls")),
            }
        )
    return rows


def _sample_context(payload: dict[str, Any]) -> dict[str, str | None]:
    """Pull search location/language/device from an analysis payload if recorded."""
    sources: list[dict[str, Any]] = [payload]
    for key in ("search_parameters", "searchParameters", "sample", "serp_sample"):
        nested = payload.get(key)
        if isinstance(nested, dict):
            sources.append(nested)

    def first(*keys: str) -> str | None:
        for source in sources:
            for key in keys:
                value = _as_text(source.get(key))
                if value:
                    return value
        return None

    return {
        "location": first("location", "gl", "country", "region"),
        "language": first("language", "hl", "locale"),
        "device": first("device", "device_type"),
    }


def _normalise_analysis(payload: dict[str, Any]) -> dict[str, Any]:
    page = payload.get("page_type_dominance")
    page = page if isinstance(page, dict) else {}
    ai = payload.get("ai_overview")
    ai = ai if isinstance(ai, dict) else {}
    cited = _text_list(ai.get("cited_sources"))
    present = _as_bool(ai.get("present"))
    if present is None:
        present = bool(cited)
    review = _as_bool(payload.get("requires_human_review"))
    notes = payload.get("notes")
    return {
        "serp_intel_id": _as_text(payload.get("serp_intel_id")) or None,
        "keyword": _as_text(payload.get("keyword")),
        "analysis_date": _as_text(payload.get("analysis_date")) or None,
        "page_type": {
            "primary_type": _as_text(page.get("primary_type"), "unknown"),
            "confidence": _as_text(page.get("confidence"), "unknown"),
            "evidence": _text_list(page.get("evidence")),
        },
        "ranking_patterns": _text_map(payload.get("ranking_patterns")),
        "dominant_formats": _normalise_formats(payload.get("dominant_formats")),
        "top_urls": _normalise_urls(payload.get("top_urls")),
        "content_gaps": _text_list(payload.get("content_gaps")),
        "ai_overview": {
            "present": bool(present),
            "summary": _as_text(ai.get("summary")),
            "cited_sources": cited,
            "citations": [
                {"title": _domain_of(url) or url, "url": url} for url in cited
            ],
        },
        "competitor_coverage": _normalise_competitors(payload.get("competitor_coverage")),
        "serp_features_targeted": _text_list(payload.get("serp_features_targeted")),
        "requires_human_review": review,
        "notes": _as_text(notes),
        "sample_context": _sample_context(payload),
    }


# --------------------------------------------------------------------------- #
# Run assembly
# --------------------------------------------------------------------------- #

def _read_text(client: DriveClient, file: DriveFile) -> tuple[str | None, str | None]:
    try:
        raw, _ = client.download(file)
    except DriveError as exc:
        return None, str(exc)
    except Exception as exc:  # pragma: no cover - defensive around the API client
        return None, f"Could not download {file.name}: {exc}"
    return raw.decode("utf-8", "replace"), None


def _thread_client() -> DriveClient:
    """One Drive client per worker: the underlying HTTP transport is not shared."""
    client = getattr(_thread_state, "client", None)
    if client is None:
        client = DriveClient()
        _thread_state.client = client
    return client


def _prefetch(files: list[DriveFile]) -> dict[str, tuple[str | None, str | None]]:
    """Download the files the report can parse, concurrently and once each."""
    wanted = [
        file
        for file in files
        if _kind_of(file.name)
        in {"analysis", "ai_overview", "organic", "questions", "positions"}
    ]
    if not wanted:
        return {}
    texts: dict[str, tuple[str | None, str | None]] = {}

    def read(file: DriveFile) -> tuple[str, str | None, str | None]:
        text, error = _read_text(_thread_client(), file)
        return file.id, text, error

    with ThreadPoolExecutor(max_workers=min(8, len(wanted))) as pool:
        futures = {pool.submit(read, file): file for file in wanted}
        for future in as_completed(futures):
            file = futures[future]
            try:
                file_id, text, error = future.result()
            except Exception as exc:  # pragma: no cover - defensive around the API client
                file_id, text, error = file.id, None, f"Could not download {file.name}: {exc}"
            texts[file_id] = (text, error)
    return texts


def _empty_run(folder: str, files: list[DriveFile]) -> dict[str, Any]:
    date, keyword = _folder_meta(folder)
    return {
        "run_id": _run_id(folder),
        "keyword": keyword,
        "analysis_date": date,
        "folder": folder or "Unfiled",
        "file_count": len(files),
        "source_files": sorted(file.name for file in files),
        "parse_status": "not_provided",
        "parse_error": None,
        "data_source": "files_only",
        "serp_intel_id": None,
        "page_type": {"primary_type": "unknown", "confidence": "unknown", "evidence": []},
        "ranking_patterns": {},
        "dominant_formats": [],
        "top_urls": [],
        "content_gaps": [],
        "ai_overview": {"present": False, "summary": "", "cited_sources": [], "citations": []},
        "competitor_coverage": [],
        "serp_features_targeted": [],
        "requires_human_review": None,
        "notes": "",
        "related_questions": [],
        "tracked_positions": [],
        # Where/when the SERP was sampled. An AI Overview seen here is one
        # observation for this query, place, device and time, not a fact
        # about Google everywhere. Unknown fields stay None.
        "sample": {
            "provider": "SERP Drive analysis",
            "location": None,
            "language": None,
            "device": None,
            "observed_at": date,
        },
    }


def _build_run(
    folder: str,
    files: list[DriveFile],
    texts: dict[str, tuple[str | None, str | None]],
) -> dict[str, Any]:
    run = _empty_run(folder, files)
    by_kind: dict[str, list[DriveFile]] = defaultdict(list)
    for file in files:
        by_kind[_kind_of(file.name)].append(file)

    analysis_files = sorted(by_kind["analysis"], key=lambda file: file.name)
    analysis_payload: dict[str, Any] | None = None
    status = "not_provided" if not analysis_files else "unparsed"
    error: str | None = None

    for candidate in analysis_files:
        if candidate.size == 0:
            status = "empty"
            error = "The analysis file is empty."
            continue
        text, read_error = texts.get(candidate.id, (None, "The file was not downloaded."))
        if text is None:
            status = "unparsed"
            error = read_error
            continue
        payload = parse_json_document(text)
        if payload and _as_text(payload.get("keyword")):
            analysis_payload = payload
            status = "parsed"
            error = None
            break
        status = "unparsed"
        error = "The analysis file did not contain a readable JSON report."

    if analysis_payload:
        normalised = _normalise_analysis(analysis_payload)
        sample_context = normalised.pop("sample_context")
        run.update(normalised)
        if not run["analysis_date"]:
            run["analysis_date"] = _folder_meta(folder)[0]
        run["sample"] = {**run["sample"], **sample_context, "observed_at": run["analysis_date"]}
        if not run["keyword"]:
            run["keyword"] = _folder_meta(folder)[1]
        run["data_source"] = "analysis"

    run["parse_status"] = status
    run["parse_error"] = error

    # Related questions and the position tracker only exist for some runs. They
    # are independent of the structured analysis and are parsed when present.
    if by_kind["questions"]:
        text, _ = texts.get(by_kind["questions"][0].id, (None, None))
        if text:
            run["related_questions"] = parse_related_questions(text)

    if by_kind["positions"]:
        text, _ = texts.get(by_kind["positions"][0].id, (None, None))
        if text:
            payload = parse_json_document(text) or {}
            rankings = payload.get("rankings") if isinstance(payload, dict) else None
            if isinstance(rankings, list):
                positions: list[dict[str, Any]] = []
                for item in rankings:
                    if not isinstance(item, dict):
                        continue
                    domain = _as_text(item.get("domain"))
                    if not domain:
                        continue
                    positions.append(
                        {
                            "domain": domain,
                            "found": _as_bool(item.get("found")),
                            "position": _as_int(item.get("position")),
                            "page_found": _as_text(item.get("page_found")) or None,
                        }
                    )
                run["tracked_positions"] = positions

    # Fall back to raw search exports when no structured analysis exists (or it
    # could not be read), so every run with data still has something useful.
    if not run["top_urls"] and by_kind["organic"]:
        text, _ = texts.get(by_kind["organic"][0].id, (None, None))
        if text:
            run["top_urls"] = parse_organic_results(text)
            if run["top_urls"]:
                run["data_source"] = "search_exports" if not analysis_payload else run["data_source"]

    if not run["ai_overview"]["present"] and not run["ai_overview"]["cited_sources"] and by_kind["ai_overview"]:
        text, _ = texts.get(by_kind["ai_overview"][0].id, (None, None))
        if text:
            overview = parse_ai_overview(text)
            if overview["present"]:
                run["ai_overview"] = overview
                if not analysis_payload:
                    run["data_source"] = "search_exports"

    return run


def _build_report() -> dict[str, Any]:
    client = DriveClient()
    folder_name = client.folder_name()
    files = client.list_folder()

    groups: dict[str, list[DriveFile]] = defaultdict(list)
    for file in files:
        groups[file.folder or ""].append(file)

    texts = _prefetch(files)
    runs = [
        _build_run(folder, group, texts) for folder, group in groups.items()
    ]
    runs = [run for run in runs if run["file_count"] > 0]
    runs.sort(key=lambda run: run["keyword"].casefold())
    runs.sort(key=lambda run: run["analysis_date"] or "", reverse=True)

    parsed = [run for run in runs if run["parse_status"] == "parsed"]
    dates = sorted({run["analysis_date"] for run in runs if run["analysis_date"]}, reverse=True)
    page_types = Counter(run["page_type"]["primary_type"] for run in parsed)
    page_types.pop("unknown", None)

    settings_url = None
    try:
        from app.config import get_settings

        settings_url = get_settings().serp_drive_folder_url
    except Exception:  # pragma: no cover - configuration is optional here
        settings_url = None

    summary = {
        "runs": len(runs),
        "keywords": len({run["keyword"].casefold() for run in runs if run["keyword"]}),
        "analyses": len(parsed),
        "files": len(files),
        "needs_review": sum(1 for run in parsed if run["requires_human_review"] is True),
        "ai_overviews": sum(1 for run in runs if run["ai_overview"]["present"]),
        "unparsed": sum(1 for run in runs if run["parse_status"] == "unparsed"),
        "empty": sum(1 for run in runs if run["parse_status"] == "empty"),
        "missing_analysis": sum(1 for run in runs if run["parse_status"] == "not_provided"),
        "latest_date": dates[0] if dates else None,
        "earliest_date": dates[-1] if dates else None,
    }

    return {
        "folder": {
            "id": client.folder_id,
            "name": folder_name,
            "url": settings_url or f"https://drive.google.com/drive/folders/{client.folder_id}",
        },
        "generated_at": datetime.now(UTC).isoformat(),
        "summary": summary,
        "dates": dates,
        "page_types": [
            {"type": label, "count": count} for label, count in page_types.most_common()
        ],
        "runs": runs,
    }


# --------------------------------------------------------------------------- #
# Public API used by the router
# --------------------------------------------------------------------------- #

def build_report(*, force: bool = False) -> dict[str, Any]:
    started = time.monotonic()
    with _cache_lock:
        cached = _cache["report"]
        if not force and cached is not None and started - _cache["built_at"] < CACHE_TTL_SECONDS:
            return cached

    # Serialise cold builds. A request that waited can reuse a report another
    # worker finished while it was queued instead of hitting Drive again.
    with _build_lock:
        with _cache_lock:
            cached = _cache["report"]
            if cached is not None and _cache["built_at"] >= started:
                return cached
        report = _build_report()
        with _cache_lock:
            _cache["report"] = report
            _cache["built_at"] = time.monotonic()
        return report


def _summary_run(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "run_id": run["run_id"],
        "keyword": run["keyword"],
        "analysis_date": run["analysis_date"],
        "folder": run["folder"],
        "parse_status": run["parse_status"],
        "parse_error": run["parse_error"],
        "page_type": run["page_type"],
        "ai_overview_present": run["ai_overview"]["present"],
        "sample": run.get("sample"),
        "top_url_count": len(run["top_urls"]),
        "content_gap_count": len(run["content_gaps"]),
        "question_count": len(run["related_questions"]),
        "requires_human_review": run["requires_human_review"],
        "file_count": run["file_count"],
        "data_source": run["data_source"],
        "serp_intel_id": run["serp_intel_id"],
    }


def public_report(report: dict[str, Any]) -> dict[str, Any]:
    return {
        "folder": report["folder"],
        "generated_at": report["generated_at"],
        "summary": report["summary"],
        "dates": report["dates"],
        "page_types": report["page_types"],
        "runs": [_summary_run(run) for run in report["runs"]],
    }


def find_run(report: dict[str, Any], run_id: str) -> dict[str, Any] | None:
    for run in report["runs"]:
        if run["run_id"] == run_id:
            return run
    return None
