import json
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List

import pymupdf

WORKSPACE_DIR = Path(r"d:\bcs intelligent")
OUTPUT_FILE = WORKSPACE_DIR / "bcs-streamlit-app" / "knowledge_index.json"
EXCLUDED_DIRS = {"bcs-streamlit-app", "study-sheet-app", ".git", "__pycache__"}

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


def process_lines(
    pages_iter,
    max_exam_hits: int,
    max_key_lines: int,
) -> Dict[str, object]:
    exam_lines: List[Dict[str, object]] = []
    key_lines: List[str] = []
    seen_lines = set()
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
                        "tags": list(dict.fromkeys(tags))[:5],
                        "line": line[:220],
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
                key_lines.append(f"[p.{page_num}] {line[:190]}")

    return {
        "exam_hits": exam_lines,
        "key_lines": key_lines,
        "exam_count": exam_count,
    }


def index_all() -> Dict[str, object]:
    all_files = sorted(
        p
        for p in WORKSPACE_DIR.rglob("*")
        if p.is_file()
        and p.suffix.lower() in (".pdf", ".html", ".htm")
        and not any(part in EXCLUDED_DIRS for part in p.relative_to(WORKSPACE_DIR).parts)
    )

    sheets_index: List[Dict[str, object]] = []
    skipped_files: List[str] = []
    exam_facts_count = 0

    for file_path in all_files:
        if file_path.stat().st_size == 0:
            skipped_files.append(f"{file_path.name} (0 bytes)")
            continue

        rel_name = str(file_path.relative_to(WORKSPACE_DIR))
        suffix = file_path.suffix.lower()

        try:
            if suffix == ".pdf":
                doc = pymupdf.open(str(file_path))
                pages_count = len(doc)
                max_exam = 250 if pages_count > 40 else 150
                res = process_lines(
                    ((i + 1, doc[i].get_text("text") or "") for i in range(pages_count)),
                    max_exam_hits=max_exam,
                    max_key_lines=150,
                )
                doc.close()
            else:
                text = extract_html_text(file_path)
                pages_count = 1
                res = process_lines([(1, text)], max_exam_hits=150, max_key_lines=150)
        except Exception as exc:
            skipped_files.append(f"{rel_name} ({exc})")
            continue

        exam_facts_count += res["exam_count"]
        sheets_index.append(
            {
                "file": rel_name,
                "pages": pages_count,
                "exam_hits": res["exam_hits"],
                "key_lines": res["key_lines"],
            }
        )

    return {
        "total_pdfs": len(sheets_index),
        "total_exam_hits": exam_facts_count,
        "skipped_files": skipped_files,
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
        f"Indexed {index_data['total_pdfs']} files ({index_data['total_exam_hits']} exam-tagged lines, {size_mb:.2f} MB) -> {OUTPUT_FILE}"
    )
    if index_data["skipped_files"]:
        print("Skipped:", ", ".join(index_data["skipped_files"]))
