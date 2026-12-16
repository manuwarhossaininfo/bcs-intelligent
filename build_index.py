import json
import os
import re
import string
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Set, Tuple

import pymupdf

WORKSPACE_DIR = Path(r"d:\bcs intelligent")
OUTPUT_FILE = WORKSPACE_DIR / "bcs-streamlit-app" / "knowledge_index.json"
EXCLUDED_DIRS = {
    "bcs-streamlit-app",
    "study-sheet-app",
    ".git",
    "__pycache__",
    "Windows",
    "Program Files",
    "Program Files (x86)",
    "ProgramData",
    "AppData",
    "$Recycle.Bin",
    "System Volume Information",
    "node_modules",
}

BCS_PATH_RE = re.compile(
    r"bcs|বিসিএস|job|solution|prili|written|bangla|বাংলা|english|literature|grammar|ict|gk|general|affairs|"
    r"বাংলাদেশ|আন্তর্জাতিক|সংবিধান|বিজ্ঞান|ভূগোল|গণিত|মানসিক|প্রশ্ন|ব্যাংক|oracle|mp3|assurance|professor|"
    r"inception|digest|samprotik|সাম্প্রতিক|কারেন্ট|current|vocabulary|idiom|math|editorial|newspaper|লিখিত",
    re.IGNORECASE,
)

EXAM_TAG_RE = re.compile(
    r"\b(?:[1-5][0-9])(?:st|nd|rd|th)\b"
    r"|(?:[১০-৫][০-৯])তম"
    r"|\b(?:BCS|PSC|NSI|NTRCA|Non-Cadre|Sub-Registrar|Bank)\b"
    r"|(?:বিসিএস|পিএসসি|নন-ক্যাডার|প্রতিরক্ষা|ব্যাংক|প্রাথমিক|সাব-রেজিস্ট্রার)"
    r"|\b20[12][0-9]\b|২০[১২][০-৯]",
    re.IGNORECASE,
)

STOP_LINES = (
    "Follow Page:",
    "Join Facebook Group:",
    "Youtube Channel:",
    "[BCS Intelligence]",
    "Prepared by:",
)


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        elif tag in ("p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th"):
            self.chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip > 0:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip == 0 and data.strip():
            self.chunks.append(data)


def clean_line(line: str) -> str:
    line = re.sub(r"\s+", " ", line).strip()
    for s in STOP_LINES:
        if s in line:
            return ""
    return line


def extract_html_text(html_path: Path) -> str:
    raw = html_path.read_text(encoding="utf-8", errors="ignore")
    parser = TextExtractor()
    parser.feed(raw)
    return "".join(parser.chunks)


def process_lines(pages_iter, max_exam_hits: int, max_key_lines: int) -> Dict[str, object]:
    exam_lines: List[Dict[str, object]] = []
    key_lines: List[str] = []
    seen_lines: Set[str] = set()
    exam_count = 0

    for page_num, text in pages_iter:
        if len(exam_lines) >= max_exam_hits and len(key_lines) >= max_key_lines:
            break
        for raw_line in text.splitlines():
            line = clean_line(raw_line)
            if len(line) < 8 or line in seen_lines:
                continue
            seen_lines.add(line)

            tags = EXAM_TAG_RE.findall(line)
            if tags and len(exam_lines) < max_exam_hits:
                exam_lines.append(
                    {
                        "page": page_num,
                        "tags": list(dict.fromkeys(tags))[:4],
                        "line": line[:200],
                    }
                )
                exam_count += 1
            elif len(key_lines) < max_key_lines and (
                line.startswith(("●", "•", "➔", "-", "প্রশ্ন", "উত্তর", "Q."))
                or "-" in line
                or ":" in line
                or "?" in line
                or len(line) >= 35
            ):
                key_lines.append(f"[p.{page_num}] {line[:160]}")

    return {"exam_hits": exam_lines, "key_lines": key_lines, "exam_count": exam_count}


def discover_files() -> List[Tuple[Path, bool]]:
    """Return list of (path, is_primary_workspace)."""
    results: List[Tuple[Path, bool]] = []
    seen_name_size: Set[Tuple[str, int]] = set()

    # 1. Primary workspace: D:\bcs intelligent (all PDF & HTML)
    for p in sorted(WORKSPACE_DIR.rglob("*")):
        if not p.is_file():
            continue
        if p.suffix.lower() not in (".pdf", ".html", ".htm"):
            continue
        if any(part in EXCLUDED_DIRS for part in p.relative_to(WORKSPACE_DIR).parts):
            continue
        size = p.stat().st_size
        if size == 0:
            continue
        seen_name_size.add((p.name.lower(), size))
        results.append((p, True))

    # 2. All local drives for BCS-related PDFs
    for letter in string.ascii_uppercase:
        root = f"{letter}:\\"
        if not os.path.exists(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root, topdown=True):
            dirnames[:] = [
                d for d in dirnames
                if d not in EXCLUDED_DIRS and not d.startswith(".")
            ]
            if dirpath.lower().startswith(str(WORKSPACE_DIR).lower()):
                continue
            for fn in filenames:
                if not fn.lower().endswith(".pdf"):
                    continue
                full_p = Path(dirpath) / fn
                full_str = str(full_p)
                if not BCS_PATH_RE.search(full_str):
                    continue
                try:
                    size = full_p.stat().st_size
                except OSError:
                    continue
                if size == 0:
                    continue
                key = (fn.lower(), size)
                if key in seen_name_size:
                    continue
                seen_name_size.add(key)
                results.append((full_p, False))

    return results


def index_all() -> Dict[str, object]:
    # Suppress noisy MuPDF stderr warnings for malformed font/color profiles
    pymupdf.TOOLS.mupdf_display_errors(False)
    pymupdf.TOOLS.mupdf_display_warnings(False)

    files = discover_files()
    sheets_index: List[Dict[str, object]] = []
    skipped_count = 0
    exam_facts_count = 0

    for file_path, is_primary in files:
        label = (
            str(file_path.relative_to(WORKSPACE_DIR))
            if is_primary
            else str(file_path)
        )
        suffix = file_path.suffix.lower()
        max_exam = (200 if is_primary else 35)
        max_key = (120 if is_primary else 20)

        try:
            if suffix == ".pdf":
                doc = pymupdf.open(str(file_path))
                pages_count = len(doc)
                res = process_lines(
                    ((i + 1, doc[i].get_text("text") or "") for i in range(pages_count)),
                    max_exam_hits=max_exam,
                    max_key_lines=max_key,
                )
                doc.close()
            else:
                text = extract_html_text(file_path)
                pages_count = 1
                res = process_lines([(1, text)], max_exam_hits=max_exam, max_key_lines=max_key)
        except Exception:
            skipped_count += 1
            continue

        exam_facts_count += res["exam_count"]
        sheets_index.append(
            {
                "file": label,
                "pages": pages_count,
                "exam_hits": res["exam_hits"],
                "key_lines": res["key_lines"],
            }
        )

    return {
        "total_pdfs": len(sheets_index),
        "total_exam_hits": exam_facts_count,
        "skipped_count": skipped_count,
        "sheets": sheets_index,
    }


if __name__ == "__main__":
    index_data = index_all()
    OUTPUT_FILE.write_text(
        json.dumps(index_data, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    size_mb = OUTPUT_FILE.stat().st_size / (1024 * 1024)
    print(
        f"Indexed {index_data['total_pdfs']} files ({index_data['total_exam_hits']} exam-tagged lines, {size_mb:.2f} MB, skipped {index_data['skipped_count']}) -> {OUTPUT_FILE}"
    )
