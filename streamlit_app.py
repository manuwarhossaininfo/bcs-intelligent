import base64
import csv
import html
import io
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
import streamlit as st

st.set_page_config(
    page_title="BCS Smart Sheet & News Prep",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="collapsed",
)

SUBJECTS = [
    "বাংলা সাহিত্য ও ব্যাকরণ",
    "English Literature & Grammar",
    "বাংলাদেশ বিষয়াবলি",
    "আন্তর্জাতিক বিষয়াবলি",
    "বিজ্ঞান ও ICT",
    "ভূগোল ও পরিবেশ",
    "গণিত ও মানসিক দক্ষতা",
    "Newspaper & Editorial",
    "অন্যান্য",
]

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_API_URL = "https://generativelanguage.googleapis.com/v1beta"
WORKSPACE_DIR = Path(r"d:\bcs intelligent")
INDEX_PATH = Path(__file__).parent / "knowledge_index.json"

BANGLA_AND_HUMANOID_RULES = """
BANGLA SPELLING & HUMANOID WRITING STANDARDS (STRICTLY ENFORCE):
1. প্রমিত বাংলা বানান (Bangla Academy Standard):
   - Always follow standard Bangla Academy spelling: বিষয়াবলি, শ্রেণি, নীতি, জাতি, কিংবদন্তি, সরকারি, বেসরকারি, বাংলাদেশি, কার্যকর, সমীচীন, নিরীক্ষণ, ভৌগোলিক, স্বায়ত্তশাসন, উৎস, ব্যাকরণ, সাহিত্য, পুঁজিবাদ, দায়বদ্ধতা, পরিপ্রেক্ষিত, বিশ্লেষণ।
   - Be extra careful with ী vs ি, ড় vs র vs ঢ়, য় vs য, ৎ vs ত, ং vs ঙ, শ/ষ/স, and conjuncts (যুক্তবর্ণ). Never output broken/corrupted Bangla words or clumsy transliterations.
2. মানবিক, প্রাঞ্জল ও সাবলীল লেখনী (Natural Humanoid Tone):
   - Write like an experienced, warm, articulate Bangladeshi BCS mentor and senior columnist — NOT like a robotic AI template.
   - AVOID robotic AI clichés such as "উপসংহারে বলা যায় যে", "পরিশেষে উল্লেখ্য যে", "অত্যন্ত গুরুত্বপূর্ণ ভূমিকা পালন করে", "বহুমুখী পদক্ষেপ গ্রহণ করা আবশ্যক", or repetitive formulaic sentence openers.
   - Vary sentence length and rhythm; use natural Bangla/English transitions (যেমন: "বস্তুত", "অন্যদিকে", "তবে বাস্তবতা হলো", "এই প্রেক্ষাপটে", "লক্ষণীয় যে") so every explanation, editorial note, and written guide reads like thoughtful human writing.
"""

BANGLISH_TO_BENGALI = {
    "kazi": "কাজী",
    "nazrul": "নজরুল",
    "nojrul": "নজরুল",
    "islam": "ইসলাম",
    "rabindranath": "রবীন্দ্রনাথ",
    "robindronath": "রবীন্দ্রনাথ",
    "tagore": "ঠাকুর",
    "thakur": "ঠাকুর",
    "bangladesh": "বাংলাদেশ",
    "bangla": "বাংলা",
    "constitution": "সংবিধান",
    "songbidhan": "সংবিধান",
    "liberation": "মুক্তিযুদ্ধ",
    "muktijuddho": "মুক্তিযুদ্ধ",
    "charyapada": "চর্যাপদ",
    "choryapod": "চর্যাপদ",
    "somash": "সমাস",
    "samas": "সমাস",
    "sondhi": "সন্ধি",
    "sandhi": "সন্ধি",
    "karok": "কারক",
    "uposorgo": "উপসর্গ",
    "economy": "অর্থনীতি",
    "orthoniti": "অর্থনীতি",
    "inflation": "মুদ্রাস্ফীতি",
    "geography": "ভূগোল",
    "vugol": "ভূগোল",
    "science": "বিজ্ঞান",
    "biggan": "বিজ্ঞান",
    "biology": "জীববিজ্ঞান",
    "jibbiggan": "জীববিজ্ঞান",
    "environment": "পরিবেশ",
    "poribesh": "পরিবেশ",
    "international": "আন্তর্জাতিক",
    "history": "ইতিহাস",
    "itihas": "ইতিহাস",
    "modhusudon": "মধুসূদন",
    "madhusudan": "মধুসূদন",
    "michael": "মাইকেল",
    "jasimuddin": "জসীমউদ্দীন",
    "jibanananda": "জীবনানন্দ",
    "begum": "বেগম",
    "rokeya": "রোকেয়া",
    "bankim": "বঙ্কিম",
    "sarat": "শরৎ",
    "sharat": "শরৎ",
}


STOPWORDS = {
    "bcs", "বিসিএস", "written", "রিটেন", "লিখিত", "prili", "preliminary", "প্রিলি",
    "bangla", "বাংলা", "english", "ইংরেজি", "literature", "সাহিত্য", "grammar", "ব্যাকরণ",
    "affairs", "বিষয়াবলি", "care", "exam", "পরীক্ষা", "question", "প্রশ্ন", "mcq",
    "pdf", "sheet", "শিট", "note", "নোট", "important", "গুরুত্বপূর্ণ", "details", "full",
    "topic", "টপিক", "and", "the", "for", "with", "from", "into", "about", "what", "how",
    "কোন", "কী", "কি", "এর", "ও", "এবং", "হয়", "হয়", "হলো", "করে", "থেকে", "দিয়ে",
}

JUNK_LINE_RE = re.compile(
    r"disclaimer|engineer'?s\s*bcs|bcs\s*care|46\s*bcs\s*written|follow\s*page|whatsapp|youtube|facebook|telegram|t\.me/|http|prepared\s*by",
    re.IGNORECASE,
)


def is_junk_line(line: str) -> bool:
    if len(line.strip()) < 14:
        return True
    if JUNK_LINE_RE.search(line):
        return True
    return False


def expand_query_terms(query: str) -> List[str]:
    raw_words = [w.strip().lower() for w in re.split(r"[\s,.;:?!()\[\]/\\-]+", query) if len(w.strip()) >= 2]
    expanded: List[str] = []
    for w in raw_words:
        if w in STOPWORDS:
            continue
        if w not in expanded:
            expanded.append(w)
        if w in BANGLISH_TO_BENGALI:
            bn = BANGLISH_TO_BENGALI[w]
            if bn not in STOPWORDS and bn not in expanded:
                expanded.append(bn)
    return expanded


def read_local_source_text(file_label: str, max_chars: int = 45000) -> str:
    """If running locally and the source file exists on disk, read its full text."""
    candidate = Path(file_label)
    if not candidate.is_absolute():
        candidate = WORKSPACE_DIR / file_label
    if not candidate.exists() or not candidate.is_file():
        return ""
    try:
        suf = candidate.suffix.lower()
        if suf == ".pdf":
            import pymupdf
            doc = pymupdf.open(str(candidate))
            chunks = []
            total = 0
            for i, page in enumerate(doc, start=1):
                t = page.get_text("text") or ""
                chunks.append(f"\n--- [File: {candidate.name} | Page {i}] ---\n{t}")
                total += len(t)
                if total >= max_chars:
                    break
            doc.close()
            return "".join(chunks)[:max_chars]
        elif suf in (".html", ".htm"):
            raw = candidate.read_text(encoding="utf-8", errors="ignore")
            parser = TextExtractor()
            parser.feed(raw)
            clean = html.unescape(parser.get_text())
            return f"\n--- [File: {candidate.name}] ---\n{clean[:max_chars]}"
        elif suf in (".txt", ".md", ".csv"):
            txt = candidate.read_text(encoding="utf-8", errors="ignore")
            return f"\n--- [File: {candidate.name}] ---\n{txt[:max_chars]}"
    except Exception:
        return ""
    return ""


@st.cache_data
def load_knowledge_index() -> Dict[str, Any]:
    if not INDEX_PATH.exists():
        return {"total_pdfs": 0, "total_exam_hits": 0, "sheets": []}
    try:
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"total_pdfs": 0, "total_exam_hits": 0, "sheets": []}


def search_memorized_sheets(
    query: str,
    index_data: Dict[str, Any],
    extra_terms: List[str] = None,
    limit: int = 1000,
) -> List[Dict[str, Any]]:
    core_words = expand_query_terms(query)
    all_terms = list(dict.fromkeys(core_words + [t for t in (extra_terms or []) if t not in STOPWORDS and len(t) >= 2]))
    if not all_terms:
        return []

    # Primary anchor terms: words from user's query or first 3 specific expanded terms
    anchors = core_words if core_words else all_terms[:3]
    clean_phrase = " ".join(core_words)
    matches: List[Dict[str, Any]] = []

    for sh in index_data.get("sheets", []):
        fname = sh.get("file", "")
        fname_l = fname.lower()
        fname_anchor_hits = sum(1 for w in anchors if w in fname_l)
        fname_extra_hits = sum(1 for w in all_terms if w in fname_l)

        for hit in sh.get("exam_hits", []):
            line = hit.get("line", "")
            if is_junk_line(line):
                continue
            line_l = line.lower()
            anchor_hits = sum(1 for w in anchors if w in line_l)
            extra_hits = sum(1 for w in all_terms if w in line_l)
            phrase_bonus = 20 if (clean_phrase and len(clean_phrase) >= 4 and clean_phrase in line_l) else 0

            # Require either: exact anchor/phrase in line, OR file itself is about the topic + line has >=1 term
            if anchor_hits > 0 or phrase_bonus > 0 or (fname_anchor_hits > 0 and extra_hits > 0) or extra_hits >= 2:
                score = phrase_bonus + anchor_hits * 10 + extra_hits * 3 + fname_anchor_hits * 8 + fname_extra_hits * 2 + len(hit.get("tags", []))
                matches.append({
                    "score": score,
                    "file": fname,
                    "page": hit.get("page", 1),
                    "tags": hit.get("tags", []),
                    "line": line,
                })

        for kl in sh.get("key_lines", []):
            if is_junk_line(kl):
                continue
            kl_l = kl.lower()
            anchor_hits = sum(1 for w in anchors if w in kl_l)
            extra_hits = sum(1 for w in all_terms if w in kl_l)
            phrase_bonus = 20 if (clean_phrase and len(clean_phrase) >= 4 and clean_phrase in kl_l) else 0

            if anchor_hits > 0 or phrase_bonus > 0 or (fname_anchor_hits > 0 and extra_hits > 0) or extra_hits >= 2:
                score = phrase_bonus + anchor_hits * 9 + extra_hits * 2 + fname_anchor_hits * 7
                matches.append({
                    "score": score,
                    "file": fname,
                    "page": "-",
                    "tags": [],
                    "line": kl,
                })

    matches.sort(key=lambda x: x["score"], reverse=True)
    seen = set()
    unique: List[Dict[str, Any]] = []
    for m in matches:
        # Deduplicate by normalized line content (not filename) so duplicate lines across PDFs don't repeat
        norm_line = re.sub(r"^\[p\.\d+\]\s*", "", m["line"]).strip().lower()
        if norm_line not in seen:
            seen.add(norm_line)
            unique.append(m)
        if len(unique) >= limit:
            break
    return unique


@st.cache_resource
def get_http_session() -> requests.Session:
    return requests.Session()


def init_state() -> None:
    defaults = {
        "sheets": [],
        "active_id": None,
        "quiz_data": None,
        "quiz_submitted": False,
        "recall_mode": False,
        "global_instruction": "",
        "gist_id": get_secret("GITHUB_GIST_ID"),
        "translation_result": None,
        "extractor_text": "",
        "extractor_pages": [],
        "extractor_source_label": "",
        "extractor_names_regex": None,
        "extractor_names_ai": None,
        "url_fetched_text": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def get_secret(key: str) -> str:
    try:
        return st.secrets.get(key, "")
    except Exception:
        return ""


def sync_save_gist(token: str, gist_id: str, sheets_data: List[Dict[str, Any]], global_inst: str) -> Tuple[bool, str, str]:
    """Save sheets & settings to a private GitHub Gist. Returns (ok, gist_id, message)."""
    if not token.strip():
        return False, gist_id, "GitHub Token দিন।"
    payload_content = json.dumps(
        {"sheets": sheets_data, "global_instruction": global_inst, "updated_at": time.strftime("%Y-%m-%d %H:%M:%S")},
        ensure_ascii=False,
        indent=2,
    )
    headers = {
        "Authorization": f"Bearer {token.strip()}",
        "Accept": "application/vnd.github+json",
    }
    body = {
        "description": "BCS Smart Sheet Pro — Cloud Backup",
        "public": False,
        "files": {"bcs_smart_sheets_sync.json": {"content": payload_content}},
    }
    session = get_http_session()
    try:
        if gist_id.strip():
            resp = session.patch(f"https://api.github.com/gists/{gist_id.strip()}", headers=headers, json=body, timeout=25)
        else:
            resp = session.post("https://api.github.com/gists", headers=headers, json=body, timeout=25)
        data = resp.json()
        if resp.ok:
            new_id = data.get("id", gist_id)
            return True, new_id, f"Cloud-এ সেভ হয়েছে! ({len(sheets_data)}টি শিট)"
        return False, gist_id, f"GitHub Error: {data.get('message', resp.status_code)}"
    except Exception as exc:
        return False, gist_id, f"Sync Error: {exc}"


def sync_load_gist(token: str, gist_id: str) -> Tuple[bool, Dict[str, Any], str]:
    """Load sheets & settings from a GitHub Gist."""
    if not token.strip() or not gist_id.strip():
        return False, {}, "GitHub Token এবং Gist ID দুটোই দিন।"
    headers = {
        "Authorization": f"Bearer {token.strip()}",
        "Accept": "application/vnd.github+json",
    }
    try:
        resp = get_http_session().get(f"https://api.github.com/gists/{gist_id.strip()}", headers=headers, timeout=25)
        data = resp.json()
        if not resp.ok:
            return False, {}, f"GitHub Error: {data.get('message', resp.status_code)}"
        content = data.get("files", {}).get("bcs_smart_sheets_sync.json", {}).get("content", "")
        if not content:
            return False, {}, "Gist-এ কোনো ব্যাকআপ ফাইল পাওয়া যায়নি।"
        parsed = json.loads(content)
        return True, parsed, f"Cloud থেকে {len(parsed.get('sheets', []))}টি শিট লোড হয়েছে!"
    except Exception as exc:
        return False, {}, f"Load Error: {exc}"


def build_endpoint(api_url: str, model: str, api_key: str) -> str:
    base = (api_url.strip() or DEFAULT_API_URL).rstrip("/")
    chosen_model = model.strip() or DEFAULT_MODEL
    if ":generateContent" in base:
        endpoint = base
    else:
        endpoint = f"{base}/models/{chosen_model}:generateContent"
    if api_key and "key=" not in endpoint:
        sep = "&" if "?" in endpoint else "?"
        endpoint = f"{endpoint}{sep}key={api_key}"
    return endpoint


def _repair_and_parse_json(raw_text: str) -> Optional[Dict[str, Any]]:
    """Try multiple safe strategies to parse slightly malformed/truncated Gemini JSON."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.I)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    # 1. Direct strict / non-strict parse
    for strict_flag in (True, False):
        try:
            obj = json.loads(cleaned, strict=strict_flag)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

    # 2. Extract outermost {...} and fix trailing commas
    m = re.search(r"\{.*", cleaned, flags=re.S)
    if not m:
        return None
    frag = m.group(0)
    last_brace = frag.rfind("}")
    if last_brace != -1:
        cand = re.sub(r",\s*([}\]])", r"\1", frag[: last_brace + 1])
        try:
            obj = json.loads(cand, strict=False)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

    # 3. Handle truncated JSON by closing open string / brackets / braces
    s = re.sub(r",\s*$", "", frag.strip())
    in_str = False
    esc_next = False
    stack: List[str] = []
    for ch in s:
        if esc_next:
            esc_next = False
            continue
        if ch == "\\" and in_str:
            esc_next = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch in "{[":
                stack.append("}" if ch == "{" else "]")
            elif ch in "}]" and stack and stack[-1] == ch:
                stack.pop()
    if in_str:
        s += '"'
    s = re.sub(r",\s*$", "", s)
    s += "".join(reversed(stack))
    s = re.sub(r",\s*([}\]])", r"\1", s)
    try:
        obj = json.loads(s, strict=False)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    return None


def call_gemini_json(
    api_key: str,
    api_url: str,
    model: str,
    system_instruction: str,
    parts: List[Dict[str, Any]],
    _retry_on_bad_json: bool = True,
) -> Dict[str, Any]:
    endpoint = build_endpoint(api_url, model, api_key)
    payload = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 32768,
            "responseMimeType": "application/json",
        },
    }
    session = get_http_session()
    resp = session.post(endpoint, json=payload, timeout=120)
    try:
        data = resp.json()
    except Exception:
        raise RuntimeError(f"Invalid response (HTTP {resp.status_code})")
    if not resp.ok and resp.status_code == 400:
        # Fallback if model/proxy caps maxOutputTokens at 8192
        payload["generationConfig"]["maxOutputTokens"] = 8192
        resp = session.post(endpoint, json=payload, timeout=120)
        data = resp.json()
    if not resp.ok:
        err_msg = data.get("error", {}).get("message", f"HTTP {resp.status_code}")
        raise RuntimeError(err_msg)
    cand = data.get("candidates", [{}])[0]
    text = (
        cand.get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
    )
    if not text:
        reason = cand.get("finishReason", "UNKNOWN")
        raise RuntimeError(f"Gemini কোনো উত্তর দেয়নি (Reason: {reason})।")

    parsed = _repair_and_parse_json(text)
    if parsed is not None:
        return parsed

    # Automatic 1-shot JSON repair via Gemini if local repair failed
    if _retry_on_bad_json:
        repair_payload = {
            "systemInstruction": {
                "parts": [
                    {
                        "text": (
                            "Fix the syntax of the following malformed JSON (escape any unescaped quotes, "
                            "fix missing commas/quotes, preserve all Bangla/English content) and return ONLY valid JSON."
                        )
                    }
                ]
            },
            "contents": [{"role": "user", "parts": [{"text": text[:40000]}]}],
            "generationConfig": {
                "temperature": 0.0,
                "maxOutputTokens": 32768,
                "responseMimeType": "application/json",
            },
        }
        r2 = session.post(endpoint, json=repair_payload, timeout=120)
        if r2.ok:
            try:
                d2 = r2.json()
                t2 = d2.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                p2 = _repair_and_parse_json(t2)
                if p2 is not None:
                    return p2
            except Exception:
                pass

    raise RuntimeError("Gemini থেকে পাওয়া JSON ফরম্যাট ঠিক করা যায়নি। আবার চেষ্টা করুন।")


def get_schema_text() -> str:
    return f"""Return ONLY valid JSON matching this schema:
{{
  "subject": "one of: {", ".join(SUBJECTS)}",
  "topic": "short topic name for folder sorting",
  "title": "Main Sheet Title",
  "banner": "Optional section banner or empty string",
  "importantLines": [{{"line": "VVI line", "tag": "VVI / 44th"}}],
  "newsPrep": {{
    "background": "Pre-reading background & context",
    "coreIssue": "Central issue & stakeholders",
    "keyTerms": [{{"term": "Term / Org", "meaning": "Simple explanation"}}],
    "dataAndPolicy": ["Key stat, policy, or constitutional link"],
    "editorialVocab": [{{"word": "Phrase/Word", "meaning": "Bangla meaning & writing use"}}]
  }},
  "oneliners": [{{"q": "Key-", "a": "concise answer", "tag": ""}}],
  "entities": [{{
    "name": "-Name", "tag": "", "facts": ["Key fact"],
    "categories": [{{"heading": "Category", "items": [{{"title": "Item", "tag": "", "sub": ["sub-point"]}}]}}]
  }}],
  "cards": [{{
    "header": "Card Title",
    "bullets": [{{"q": "Key-", "a": "answer", "tag": ""}}],
    "miniTable": {{"headers": ["Col 1", "Col 2"], "rows": [["v1", "v2"]]}}
  }}],
  "englishFocus": {{
    "grammarRules": [{{"rule": "Rule-", "example": "Example + note"}}],
    "vocabulary": [{{"word": "Word", "meaning": "Meaning", "synAnt": "Syn / Ant", "example": "Sentence"}}]
  }},
  "writtenGuide": {{
    "backgroundHistory": "Historical context if applicable",
    "hook": "Attractive opening hook",
    "bodyPoints": [{{"transition": "Transition", "heading": "Point", "content": "Developed point"}}],
    "conclusion": "Strong conclusion"
  }},
  "problemAnalysis": {{
    "rootCauses": ["Root cause 1", "Root cause 2"],
    "theoryAndLogic": [{{"theory": "Theory / Logical Principle", "application": "How it explains/solves the issue"}}],
    "solutionPoints": [{{"horizon": "Short-term / Long-term / Policy", "point": "Actionable solution with logical justification"}}],
    "challenges": ["Challenge + counter-strategy"]
  }},
  "autoMcqs": [
    {{"q": "BCS Prili MCQ?", "options": ["Option A", "Option B", "Option C", "Option D"], "answerIndex": 0, "explanation": "Short 1-line explanation"}}
  ],
  "funBreakdown": "সহজ ও প্রাণবন্ত ব্যাখ্যা"
}}"""


class TextExtractor(HTMLParser):
    """Extract clean readable text from HTML, preferring <article>/<main> when substantial."""

    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self._in_article = 0
        self.chunks: List[str] = []
        self.article_chunks: List[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside", "form", "button"):
            self._skip += 1
        elif t in ("article", "main"):
            self._in_article += 1
            self.article_chunks.append("\n")
        elif t in ("p", "div", "li", "tr", "br", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "blockquote", "section"):
            self.chunks.append("\n")
            if self._in_article > 0:
                self.article_chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style", "noscript", "svg", "iframe", "nav", "footer", "aside", "form", "button") and self._skip > 0:
            self._skip -= 1
        elif t in ("article", "main") and self._in_article > 0:
            self._in_article -= 1

    def handle_data(self, data: str) -> None:
        if self._skip == 0 and data.strip():
            self.chunks.append(data)
            if self._in_article > 0:
                self.article_chunks.append(data)

    def get_text(self) -> str:
        art = re.sub(r"[ \t]+", " ", "".join(self.article_chunks)).strip()
        art = re.sub(r"\n{3,}", "\n\n", art)
        if len(art) >= 350:
            return art
        full = re.sub(r"[ \t]+", " ", "".join(self.chunks)).strip()
        return re.sub(r"\n{3,}", "\n\n", full)


def _extract_json_ld_article(raw_html: str) -> str:
    """Extract headline, description, and articleBody from JSON-LD scripts if present."""
    blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        raw_html,
        flags=re.S | re.I,
    )
    collected: List[str] = []

    def _walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for k in ("headline", "alternativeHeadline", "description", "articleBody"):
                val = obj.get(k)
                if isinstance(val, str) and val.strip():
                    collected.append(html.unescape(val.strip()))
            for v in obj.values():
                if isinstance(v, (dict, list)):
                    _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    for b in blocks:
        try:
            _walk(json.loads(b.strip()))
        except Exception:
            continue
    return "\n\n".join(dict.fromkeys(collected))


def fetch_url_text(url: str, max_chars: int = 35000) -> str:
    """Fetch a webpage/news article URL and extract clean readable text (with Bangla UTF-8 & reader fallback)."""
    url = url.strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    session = get_http_session()
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "bn-BD,bn;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": "https://www.google.com/",
    }

    text = ""
    direct_err: Optional[Exception] = None
    try:
        resp = session.get(url, headers=headers, timeout=20, allow_redirects=True)
        resp.raise_for_status()
        if not resp.encoding or resp.encoding.lower() in ("iso-8859-1", "latin-1", "latin1"):
            resp.encoding = resp.apparent_encoding or "utf-8"
        raw_html = resp.text

        # Extract title + meta description
        title_m = re.search(r"<title[^>]*>(.*?)</title>", raw_html, flags=re.S | re.I)
        title_txt = html.unescape(re.sub(r"\s+", " ", title_m.group(1)).strip()) if title_m else ""

        parser = TextExtractor()
        parser.feed(raw_html)
        body_txt = html.unescape(parser.get_text())
        ld_txt = _extract_json_ld_article(raw_html)

        best_body = ld_txt if len(ld_txt) > len(body_txt) else body_txt
        if title_txt and title_txt not in best_body[:300]:
            text = f"{title_txt}\n\n{best_body}".strip()
        else:
            text = best_body.strip()
    except Exception as exc:
        direct_err = exc

    # Fallback to Jina Reader for JS-rendered or bot-protected news portals (e.g. Prothom Alo, Daily Star)
    if len(text) < 250:
        try:
            jina_url = f"https://r.jina.ai/{url}"
            j_resp = session.get(
                jina_url,
                headers={"User-Agent": headers["User-Agent"], "Accept": "text/plain"},
                timeout=25,
            )
            if j_resp.ok and len(j_resp.text.strip()) > len(text):
                text = j_resp.text.strip()
        except Exception:
            pass

    if not text:
        raise RuntimeError(f"URL থেকে নিউজ পড়া যায়নি ({direct_err or 'Empty content'})। আর্টিকেলটি কপি করে টেক্সট বক্সে পেস্ট করুন।")

    return text[:max_chars]


def extract_uploaded_file_pages(uploaded_file: Any) -> Tuple[List[Tuple[int, str]], bool]:
    """Extract text page-by-page from an uploaded PDF, TXT, MD, HTML, CSV, or JSON file.
    Returns (pages_list, is_scanned_or_binary).
    """
    if uploaded_file is None:
        return [], False
    name = (getattr(uploaded_file, "name", "") or "").lower()
    raw_bytes = uploaded_file.getvalue()

    if name.endswith(".pdf"):
        try:
            import pymupdf
            doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
            pages: List[Tuple[int, str]] = []
            total_chars = 0
            for idx, page in enumerate(doc, start=1):
                txt = (page.get_text("text") or "").strip()
                pages.append((idx, txt))
                total_chars += len(txt)
            doc.close()
            is_scanned = total_chars < 80
            return pages, is_scanned
        except Exception:
            return [], True

    if name.endswith((".html", ".htm")):
        raw = raw_bytes.decode("utf-8", errors="replace")
        parser = TextExtractor()
        parser.feed(raw)
        clean = html.unescape(parser.get_text())
        return [(1, clean)], False

    if name.endswith((".txt", ".md", ".csv", ".json")):
        txt = raw_bytes.decode("utf-8", errors="replace").strip()
        # Split long plain text into ~3500-char logical pages
        pages = []
        chunk_size = 3500
        for i in range(0, max(1, len(txt)), chunk_size):
            pages.append((len(pages) + 1, txt[i : i + chunk_size]))
        return pages, False

    # Images (png, jpg, jpeg, webp) -> binary for Gemini Vision
    return [], True


def list_workspace_files(max_files: int = 500) -> List[str]:
    """List local study files in WORKSPACE_DIR if running locally."""
    if not WORKSPACE_DIR.exists():
        return []
    excluded = {"bcs-streamlit-app", "study-sheet-app", ".git", "__pycache__", "node_modules"}
    exts = {".pdf", ".html", ".htm", ".txt", ".md"}
    found: List[str] = []
    for p in WORKSPACE_DIR.rglob("*"):
        if any(part in excluded for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in exts:
            try:
                found.append(str(p.relative_to(WORKSPACE_DIR)))
            except Exception:
                found.append(str(p))
            if len(found) >= max_files:
                break
    return sorted(found)


def read_local_file_pages(file_label: str, max_pages: int = 60) -> List[Tuple[int, str]]:
    """Read a local workspace file page-by-page."""
    candidate = Path(file_label)
    if not candidate.is_absolute():
        candidate = WORKSPACE_DIR / file_label
    if not candidate.exists() or not candidate.is_file():
        return []
    try:
        if candidate.suffix.lower() == ".pdf":
            import pymupdf
            doc = pymupdf.open(str(candidate))
            pages: List[Tuple[int, str]] = []
            for idx, page in enumerate(doc, start=1):
                if idx > max_pages:
                    break
                pages.append((idx, (page.get_text("text") or "").strip()))
            doc.close()
            return pages
        elif candidate.suffix.lower() in (".html", ".htm"):
            raw = candidate.read_text(encoding="utf-8", errors="ignore")
            parser = TextExtractor()
            parser.feed(raw)
            return [(1, html.unescape(parser.get_text()))]
        elif candidate.suffix.lower() in (".txt", ".md"):
            txt = candidate.read_text(encoding="utf-8", errors="ignore")
            return [(i // 3500 + 1, txt[i : i + 3500]) for i in range(0, max(1, len(txt)), 3500)]
    except Exception:
        return []
    return []


def extract_names_regex(text: str) -> Dict[str, List[str]]:
    """Fast local Name & Entity Extractor (no API required) for Bangla & English texts."""
    if not text.strip():
        return {"english_names": [], "bangla_titles_entities": [], "quoted_titles": [], "dates_and_laws": []}

    en_ignore = {
        "The", "This", "That", "These", "Those", "There", "Here", "When", "Where", "Which", "While",
        "After", "Before", "During", "Under", "Between", "Among", "However", "Moreover", "Therefore",
        "Additionally", "Furthermore", "Although", "Because", "Since", "Page", "File", "Chapter",
        "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
        "January", "February", "March", "April", "May", "June", "July", "August", "September",
        "October", "November", "December",
    }
    en_raw = re.findall(r"\b([A-Z][a-z]{1,20}(?:\s+(?:of|the|and|de|al|bin|ul|in|on)?\s*[A-Z][a-z]{1,20}){1,4})\b", text)
    en_single_acr = re.findall(r"\b([A-Z]{2,8})\b", text)
    en_names = []
    for item in en_raw + en_single_acr:
        clean = re.sub(r"\s+", " ", item).strip()
        first_word = clean.split()[0]
        if first_word in en_ignore and len(clean.split()) <= 2:
            continue
        if clean not in en_names:
            en_names.append(clean)

    bn_markers = (
        r"(?:ড\.|অধ্যাপক|কবি|সাহিত্যিক|উপন্যাসিক|নাট্যকার|বেগম|মাইকেল|কাজী|রবীন্দ্রনাথ|বঙ্গবন্ধু|শেখ|"
        r"সৈয়দ|আবুল|আবদুল|আব্দুল|মোহাম্মদ|মুহাম্মদ|হুমায়ূন|শরৎচন্দ্র|বঙ্কিমচন্দ্র|জীবনানন্দ|জসীমউদ্দীন|"
        r"প্রধানমন্ত্রী|রাষ্ট্রপতি|বিচারপতি|শহীদ|বীরশ্রেষ্ঠ)"
    )
    bn_person_re = re.findall(rf"({bn_markers}\s+[\u0980-\u09FF]+(?:\s+[\u0980-\u09FF]+){{0,2}})", text)
    bn_org_re = re.findall(
        r"([\u0980-\u09FF]+(?:\s+[\u0980-\u09FF]+){0,3}\s+(?:সংস্থা|কমিশন|মন্ত্রণালয়|বিশ্ববিদ্যালয়|ব্যাংক|চুক্তি|আন্দোলন|পরিষদ|সমিতি|পত্রিকা|সভার))",
        text,
    )
    bn_entities = list(dict.fromkeys(re.sub(r"\s+", " ", x).strip() for x in (bn_person_re + bn_org_re)))

    quoted = re.findall(r"[‘“\"«']([^’”\"»'\n]{2,60})[’”\"»']", text)
    quoted_clean = list(dict.fromkeys(q.strip() for q in quoted if len(q.strip()) >= 2))

    dates_laws = re.findall(
        r"(?:\b(?:1[5-9]\d{2}|20[0-2]\d)\b|[১-২][০-৯]{3}|(?:অনুচ্ছেদ|ধারা|তফসিল)\s*[০-৯0-9]+(?:\([ক-ঙa-z0-9]+\))?|(?:[1-5][0-9](?:st|nd|rd|th)|[১-৫][০-৯]তম)\s*(?:বিসিএস|BCS)?)",
        text,
        flags=re.I,
    )
    dates_clean = list(dict.fromkeys(d.strip() for d in dates_laws if d.strip()))

    return {
        "english_names": en_names[:120],
        "bangla_titles_entities": bn_entities[:120],
        "quoted_titles": quoted_clean[:100],
        "dates_and_laws": dates_clean[:100],
    }


def extract_names_with_gemini(
    api_key: str,
    api_url: str,
    model: str,
    text: str,
    uploaded_file: Any = None,
) -> Dict[str, Any]:
    """Deep AI Name & Entity Extractor using Gemini, returning categorized names with Bangla context."""
    sys = f"""You are an expert BCS Name & Entity Extractor.
Extract EVERY SINGLE proper name, person, author, character, book/work, newspaper, organization, place, treaty, law/constitutional article, award, and important date/year from the provided content.
Do NOT skip any name even if mentioned briefly.

{BANGLA_AND_HUMANOID_RULES}

Return ONLY valid JSON:
{{
  "summaryTitle": "Short topic title",
  "persons": [{{"name": "Full Name", "role": "Who they are / key BCS fact in clean Bangla/English"}}],
  "works": [{{"title": "Book / Poem / Newspaper / Work", "meta": "Author / Year / Type"}}],
  "organizations": [{{"name": "Org / Institution / Alliance", "detail": "Full form / HQ / Key role"}}],
  "places": [{{"name": "Place / Country / River / Region", "detail": "Why mentioned"}}],
  "lawsAndTreaties": [{{"name": "Law / Article / Treaty / Award", "detail": "Year / Key provision"}}],
  "datesAndEvents": [{{"date": "Year or Date", "event": "What happened"}}]
}}"""
    parts: List[Dict[str, Any]] = [{"text": f"Extract all names and entities from this content:\n\n{text[:45000] or 'See attached file.'}"}]
    if uploaded_file is not None:
        raw_bytes = uploaded_file.getvalue()
        b64 = base64.b64encode(raw_bytes).decode("utf-8")
        mime = uploaded_file.type or "application/octet-stream"
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    return call_gemini_json(api_key, api_url, model, sys, parts)


def test_gemini_connection(api_key: str, api_url: str, model: str) -> Tuple[bool, str]:
    """Verify API Key, Model, and Base URL with a lightweight ping."""
    if not api_key.strip():
        return False, "API Key খালি আছে।"
    t0 = time.time()
    endpoint = build_endpoint(api_url, model, api_key.strip())
    payload = {
        "contents": [{"role": "user", "parts": [{"text": "Reply with OK"}]}],
        "generationConfig": {"maxOutputTokens": 10},
    }
    try:
        resp = get_http_session().post(endpoint, json=payload, timeout=20)
        ms = int((time.time() - t0) * 1000)
        data = resp.json()
        if resp.ok:
            return True, f"API ঠিকভাবে কাজ করছে! ({model} • {ms} ms)"
        err = data.get("error", {}).get("message", f"HTTP {resp.status_code}")
        return False, f"API Error: {err}"
    except Exception as exc:
        return False, f"Connection Error: {exc}"


def expand_query_with_gemini(api_key: str, api_url: str, model: str, user_query: str) -> List[str]:
    """Expand any English/Banglish/Bengali topic into 5-10 STRICTLY SPECIFIC bilingual keywords."""
    if not api_key or not user_query.strip():
        return []
    try:
        sys = (
            "Given this BCS study topic, return 5-10 HIGHLY SPECIFIC search keywords (exact Bengali/English spellings, "
            "correct spelling if misspelled, and 2-3 most famous works/aliases). "
            "NEVER include generic words like 'BCS', 'Bangla', 'Literature', 'Written', 'Prili', 'Exam', 'Bangladesh'. "
            'Return ONLY JSON: {"keywords": ["..."]}'
        )
        res = call_gemini_json(api_key, api_url, model, sys, [{"text": user_query[:400]}])
        kws = res.get("keywords") or []
        return [str(k).strip().lower() for k in kws if str(k).strip() and str(k).strip().lower() not in STOPWORDS]
    except Exception:
        return []


def split_text_into_chunks(text: str, chunk_chars: int = 7500, max_chunks: int = 12) -> List[str]:
    """Split long research/PDF text along page or paragraph boundaries without cutting sentences."""
    text = text.strip()
    if len(text) <= chunk_chars:
        return [text] if text else []

    # Prefer splitting by page markers if present
    page_blocks = re.split(r"(?=\n---\s*\[(?:File:|Page ))", text)
    chunks: List[str] = []
    cur = ""
    for blk in page_blocks:
        if len(cur) + len(blk) <= chunk_chars:
            cur += blk
        else:
            if cur.strip():
                chunks.append(cur.strip())
            if len(blk) > chunk_chars:
                # Sub-split oversized single block by paragraphs
                paras = blk.split("\n\n")
                sub = ""
                for p in paras:
                    if len(sub) + len(p) + 2 <= chunk_chars:
                        sub = f"{sub}\n\n{p}" if sub else p
                    else:
                        if sub.strip():
                            chunks.append(sub.strip())
                        sub = p[:chunk_chars]
                cur = sub
            else:
                cur = blk
        if len(chunks) >= max_chunks:
            break
    if cur.strip() and len(chunks) < max_chunks:
        chunks.append(cur.strip())
    return chunks[:max_chunks]


def merge_study_sheets(
    sheets: List[Dict[str, Any]],
    fallback_subject: str,
    fallback_topic: str,
) -> Dict[str, Any]:
    """Merge multiple chunked study sheets into one exhaustive, deduplicated sheet."""
    if not sheets:
        return {}
    if len(sheets) == 1:
        return sheets[0]

    first = sheets[0]
    merged: Dict[str, Any] = {
        "subject": first.get("subject") or fallback_subject,
        "topic": first.get("topic") or fallback_topic,
        "title": first.get("title") or fallback_topic or "Study Sheet",
        "banner": first.get("banner") or "",
        "importantLines": [],
        "newsPrep": {
            "background": "",
            "coreIssue": "",
            "keyTerms": [],
            "dataAndPolicy": [],
            "editorialVocab": [],
        },
        "oneliners": [],
        "entities": [],
        "cards": [],
        "englishFocus": {"grammarRules": [], "vocabulary": []},
        "writtenGuide": {
            "backgroundHistory": "",
            "hook": "",
            "bodyPoints": [],
            "conclusion": "",
        },
        "problemAnalysis": {
            "rootCauses": [],
            "theoryAndLogic": [],
            "solutionPoints": [],
            "challenges": [],
        },
        "autoMcqs": [],
        "funBreakdown": "",
    }

    seen_imp = set()
    seen_one = set()
    seen_mcq = set()
    seen_vocab = set()
    seen_rules = set()
    entity_map: Dict[str, Dict[str, Any]] = {}
    card_map: Dict[str, Dict[str, Any]] = {}
    fun_parts: List[str] = []

    for s in sheets:
        for il in s.get("importantLines") or []:
            line_txt = str(il.get("line", "")).strip()
            k = line_txt.lower()
            if line_txt and k not in seen_imp:
                seen_imp.add(k)
                merged["importantLines"].append(il)

        for ol in s.get("oneliners") or []:
            q_txt = str(ol.get("q", "")).strip()
            a_txt = str(ol.get("a", "")).strip()
            k = f"{q_txt.lower()}||{a_txt.lower()}"
            if (q_txt or a_txt) and k not in seen_one:
                seen_one.add(k)
                merged["oneliners"].append(ol)

        for ent in s.get("entities") or []:
            ename = str(ent.get("name", "")).strip()
            ekey = ename.lower()
            if not ename:
                continue
            if ekey not in entity_map:
                entity_map[ekey] = {
                    "name": ename,
                    "tag": ent.get("tag", ""),
                    "facts": list(ent.get("facts") or []),
                    "categories": list(ent.get("categories") or []),
                }
            else:
                existing = entity_map[ekey]
                for f in ent.get("facts") or []:
                    if f not in existing["facts"]:
                        existing["facts"].append(f)
                existing["categories"].extend(ent.get("categories") or [])

        for c in s.get("cards") or []:
            hdr = str(c.get("header", "")).strip()
            ckey = hdr.lower() or f"__card_{len(card_map)}"
            if ckey not in card_map:
                card_map[ckey] = {
                    "header": hdr,
                    "bullets": list(c.get("bullets") or []),
                    "miniTable": c.get("miniTable") or {},
                }
            else:
                card_map[ckey]["bullets"].extend(c.get("bullets") or [])
                mt = c.get("miniTable") or {}
                if mt.get("rows"):
                    if not card_map[ckey]["miniTable"].get("headers"):
                        card_map[ckey]["miniTable"] = mt
                    else:
                        card_map[ckey]["miniTable"].setdefault("rows", []).extend(mt["rows"])

        ef = s.get("englishFocus") or {}
        for gr in ef.get("grammarRules") or []:
            rk = str(gr.get("rule", "")).strip().lower()
            if rk and rk not in seen_rules:
                seen_rules.add(rk)
                merged["englishFocus"]["grammarRules"].append(gr)
        for vc in ef.get("vocabulary") or []:
            vk = str(vc.get("word", "")).strip().lower()
            if vk and vk not in seen_vocab:
                seen_vocab.add(vk)
                merged["englishFocus"]["vocabulary"].append(vc)

        np_d = s.get("newsPrep") or {}
        if np_d.get("background") and not merged["newsPrep"]["background"]:
            merged["newsPrep"]["background"] = np_d["background"]
        if np_d.get("coreIssue") and not merged["newsPrep"]["coreIssue"]:
            merged["newsPrep"]["coreIssue"] = np_d["coreIssue"]
        merged["newsPrep"]["keyTerms"].extend(np_d.get("keyTerms") or [])
        for dp in np_d.get("dataAndPolicy") or []:
            if dp not in merged["newsPrep"]["dataAndPolicy"]:
                merged["newsPrep"]["dataAndPolicy"].append(dp)
        merged["newsPrep"]["editorialVocab"].extend(np_d.get("editorialVocab") or [])

        wg = s.get("writtenGuide") or {}
        if wg.get("backgroundHistory") and not merged["writtenGuide"]["backgroundHistory"]:
            merged["writtenGuide"]["backgroundHistory"] = wg["backgroundHistory"]
        if wg.get("hook") and not merged["writtenGuide"]["hook"]:
            merged["writtenGuide"]["hook"] = wg["hook"]
        merged["writtenGuide"]["bodyPoints"].extend(wg.get("bodyPoints") or [])
        if wg.get("conclusion"):
            merged["writtenGuide"]["conclusion"] = wg["conclusion"]

        pa = s.get("problemAnalysis") or {}
        merged["problemAnalysis"]["rootCauses"].extend(pa.get("rootCauses") or [])
        merged["problemAnalysis"]["theoryAndLogic"].extend(pa.get("theoryAndLogic") or [])
        merged["problemAnalysis"]["solutionPoints"].extend(pa.get("solutionPoints") or [])
        merged["problemAnalysis"]["challenges"].extend(pa.get("challenges") or [])

        for m in s.get("autoMcqs") or []:
            mq = str(m.get("q", "")).strip().lower()
            if mq and mq not in seen_mcq:
                seen_mcq.add(mq)
                merged["autoMcqs"].append(m)

        fb = str(s.get("funBreakdown") or "").strip()
        if fb and fb not in fun_parts:
            fun_parts.append(fb)

    merged["entities"] = list(entity_map.values())
    merged["cards"] = list(card_map.values())
    merged["funBreakdown"] = "\n\n".join(fun_parts[:3])
    return merged


def generate_study_sheet(
    api_key: str,
    api_url: str,
    model: str,
    subject_hint: str,
    topic_hint: str,
    mode: str,
    detail_level: str,
    lang_pref: str,
    custom_instruction: str,
    raw_text: str,
    uploaded_file: Any,
    mem_matches: List[Dict[str, Any]],
    progress_cb: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    is_deep = detail_level.startswith("Deep")
    mem_context = ""
    if mem_matches:
        mem_lines = [
            f"- [{m['file']} | p.{m['page']} | Exam: {', '.join(m['tags']) or 'Sheet Fact'}] {m['line']}"
            for m in mem_matches[:200]
        ]
        top_files = []
        for m in mem_matches:
            if m["file"] not in top_files:
                top_files.append(m["file"])
            if len(top_files) >= (5 if is_deep else 3):
                break
        per_file_chars = 45000 if is_deep else 12000
        full_file_texts = "".join(read_local_source_text(f, max_chars=per_file_chars) for f in top_files)
        mem_context = (
            "\nMEMORIZED USER SHEETS & PAST EXAM MATCHES (Include ALL of these facts & exam tags!):\n"
            + "\n".join(mem_lines)
            + (f"\n\nFULL SOURCE FILE CONTENT FROM USER'S DISK:\n{full_file_texts}" if full_file_texts else "")
        )

    # Extract text from uploaded PDF/TXT/HTML/MD directly so 10-page files are NEVER compressed into 2 pages
    extracted_upload_text = ""
    attach_binary_file = False
    if uploaded_file is not None:
        pages, is_scanned = extract_uploaded_file_pages(uploaded_file)
        if not is_scanned and pages:
            fname = getattr(uploaded_file, "name", "uploaded_file")
            extracted_upload_text = "\n".join(
                f"\n--- [File: {fname} | Page {p_num}] ---\n{p_txt}"
                for p_num, p_txt in pages
                if p_txt.strip()
            )
        else:
            attach_binary_file = True

    combined_source = "\n\n".join(x for x in [raw_text.strip(), extracted_upload_text.strip(), mem_context.strip()] if x)

    is_written_mode = mode in ("written", "newspaper_prep", "problem_solve") or any(
        w in (raw_text + " " + custom_instruction + " " + topic_hint).lower()
        for w in ("written", "রিটেন", "লিখিত", "essay", "রচনা", "focus writing", "editorial")
    )

    written_rule = (
        '4. WRITTEN SECTION REQUIRED: Since this is a Written/Analytical/Editorial request, populate "writtenGuide" (backgroundHistory, hook, bodyPoints with transitions, conclusion) AND "problemAnalysis" (rootCauses, theoryAndLogic, solutionPoints, challenges).'
        if is_written_mode
        else '4. PRILI-ONLY MODE (NO HOOK/CONCLUSION): This is a Preliminary (Prili) sheet, NOT a Written essay. Leave "writtenGuide" COMPLETELY EMPTY ({}) — DO NOT generate hook, bodyPoints, or conclusion!'
    )

    def _build_sys(chunk_idx: int = 1, total_chunks: int = 1) -> str:
        chunk_note = (
            f"\nCHUNK PROCESSING ({chunk_idx}/{total_chunks}): You are extracting Part {chunk_idx} of {total_chunks} from a large multi-page sheet/research. "
            "Extract EVERY SINGLE fact, date, name, table, quote, example, and exam question from THIS part. "
            "DO NOT summarize 10 pages into 2 pages! Every detail in this part MUST be preserved."
            if total_chunks > 1
            else ""
        )
        return f"""You are an expert BCS (Bangladesh Civil Service) mentor & study-sheet designer who makes studying effortless, lively, thorough, and deeply detail-oriented.

USER PREFERENCES (HIGHEST PRIORITY — FOLLOW STRICTLY):
- Detail Level: {detail_level}
- Language Preference: {lang_pref}
- Custom User Instructions: {custom_instruction or "None"}
{chunk_note}

{BANGLA_AND_HUMANOID_RULES}

CORE RULES:
1. EXHAUSTIVE DETAILS (CRITICAL): Never compress a rich topic or multi-page research sheet into a tiny 2-page summary! Extract EVERY SINGLE fact, date, work, poem, novel, essay, magazine, title/epithet, quote, character, table, and past exam question.
2. IMPORTANT LINES & EXAM INDICATION: Always extract high-yield, must-know lines in "importantLines" with exam tags (e.g. "44th", "৩৬তম", "PSC").
3. NEWSPAPER PRE-READ & WRITING PREP: Whenever the user gives a newspaper article/news OR mode is "newspaper_prep", populate "newsPrep" (background, coreIssue, keyTerms, dataAndPolicy, editorialVocab).
{written_rule}
5. ENGLISH FOCUS: Whenever the content is English or mode is "english_focus", populate "englishFocus" with "grammarRules" and "vocabulary".
6. COMPLETE PRILI + MCQ: Always include 5-10 high-yield BCS Preliminary MCQs in "autoMcqs" (per chunk if multi-chunk, 3-5 per chunk).
7. LIVELY & HUMANOID LEARNING: Include "funBreakdown" with an easy, warm, natural explanation or memory hook.
8. CLASSIFICATION: If subject_hint != "auto", prefer "{subject_hint}".

{get_schema_text()}"""

    # Multi-pass chunked extraction for Deep & Detailed long sources (> 8,500 chars)
    chunks = split_text_into_chunks(combined_source, chunk_chars=7500, max_chunks=16) if (is_deep and len(combined_source) > 8500 and not attach_binary_file) else [combined_source]

    if len(chunks) > 1:
        chunk_results: List[Dict[str, Any]] = []
        total_c = len(chunks)
        for idx, ch in enumerate(chunks, start=1):
            if progress_cb:
                progress_cb(idx, total_c, f"অংশ {idx}/{total_c} থেকে সব তথ্য বিস্তারিতভাবে নেওয়া হচ্ছে...")
            parts: List[Dict[str, Any]] = [
                {
                    "text": (
                        f"Mode: {mode}\n"
                        f"Subject Hint: {subject_hint}\n"
                        f"Topic Hint: {topic_hint or 'Auto'}\n"
                        f"Part: {idx} of {total_c}\n\n"
                        f"Content:\n{ch}"
                    )
                }
            ]
            res = call_gemini_json(api_key, api_url, model, _build_sys(idx, total_c), parts)
            chunk_results.append(res)
        return merge_study_sheets(chunk_results, subject_hint, topic_hint)

    if progress_cb:
        progress_cb(1, 1, "বিস্তারিত স্টাডি শিট তৈরি হচ্ছে...")

    parts = [
        {
            "text": (
                f"Mode: {mode}\n"
                f"Subject Hint: {subject_hint}\n"
                f"Topic Hint: {topic_hint or 'Auto'}\n\n"
                f"Content:\n{combined_source or 'See attached file.'}"
            )
        }
    ]
    if attach_binary_file and uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        b64 = base64.b64encode(file_bytes).decode("utf-8")
        mime = uploaded_file.type or "application/octet-stream"
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})

    return call_gemini_json(api_key, api_url, model, _build_sys(1, 1), parts)


def refine_study_sheet(
    api_key: str,
    api_url: str,
    model: str,
    existing_data: Dict[str, Any],
    refine_request: str,
) -> Dict[str, Any]:
    system_instruction = f"""You are an expert BCS mentor. The user wants to update/expand an existing study sheet JSON according to their exact instruction while keeping all existing valid facts intact unless asked to change them.
User's Update Request: "{refine_request}"

{BANGLA_AND_HUMANOID_RULES}

{get_schema_text()}"""

    parts = [
        {
            "text": (
                f"Existing Sheet JSON:\n{json.dumps(existing_data, ensure_ascii=False)}\n\n"
                f"Apply this exact update: {refine_request}"
            )
        }
    ]
    return call_gemini_json(api_key, api_url, model, system_instruction, parts)


def esc(text: Any) -> str:
    return html.escape(str(text or ""))


def render_sheet_html(sheet: Dict[str, Any], recall_mode: bool = False, bw: bool = False) -> str:
    d = sheet.get("data", {})
    recall_cls = "recall-active" if recall_mode else ""
    theme_cls = "theme-bw" if bw else "theme-colored"

    parts: List[str] = [
        f"""
        <style>
          .bcs-sheet {{
            background: #fff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 18px 20px;
            color: #111827;
            font-size: 14px;
            line-height: 1.55;
            box-shadow: 0 2px 10px rgba(15,23,42,0.06);
          }}
          .bcs-header-row {{ display:flex; justify-content:space-between; font-size:11px; font-style:italic; color:#4b5563; margin-bottom:6px; }}
          .bcs-title {{ text-align:center; font-size:19px; font-weight:700; text-decoration:underline; margin:0 0 10px; }}
          .bcs-banner {{ background:#d9ead3; border:1px solid #bfbfbf; text-align:center; font-weight:700; padding:5px 10px; margin-bottom:10px; }}
          .theme-colored .ans {{ color:#b91c1c; font-weight:600; }}
          .theme-bw .ans {{ color:#000; font-weight:700; }}
          .recall-active .ans {{ filter: blur(5px); background:#e2e8f0; color:transparent !important; border-radius:3px; padding:0 4px; cursor:pointer; }}
          .recall-active .ans:hover {{ filter:none; background:#fef9c3; color:#b91c1c !important; }}
          .pill {{ display:inline-block; background:#374151; color:#fff; font-size:10.5px; font-weight:700; padding:0 5px; border-radius:3px; margin-left:4px; }}
          .vvi-box {{ background:#fffbeb; border:1.5px solid #f59e0b; border-radius:6px; padding:8px 12px; margin-bottom:12px; }}
          .vvi-title {{ font-weight:700; color:#b45309; margin-bottom:4px; }}
          .news-box {{ background:#f0f9ff; border:1.5px solid #38bdf8; border-radius:6px; padding:10px 12px; margin-bottom:12px; }}
          .news-title {{ font-weight:700; color:#0369a1; font-size:15px; margin-bottom:6px; border-bottom:1px solid #bae6fd; padding-bottom:4px; }}
          .news-sub {{ font-weight:700; color:#0c4a6e; margin-top:6px; font-size:13px; }}
          .written-box {{ border:1px solid #bfbfbf; border-radius:6px; margin-bottom:12px; overflow:hidden; }}
          .written-blk {{ padding:8px 12px; border-bottom:1px solid #e5e7eb; }}
          .written-blk:last-child {{ border-bottom:none; }}
          .w-badge {{ display:inline-block; color:#fff; font-size:11px; font-weight:700; padding:1px 7px; border-radius:3px; margin-bottom:4px; }}
          .eng-box {{ border:1px solid #bfbfbf; border-radius:6px; margin-bottom:12px; overflow:hidden; }}
          .eng-hdr {{ background:#e0e7ff; color:#1e3a8a; font-weight:700; text-align:center; padding:5px; }}
          .eng-body {{ padding:8px 12px; }}
          .bcs-table {{ width:100%; border-collapse:collapse; margin-bottom:12px; }}
          .bcs-table td, .bcs-table th {{ border:1px solid #bfbfbf; padding:6px 8px; vertical-align:top; }}
          .bcs-table th {{ background:#f3f4f6; }}
          .cards-grid {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:10px; margin-bottom:12px; }}
          .comp-card {{ border:1px solid #bfbfbf; border-radius:4px; }}
          .comp-hdr {{ background:#e9ecef; font-weight:700; text-align:center; padding:5px; border-bottom:1px solid #bfbfbf; }}
          .comp-body {{ padding:8px 10px; }}
          .fun-box {{ background:#f0fdf4; border:1px solid #86efac; border-radius:6px; padding:8px 12px; color:#14532d; margin-top:8px; }}
          ul.bcs-ul {{ margin:4px 0 8px; padding-left:18px; }}
        </style>
        <div class="bcs-sheet {theme_cls} {recall_cls}">
          <div class="bcs-header-row">
            <span>[BCS Smart Sheet Pro]</span>
            <span>Topic: [{esc(sheet.get("topic"))}]</span>
          </div>
          <div class="bcs-title">{esc(d.get("title") or sheet.get("title"))}</div>
        """
    ]

    if sheet.get("mem_matches"):
        all_mm = sheet["mem_matches"]
        mm_html = "".join(
            f'<li>{esc(m["line"])}'
            f'{"".join(f"<span class=pill>{esc(t)}</span>" for t in m.get("tags", []))}</li>'
            for m in all_mm
        )
        parts.append(
            f'<div class="news-box" style="background:#fefce8;border:2px solid #eab308;margin-bottom:14px;">'
            f'<div class="news-title" style="color:#854d0e;border-color:#fef08a;">📚 PHASE 1: আপনার সংগৃহীত তথ্য ও প্রশ্ন ({len(all_mm)}টি লাইন)</div>'
            f'<div style="max-height:360px;overflow-y:auto;padding-right:6px;"><ul class="bcs-ul">{mm_html}</ul></div>'
            f'</div>'
        )
    else:
        parts.append(
            '<div class="news-box" style="background:#f8fafc;border:1px dashed #94a3b8;margin-bottom:14px;">'
            '<div class="news-title" style="color:#475569;border-color:#cbd5e1;">📚 PHASE 1: আপনার নিজস্ব ফাইল থেকে ম্যাচ (০টি সরাসরি ম্যাচ)</div>'
            '</div>'
        )

    parts.append('<div class="bcs-banner" style="background:#dbeafe;color:#1e3a8a;border:1.5px solid #3b82f6;margin-bottom:12px;">🤖 PHASE 2: AI জেনারেটেড ফুল ডিটেইলস (Prili ও Written আলাদা সেকশনে)</div>')

    if d.get("banner"):
        parts.append(f'<div class="bcs-banner">{esc(d["banner"])}</div>')

    # --- SECTION A: PRILI (FULL DETAILS) ---
    has_prili = any(d.get(k) for k in ("importantLines", "oneliners", "entities", "cards")) or (
        (d.get("englishFocus") or {}).get("grammarRules") or (d.get("englishFocus") or {}).get("vocabulary")
    )
    if has_prili:
        parts.append('<div style="border:2px solid #16a34a;border-radius:6px;padding:10px 12px;margin-bottom:14px;background:#ffffff;">')
        parts.append('<div style="background:#dcfce7;color:#14532d;font-weight:700;padding:5px 10px;border-radius:4px;margin-bottom:10px;text-align:center;">📘 SECTION A: PRELIMINARY (PRILI) — FULL DETAILS</div>')

    if d.get("importantLines"):
        items_list = []
        for x in d["importantLines"]:
            tag_html = f'<span class="pill">{esc(x.get("tag"))}</span>' if x.get("tag") else ""
            items_list.append(f'<li><span class="ans">{esc(x.get("line"))}</span>{tag_html}</li>')
        parts.append(f'<div class="vvi-box"><div class="vvi-title">★ সবচেয়ে গুরুত্বপূর্ণ লাইন (VVI / Must Know)</div><ul class="bcs-ul">{"".join(items_list)}</ul></div>')

    if d.get("oneliners"):
        ol_list = []
        for x in d["oneliners"]:
            tag_html = f'<span class="pill">{esc(x.get("tag"))}</span>' if x.get("tag") else ""
            ol_list.append(f'<li>{esc(x.get("q"))} <span class="ans">{esc(x.get("a"))}</span>{tag_html}</li>')
        parts.append(f'<ul class="bcs-ul">{"".join(ol_list)}</ul>')

    if d.get("entities"):
        rows_html = []
        for ent in d["entities"]:
            facts = "".join(f"<li>➔ {esc(f)}</li>" for f in ent.get("facts", []))
            cats_html = []
            for cat in ent.get("categories", []):
                items_html = []
                for it in cat.get("items", []):
                    subs = "".join(f'<li><span class="ans">{esc(s)}</span></li>' for s in it.get("sub", []))
                    sub_ul = f'<ul class="bcs-ul">{subs}</ul>' if subs else ""
                    tag = f'<span class="pill">{esc(it.get("tag"))}</span>' if it.get("tag") else ""
                    items_html.append(f'<li><strong>{esc(it.get("title"))}</strong>{tag}{sub_ul}</li>')
                cats_html.append(f'<div style="text-align:center;font-weight:700;text-decoration:underline;margin-top:4px;">{esc(cat.get("heading"))}</div><ul class="bcs-ul">{"".join(items_html)}</ul>')
            rows_html.append(
                f'<tr><td style="width:32%;"><strong>{esc(ent.get("name"))}</strong>'
                f'<ul style="list-style:none;padding-left:0;margin:4px 0;">{facts}</ul></td>'
                f'<td>{"".join(cats_html)}</td></tr>'
            )
        parts.append(f'<table class="bcs-table"><tbody>{"".join(rows_html)}</tbody></table>')

    if d.get("cards"):
        cards_html = []
        for c in d["cards"]:
            bullets = "".join(
                f'<li>{esc(b.get("q"))} <span class="ans">{esc(b.get("a"))}</span></li>'
                for b in c.get("bullets", [])
            )
            mt = c.get("miniTable") or {}
            mt_html = ""
            if mt.get("rows"):
                hdrs = "".join(f"<th>{esc(h)}</th>" for h in mt.get("headers", []))
                rws = "".join("<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>" for row in mt["rows"])
                mt_html = f'<table class="bcs-table"><thead><tr>{hdrs}</tr></thead><tbody>{rws}</tbody></table>'
            cards_html.append(
                f'<div class="comp-card"><div class="comp-hdr">{esc(c.get("header"))}</div>'
                f'<div class="comp-body"><ul class="bcs-ul">{bullets}</ul>{mt_html}</div></div>'
            )
        parts.append(f'<div class="cards-grid">{"".join(cards_html)}</div>')

    ef = d.get("englishFocus") or {}
    if ef.get("grammarRules") or ef.get("vocabulary"):
        parts.append('<div class="eng-box"><div class="eng-hdr">English Focus: Grammar &amp; Vocabulary</div><div class="eng-body">')
        if ef.get("grammarRules"):
            gr = "".join(f'<li><strong>{esc(g.get("rule"))}</strong> <span class="ans">{esc(g.get("example"))}</span></li>' for g in ef["grammarRules"])
            parts.append(f'<strong>Grammar Rules:</strong><ul class="bcs-ul">{gr}</ul>')
        if ef.get("vocabulary"):
            vr = "".join(
                f'<tr><td><strong>{esc(v.get("word"))}</strong></td><td class="ans">{esc(v.get("meaning"))}</td>'
                f'<td>{esc(v.get("synAnt"))}</td><td>{esc(v.get("example"))}</td></tr>'
                for v in ef["vocabulary"]
            )
            parts.append(f'<table class="bcs-table"><thead><tr><th>Word</th><th>Meaning</th><th>Syn/Ant</th><th>Example</th></tr></thead><tbody>{vr}</tbody></table>')
        parts.append("</div></div>")

    if has_prili:
        parts.append("</div>")

    # --- SECTION B: WRITTEN (ONLY WHEN WRITTEN / ANALYTICAL / NEWS PREP) ---
    np_data = d.get("newsPrep") or {}
    pa = d.get("problemAnalysis") or {}
    wg = d.get("writtenGuide") or {}
    has_written = (
        any(np_data.get(k) for k in ("background", "coreIssue", "keyTerms", "dataAndPolicy", "editorialVocab"))
        or any(pa.get(k) for k in ("rootCauses", "theoryAndLogic", "solutionPoints", "challenges"))
        or any(wg.get(k) for k in ("backgroundHistory", "hook", "bodyPoints", "conclusion"))
    )
    if has_written:
        parts.append('<div style="border:2px solid #7c3aed;border-radius:6px;padding:10px 12px;margin-bottom:14px;background:#ffffff;">')
        parts.append('<div style="background:#ede9fe;color:#4c1d95;font-weight:700;padding:5px 10px;border-radius:4px;margin-bottom:10px;text-align:center;">✍️ SECTION B: WRITTEN &amp; ANALYTICAL (রিটেন প্রস্তুতি)</div>')

    if any(np_data.get(k) for k in ("background", "coreIssue", "keyTerms", "dataAndPolicy", "editorialVocab")):
        parts.append('<div class="news-box"><div class="news-title">📰 নিউজ পড়ার আগে যা জানা দরকার (Pre-Reading & Writing Brief)</div>')
        if np_data.get("background"):
            parts.append(f'<div class="news-sub">১. প্রেক্ষাপট ও ইতিহাস (Background):</div><div>{esc(np_data["background"])}</div>')
        if np_data.get("coreIssue"):
            parts.append(f'<div class="news-sub">২. মূল ইস্যু ও বিতর্ক (Core Issue):</div><div>{esc(np_data["coreIssue"])}</div>')
        if np_data.get("keyTerms"):
            terms_html = "".join(
                f'<li><strong>{esc(t.get("term"))}:</strong> <span class="ans">{esc(t.get("meaning"))}</span></li>'
                for t in np_data["keyTerms"]
            )
            parts.append(f'<div class="news-sub">৩. কঠিন শব্দ, টার্ম ও সংস্থা:</div><ul class="bcs-ul">{terms_html}</ul>')
        if np_data.get("dataAndPolicy"):
            dp_html = "".join(f'<li><span class="ans">{esc(x)}</span></li>' for x in np_data["dataAndPolicy"])
            parts.append(f'<div class="news-sub">৪. তথ্য-উপাত্ত ও নীতি/সংবিধান সংযোগ:</div><ul class="bcs-ul">{dp_html}</ul>')
        if np_data.get("editorialVocab"):
            ev_html = "".join(
                f'<li><strong>{esc(v.get("word"))}</strong> — <span class="ans">{esc(v.get("meaning"))}</span></li>'
                for v in np_data["editorialVocab"]
            )
            parts.append(f'<div class="news-sub">৫. লেখায় ব্যবহারের জন্য শক্তিশালী শব্দ (Editorial Vocab):</div><ul class="bcs-ul">{ev_html}</ul>')
        parts.append("</div>")

    if any(pa.get(k) for k in ("rootCauses", "theoryAndLogic", "solutionPoints", "challenges")):
        parts.append('<div class="news-box" style="background:#faf5ff;border-color:#a855f7;"><div class="news-title" style="color:#6b21a8;border-color:#e9d5ff;">🧩 Problem-Solving &amp; Logical Analysis (Theory + Solution)</div>')
        if pa.get("rootCauses"):
            rc = "".join(f'<li><span class="ans">{esc(x)}</span></li>' for x in pa["rootCauses"])
            parts.append(f'<div class="news-sub" style="color:#581c87;">১. মূল কারণ (Root Causes):</div><ul class="bcs-ul">{rc}</ul>')
        if pa.get("theoryAndLogic"):
            tl = "".join(f'<li><strong>{esc(t.get("theory"))}:</strong> <span class="ans">{esc(t.get("application"))}</span></li>' for t in pa["theoryAndLogic"])
            parts.append(f'<div class="news-sub" style="color:#581c87;">২. থিওরি ও লজিক্যাল ফ্রেমওয়ার্ক (Theory &amp; Logic):</div><ul class="bcs-ul">{tl}</ul>')
        if pa.get("solutionPoints"):
            sp = "".join(f'<li><span class="pill" style="background:#7e22ce;margin-left:0;margin-right:4px;">{esc(s.get("horizon"))}</span> <span class="ans">{esc(s.get("point"))}</span></li>' for s in pa["solutionPoints"])
            parts.append(f'<div class="news-sub" style="color:#581c87;">৩. পয়েন্ট-বাই-পয়েন্ট সমাধান (Actionable Solutions):</div><ul class="bcs-ul">{sp}</ul>')
        if pa.get("challenges"):
            ch = "".join(f'<li>{esc(x)}</li>' for x in pa["challenges"])
            parts.append(f'<div class="news-sub" style="color:#581c87;">৪. চ্যালেঞ্জ ও উত্তরণের উপায়:</div><ul class="bcs-ul">{ch}</ul>')
        parts.append("</div>")

    if any(wg.get(k) for k in ("backgroundHistory", "hook", "bodyPoints", "conclusion")):
        parts.append('<div class="written-box">')
        if wg.get("backgroundHistory"):
            parts.append(f'<div class="written-blk"><span class="w-badge" style="background:#0f766e;">Background / History</span><div>{esc(wg["backgroundHistory"])}</div></div>')
        if wg.get("hook"):
            parts.append(f'<div class="written-blk"><span class="w-badge" style="background:#7c3aed;">Attractive Hook</span><div>{esc(wg["hook"])}</div></div>')
        if wg.get("bodyPoints"):
            bp_html = "".join(
                f'<li><span class="pill" style="background:#1d4ed8;margin-left:0;margin-right:4px;">{esc(b.get("transition"))}</span>'
                f'<strong>{esc(b.get("heading"))}:</strong> {esc(b.get("content"))}</li>'
                for b in wg["bodyPoints"]
            )
            parts.append(f'<div class="written-blk"><span class="w-badge" style="background:#1d4ed8;">Body &amp; Smooth Transitions</span><ul class="bcs-ul">{bp_html}</ul></div>')
        if wg.get("conclusion"):
            parts.append(f'<div class="written-blk"><span class="w-badge" style="background:#b91c1c;">Strong Conclusion</span><div>{esc(wg["conclusion"])}</div></div>')
        parts.append("</div>")

    if has_written:
        parts.append("</div>")

    if d.get("funBreakdown"):
        parts.append(f'<div class="fun-box"><strong>সহজ ও প্রাণবন্ত ব্যাখ্যা:</strong> {esc(d["funBreakdown"])}</div>')

    parts.append("</div>")
    return "".join(parts)


def load_demo_sheet() -> None:
    demo = {
        "id": "demo_sheet_1",
        "subject": "বাংলাদেশ বিষয়াবলি",
        "topic": "মুদ্রাস্ফীতি ও সমাধান (Demo)",
        "title": "মুদ্রাস্ফীতি: প্রিলি, রিটেন ও লজিক্যাল সমাধান",
        "mastered": False,
        "revisions": 1,
        "data": {
            "subject": "বাংলাদেশ বিষয়াবলি",
            "topic": "মুদ্রাস্ফীতি ও সমাধান (Demo)",
            "title": "মুদ্রাস্ফীতি: প্রিলি, রিটেন ও লজিক্যাল সমাধান",
            "banner": "Prili + Written + Problem-Solving Complete Sheet",
            "importantLines": [
                {"line": "মুদ্রাস্ফীতি নিয়ন্ত্রণের প্রধান মৌদ্রিক হাতিয়ার- ব্যাংক রেট ও রেপো রেট বৃদ্ধি", "tag": "VVI"},
                {"line": "Demand-Pull Inflation ঘটে যখন- সামগ্রিক চাহিদা সামগ্রিক জোগানের চেয়ে বেশি হয়", "tag": "44th"},
            ],
            "problemAnalysis": {
                "rootCauses": ["বাজার সিন্ডিকেট ও মধ্যস্বত্বভোগী", "আমদানি ব্যয় বৃদ্ধি ও ডলার সংকট"],
                "theoryAndLogic": [
                    {"theory": "Keynesian Demand-Pull & Cost-Push Theory", "application": "জোগান চেইন ঠিক না করে শুধু সুদের হার বাড়ালে Cost-Push মুদ্রাস্ফীতি পুরোপুরি কমে না।"}
                ],
                "solutionPoints": [
                    {"horizon": "Short-term", "point": "টিসিবি-র মাধ্যমে খোলাবাজারে পণ্য বিক্রি বাড়িয়ে তাৎক্ষণিক জোগান বৃদ্ধি।"},
                    {"horizon": "Long-term", "point": "কৃষি-লজিস্টিকস ও কোল্ড স্টোরেজ নেটওয়ার্ক গড়ে তোলা যাতে উৎপাদন ও বাজারের দূরত্ব কমে।"},
                ],
                "challenges": ["মনিটরিংয়ের অভাব — ডিজিটাল প্রাইস ট্র্যাকিং অ্যাপ চালু করে সমাধান সম্ভব।"],
            },
            "oneliners": [
                {"q": "বাংলাদেশে মুদ্রাস্ফীতি পরিমাপ করে-", "a": "বাংলাদেশ পরিসংখ্যান ব্যুরো (BBS)", "tag": "VVI"},
                {"q": "Phillips Curve দেখায়-", "a": "মুদ্রাস্ফীতি ও বেকারত্বের বিপরীত সম্পর্ক", "tag": ""},
            ],
            "autoMcqs": [
                {
                    "q": "বাংলাদেশে মূল্যস্ফীতি বা মুদ্রাস্ফীতি হিসাব করে কোন প্রতিষ্ঠান?",
                    "options": ["বাংলাদেশ ব্যাংক", "BBS", "BIDS", "NBR"],
                    "answerIndex": 1,
                    "explanation": "বাংলাদেশ পরিসংখ্যান ব্যুরো (BBS) প্রতি মাসে CPI-এর মাধ্যমে মূল্যস্ফীতি প্রকাশ করে।",
                }
            ],
            "funBreakdown": "সহজ কথায়: বাজারে যদি ১০টা আম থাকে কিন্তু ক্রেতা থাকে ৫০ জন, তখন আমের দাম বেড়ে যায়—এটাই মুদ্রাস্ফীতি!",
        },
    }
    if not any(s["id"] == demo["id"] for s in st.session_state.sheets):
        st.session_state.sheets.insert(0, demo)
    st.session_state.active_id = demo["id"]
    st.session_state.quiz_data = demo["data"]["autoMcqs"]
    st.session_state.quiz_submitted = False


def main() -> None:
    init_state()

    # Mobile-friendly custom CSS for Streamlit buttons/tabs
    st.markdown(
        """
        <style>
          .block-container { padding-top: 1.2rem; padding-bottom: 2rem; }
          .stButton>button { border-radius: 8px; font-weight: 600; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.title("⚙️ সেটিংস ও লাইব্রেরি")
        api_key = st.text_input("Gemini API Key", value=get_secret("GEMINI_API_KEY"), type="password", placeholder="AIza...")
        model_name = st.text_input("Model", value=DEFAULT_MODEL)
        api_url = st.text_input("API Base URL", value=DEFAULT_API_URL)
        if st.button("🔌 Test API Connection", use_container_width=True):
            ok, msg = test_gemini_connection(api_key, api_url, model_name)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

        st.session_state.global_instruction = st.text_area(
            "আমার স্থায়ী নির্দেশনা (সব শিটে প্রযোজ্য)",
            value=st.session_state.global_instruction,
            height=70,
            placeholder="যেমন: সবসময় সহজ বাংলা ও ইংরেজি মিক্স করে লিখবে...",
        )

        st.divider()
        total = len(st.session_state.sheets)
        done = sum(1 for s in st.session_state.sheets if s.get("mastered"))
        st.caption(f"অগ্রগতি: {done} / {total} পড়া শেষ")
        st.progress(done / total if total else 0.0)

        st.subheader("📚 Topic-wise নোটস")
        if st.session_state.sheets:
            sub_filter = st.selectbox("বিষয় ফিল্টার", ["সব বিষয়"] + SUBJECTS)
            for s in st.session_state.sheets:
                if sub_filter != "সব বিষয়" and s["subject"] != sub_filter:
                    continue
                badge = "✓ " if s.get("mastered") else ""
                if st.button(f"{badge}{s['topic']} ({s.get('revisions', 0)}x)", key=f"nav_{s['id']}", use_container_width=True):
                    st.session_state.active_id = s["id"]
                    st.session_state.quiz_data = s.get("data", {}).get("autoMcqs") or None
                    st.session_state.quiz_submitted = False
        else:
            st.info("এখনো কোনো নোট নেই।")

        st.divider()
        st.subheader("☁️ Cloud Sync (GitHub Gist)")
        gh_token = st.text_input("GitHub Token (gist)", value=get_secret("GITHUB_TOKEN"), type="password", placeholder="ghp_...")
        gh_gist_id = st.text_input("Gist ID (ফাঁকা রাখলে নতুন হবে)", value=st.session_state.gist_id)
        st.session_state.gist_id = gh_gist_id
        c_s1, c_s2 = st.columns(2)
        with c_s1:
            if st.button("☁️ Save", use_container_width=True):
                ok, new_gid, msg = sync_save_gist(gh_token, gh_gist_id, st.session_state.sheets, st.session_state.global_instruction)
                if ok:
                    st.session_state.gist_id = new_gid
                    st.success(f"{msg}\nGist ID: `{new_gid}`")
                else:
                    st.error(msg)
        with c_s2:
            if st.button("⬇️ Load", use_container_width=True):
                ok, parsed, msg = sync_load_gist(gh_token, gh_gist_id)
                if ok:
                    st.session_state.sheets = parsed.get("sheets", [])
                    st.session_state.global_instruction = parsed.get("global_instruction", "")
                    st.session_state.active_id = st.session_state.sheets[0]["id"] if st.session_state.sheets else None
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        st.divider()
        if st.session_state.sheets:
            st.download_button(
                "⬇️ Backup JSON",
                data=json.dumps(st.session_state.sheets, ensure_ascii=False, indent=2),
                file_name="bcs-sheets-backup.json",
                mime="application/json",
                use_container_width=True,
            )
        restore_file = st.file_uploader("Restore JSON", type=["json"], label_visibility="collapsed")
        if restore_file is not None:
            try:
                loaded = json.loads(restore_file.getvalue().decode("utf-8"))
                if isinstance(loaded, list):
                    st.session_state.sheets = loaded
                    st.session_state.active_id = loaded[0]["id"] if loaded else None
                    st.success("Backup রিস্টোর হয়েছে!")
            except Exception:
                st.error("সঠিক JSON ফাইল নয়।")

    st.title("📘 BCS Smart Sheet Pro")
    idx_data = load_knowledge_index()
    st.caption(
        f"Prili + Written + Problem-Solving + Newspaper Prep + MCQ • Memorized: {idx_data.get('total_pdfs', 0)} PDFs ({idx_data.get('total_exam_hits', 0)} Exam Lines)"
    )

    tab_gen, tab_study, tab_ext, tab_quiz, tab_search, tab_trans = st.tabs(
        [
            "✨ তৈরি করুন",
            "📖 পড়া ও রিভিশন",
            "📂 File & Name Extractor",
            "🧠 কুইজ ও টেকনিক",
            "🔍 শিট ও Exam খুঁজুন",
            "🔄 Translation & Precis",
        ]
    )

    with tab_gen:
        c1, c2 = st.columns(2)
        with c1:
            mode = st.selectbox(
                "শিট মোড",
                options=[
                    ("auto", "Auto (Prili + Written + MCQ সব একসাথে)"),
                    ("problem_solve", "🧩 Problem-Solving (Theory + Logic + Solution + Prili + Written)"),
                    ("newspaper_prep", "📰 Newspaper Pre-Read & Writing Prep"),
                    ("full_extract", "📄 Full PDF/Text Extract (সব ডিটেইলস)"),
                    ("english_focus", "🇬🇧 English Focus (Grammar + Vocabulary)"),
                    ("written", "✍️ BCS Written (History + Hook + Transitions + Conclusion)"),
                    ("oneliner", "⚡ One-Liner বুলেট শিট"),
                    ("two_col_entity", "📊 2-Column লেখক/ব্যক্তি টেবিল"),
                ],
                format_func=lambda x: x[1],
            )[0]
        with c2:
            subject_hint = st.selectbox("বিষয় (Subject)", ["auto"] + SUBJECTS)

        c3, c4, c5 = st.columns(3)
        with c3:
            topic_hint = st.text_input("টপিক (ঐচ্ছিক)", placeholder="যেমন: Inflation, সংবিধান...")
        with c4:
            detail_level = st.selectbox("ডিটেইলস লেভেল", ["Deep & Detailed (সব তথ্য)", "Quick Revision (সংক্ষিপ্ত)"])
        with c5:
            lang_pref = st.selectbox("ভাষা", ["বাংলা + English Mix (BCS Style)", "Pure বাংলা", "Pure English"])

        raw_text = st.text_area(
            "আপনার পড়া, পত্রিকার নিউজ, সমস্যা, অথবা টপিকের নাম দিন:",
            height=150,
            placeholder="এখানে নিউজ, বইয়ের অংশ, বা যেকোনো প্রশ্ন পেস্ট করুন...",
        )
        u_col1, u_col2 = st.columns([4, 1])
        with u_col1:
            source_url = st.text_input(
                "🌐 ওয়েবসাইট / নিউজ আর্টিকেল URL (ঐচ্ছিক — লিংক দিলে পেজ পড়ে নিবে):",
                placeholder="https://www.thedailystar.net/... বা https://www.prothomalo.com/...",
            )
        with u_col2:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            if st.button("🌐 নিউজ প্রিভিউ", use_container_width=True):
                if not source_url.strip():
                    st.warning("প্রথমে একটি URL দিন।")
                else:
                    with st.spinner("URL থেকে নিউজ আনা হচ্ছে..."):
                        try:
                            st.session_state.url_fetched_text = fetch_url_text(source_url.strip())
                            st.success(f"নিউজ পাওয়া গেছে ({len(st.session_state.url_fetched_text)} অক্ষর)!")
                        except Exception as ex:
                            st.session_state.url_fetched_text = ""
                            st.error(f"URL Error: {ex}")

        if st.session_state.url_fetched_text:
            with st.expander("📰 URL থেকে পাওয়া নিউজ (প্রিভিউ)"):
                st.text_area("Fetched URL Content", value=st.session_state.url_fetched_text, height=160, key="url_prev_box")

        custom_prompt = st.text_input(
            "আপনার বিশেষ নির্দেশনা (ঐচ্ছিক — আপনি ঠিক যেমন চান):",
            placeholder="যেমন: সংবিধানের অনুচ্ছেদগুলো অবশ্যই রাখবে / আরও উদাহরণ দিবে / রিটেন ফোকাস করবে...",
        )
        uploaded_file = st.file_uploader(
            "PDF, টেক্সট, HTML বা ছবি আপলোড করুন (ঐচ্ছিক)",
            type=["pdf", "txt", "md", "html", "htm", "png", "jpg", "jpeg", "webp"],
        )

        b1, b2 = st.columns([3, 1])
        with b1:
            run_gen = st.button("🚀 Gemini দিয়ে তৈরি করুন", type="primary", use_container_width=True)
        with b2:
            if st.button("🎯 Demo দেখুন", use_container_width=True):
                load_demo_sheet()
                st.success("Demo শিট লোড হয়েছে! 'পড়া ও রিভিশন' এবং 'কুইজ ও টেকনিক' ট্যাবে দেখুন।")

        if run_gen:
            if not api_key.strip():
                st.error("বাম পাশের মেনু (⚙️) খুলে আপনার Gemini API Key দিন।")
            elif not raw_text.strip() and not source_url.strip() and uploaded_file is None:
                st.error("টেক্সট, URL, বা একটি ফাইল/ছবি দিন।")
            else:
                combined_custom = " | ".join(x for x in [st.session_state.global_instruction.strip(), custom_prompt.strip()] if x)
                prog_bar = st.progress(0)
                status_box = st.empty()
                try:
                    url_text = ""
                    if source_url.strip():
                        status_box.info("🌐 URL থেকে নিউজ পড়া হচ্ছে...")
                        url_text = fetch_url_text(source_url.strip())
                        st.session_state.url_fetched_text = url_text
                    full_input_text = "\n\n".join(
                        x for x in [raw_text.strip(), f"[URL Content from {source_url.strip()}]:\n{url_text}" if url_text else ""] if x
                    )
                    status_box.info("🔍 সংশ্লিষ্ট ফাইল ও Exam ট্যাগ খোঁজা হচ্ছে...")
                    prog_bar.progress(10)
                    extra_kws = expand_query_with_gemini(api_key.strip(), api_url, model_name, f"{topic_hint} {full_input_text[:400]}")
                    mem_matches = search_memorized_sheets(
                        f"{topic_hint} {raw_text}".strip() or full_input_text[:200],
                        idx_data,
                        extra_terms=extra_kws,
                        limit=1000,
                    )

                    def _on_progress(cur: int, total_c: int, msg: str) -> None:
                        pct = min(95, 15 + int((cur / max(1, total_c)) * 80))
                        prog_bar.progress(pct)
                        status_box.info(f"⏳ {msg}")

                    res = generate_study_sheet(
                        api_key.strip(),
                        api_url,
                        model_name,
                        subject_hint,
                        topic_hint.strip(),
                        mode,
                        detail_level,
                        lang_pref,
                        combined_custom,
                        full_input_text,
                        uploaded_file,
                        mem_matches,
                        progress_cb=_on_progress,
                    )
                    prog_bar.progress(100)
                    status_box.empty()
                    new_sheet = {
                        "id": f"sheet_{int(time.time() * 1000)}",
                        "subject": res.get("subject") if res.get("subject") in SUBJECTS else (subject_hint if subject_hint != "auto" else "অন্যান্য"),
                        "topic": res.get("topic") or topic_hint.strip() or res.get("title") or "Topic",
                        "title": res.get("title") or "Study Sheet",
                        "mastered": False,
                        "revisions": 0,
                        "mem_matches": mem_matches,
                        "data": res,
                    }
                    st.session_state.sheets.insert(0, new_sheet)
                    st.session_state.active_id = new_sheet["id"]
                    st.session_state.quiz_data = res.get("autoMcqs") or None
                    st.session_state.quiz_submitted = False
                    st.success(f"সম্পন্ন! {len(mem_matches)}টি ফাইল ম্যাচসহ বিস্তারিত শিট তৈরি হয়েছে। '📖 পড়া ও রিভিশন' ট্যাবে দেখুন।")
                except Exception as e:
                    prog_bar.empty()
                    status_box.empty()
                    st.error(f"Error: {e}")

    active_sheet = next((s for s in st.session_state.sheets if s["id"] == st.session_state.active_id), None)

    with tab_study:
        if not active_sheet:
            st.info("প্রথমে 'তৈরি করুন' ট্যাব থেকে একটি নোট তৈরি করুন বা '🎯 Demo দেখুন' চাপুন।")
        else:
            col_a, col_b, col_c, col_d, col_e = st.columns(5)
            with col_a:
                st.session_state.recall_mode = st.toggle("🙈 Recall Mode", value=st.session_state.recall_mode)
            with col_b:
                bw_mode = st.toggle("🖨️ BW Mode", value=False)
            with col_c:
                if st.button("✓ পড়া শেষ" if not active_sheet.get("mastered") else "✓ Mastered", use_container_width=True):
                    active_sheet["mastered"] = not active_sheet.get("mastered", False)
                    st.rerun()
            with col_d:
                if st.button(f"🔁 +1 Rev ({active_sheet.get('revisions', 0)}x)", use_container_width=True):
                    active_sheet["revisions"] = active_sheet.get("revisions", 0) + 1
                    st.rerun()
            with col_e:
                if st.button("🗑️ Delete", use_container_width=True):
                    st.session_state.sheets = [s for s in st.session_state.sheets if s["id"] != active_sheet["id"]]
                    st.session_state.active_id = st.session_state.sheets[0]["id"] if st.session_state.sheets else None
                    st.rerun()

            sheet_html = render_sheet_html(active_sheet, recall_mode=st.session_state.recall_mode, bw=bw_mode)
            st.markdown(sheet_html, unsafe_allow_html=True)

            # Interactive Refine / Expand Box
            with st.expander("✏️ এই শিটটি আপনার মতো করে আপডেট / আরও ডিটেইলস যোগ করুন"):
                refine_txt = st.text_input("কী বদলাতে বা যোগ করতে চান?", placeholder="যেমন: এখানে আরও ৫টা MCQ ও ৩টা সমাধান পয়েন্ট যোগ করো...")
                if st.button("✨ আপডেট করুন", type="primary"):
                    if not api_key.strip():
                        st.error("সাইডবারে Gemini API Key দিন।")
                    elif not refine_txt.strip():
                        st.warning("আপডেট নির্দেশনা লিখুন।")
                    else:
                        with st.spinner("শিট আপডেট হচ্ছে..."):
                            try:
                                updated = refine_study_sheet(api_key.strip(), api_url, model_name, active_sheet["data"], refine_txt.strip())
                                active_sheet["data"] = updated
                                active_sheet["title"] = updated.get("title") or active_sheet["title"]
                                active_sheet["topic"] = updated.get("topic") or active_sheet["topic"]
                                st.session_state.quiz_data = updated.get("autoMcqs") or st.session_state.quiz_data
                                st.success("শিট আপডেট হয়েছে!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Refine Error: {e}")

            printable_doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{esc(active_sheet['title'])}</title></head><body>{render_sheet_html(active_sheet, False, bw_mode)}<script>window.print()</script></body></html>"
            st.download_button(
                "🖨️ Print / Save as PDF (HTML)",
                data=printable_doc,
                file_name=f"{active_sheet['topic']}.html",
                mime="text/html",
            )

    with tab_ext:
        st.subheader("📂 File Extractor & 🏷️ Name Extractor")
        st.caption("যেকোনো PDF, HTML, TXT, MD, ছবি বা নিউজ URL থেকে সম্পূর্ণ টেক্সট এবং সব ব্যক্তি/লেখক/বই/সংস্থা/স্থান/তারিখের নাম আলাদা করুন।")

        ext_src = st.radio(
            "উৎস বেছে নিন:",
            ["ফাইল আপলোড (PDF/TXT/HTML/Image)", "লোকাল ফোল্ডার থেকে ফাইল (d:\\bcs intelligent)", "নিউজ / ওয়েবসাইট URL", "সরাসরি টেক্সট পেস্ট"],
            horizontal=True,
        )

        ext_upload = None
        ext_local_choice = ""
        ext_url_input = ""
        ext_paste_input = ""

        if ext_src.startswith("ফাইল আপলোড"):
            ext_upload = st.file_uploader(
                "ফাইল দিন (PDF, TXT, MD, HTML, PNG, JPG)",
                type=["pdf", "txt", "md", "html", "htm", "csv", "json", "png", "jpg", "jpeg", "webp"],
                key="ext_file_up",
            )
        elif ext_src.startswith("লোকাল ফোল্ডার"):
            local_files = list_workspace_files()
            if not local_files:
                st.info("লোকাল ওয়ার্কস্পেস ফোল্ডার পাওয়া যায়নি (Streamlit Cloud-এ থাকলে ফাইল আপলোড ব্যবহার করুন)।")
            else:
                lf_filter = st.text_input("ফাইলের নাম খুঁজুন:", placeholder="যেমন: সংবিধান, নজরুল, Crack...", key="lf_filter")
                filtered_lf = [f for f in local_files if lf_filter.lower() in f.lower()] if lf_filter.strip() else local_files[:150]
                ext_local_choice = st.selectbox("ফাইল সিলেক্ট করুন:", filtered_lf if filtered_lf else ["কোনো ফাইল মেলেনি"])
        elif ext_src.startswith("নিউজ"):
            ext_url_input = st.text_input("URL দিন:", placeholder="https://www.prothomalo.com/...", key="ext_url_in")
        else:
            ext_paste_input = st.text_area("টেক্সট পেস্ট করুন:", height=160, key="ext_paste_in")

        ec1, ec2, ec3 = st.columns(3)
        with ec1:
            if st.button("📄 File Text Extract করুন", type="primary", use_container_width=True):
                try:
                    pages: List[Tuple[int, str]] = []
                    label = ""
                    if ext_src.startswith("ফাইল আপলোড"):
                        if ext_upload is None:
                            st.warning("প্রথমে একটি ফাইল আপলোড করুন।")
                        else:
                            label = ext_upload.name
                            pages, is_scanned = extract_uploaded_file_pages(ext_upload)
                            if is_scanned:
                                if not api_key.strip():
                                    st.warning("এটি স্ক্যান করা PDF বা ছবি — টেক্সট বের করতে সাইডবারে Gemini API Key দিন।")
                                else:
                                    with st.spinner("Gemini Vision দিয়ে ফাইল/ছবি থেকে টেক্সট পড়া হচ্ছে..."):
                                        b64 = base64.b64encode(ext_upload.getvalue()).decode("utf-8")
                                        mime = ext_upload.type or "application/octet-stream"
                                        ocr_res = call_gemini_json(
                                            api_key.strip(),
                                            api_url,
                                            model_name,
                                            'Extract ALL readable text accurately in original Bangla/English. Return ONLY JSON: {"text": "..."}',
                                            [{"text": "Extract all text from this file verbatim."}, {"inlineData": {"mimeType": mime, "data": b64}}],
                                        )
                                        pages = [(1, ocr_res.get("text", ""))]
                    elif ext_src.startswith("লোকাল ফোল্ডার") and ext_local_choice and ext_local_choice != "কোনো ফাইল মেলেনি":
                        label = ext_local_choice
                        pages = read_local_file_pages(ext_local_choice, max_pages=60)
                    elif ext_src.startswith("নিউজ"):
                        if not ext_url_input.strip():
                            st.warning("একটি URL দিন।")
                        else:
                            label = ext_url_input.strip()
                            with st.spinner("URL থেকে নিউজ আনা হচ্ছে..."):
                                fetched = fetch_url_text(ext_url_input.strip(), max_chars=50000)
                                pages = [(1, fetched)]
                    else:
                        if not ext_paste_input.strip():
                            st.warning("টেক্সট পেস্ট করুন।")
                        else:
                            label = "Pasted Text"
                            pages = [(1, ext_paste_input.strip())]

                    if pages:
                        combined = "\n\n".join(f"--- [Page {p}] ---\n{t}" for p, t in pages if t.strip())
                        st.session_state.extractor_pages = pages
                        st.session_state.extractor_text = combined
                        st.session_state.extractor_source_label = label
                        st.session_state.extractor_names_regex = extract_names_regex(combined)
                        st.session_state.extractor_names_ai = None
                        st.success(f"এক্সট্র্যাক্ট সম্পন্ন! {len(pages)}টি পৃষ্ঠা • {len(combined)} অক্ষর।")
                except Exception as ex:
                    st.error(f"Extract Error: {ex}")

        with ec2:
            if st.button("⚡ Fast Name Extract (API ছাড়াই)", use_container_width=True):
                target_txt = ext_paste_input.strip() if ext_src.startswith("সরাসরি") and ext_paste_input.strip() else st.session_state.extractor_text
                if not target_txt.strip():
                    st.warning("প্রথমে 'File Text Extract করুন' চাপুন অথবা টেক্সট পেস্ট করুন।")
                else:
                    st.session_state.extractor_names_regex = extract_names_regex(target_txt)
                    st.success("ফাস্ট Name Extraction সম্পন্ন!")

        with ec3:
            if st.button("🧠 AI Deep Name Extractor", use_container_width=True):
                target_txt = ext_paste_input.strip() if ext_src.startswith("সরাসরি") and ext_paste_input.strip() else st.session_state.extractor_text
                if not api_key.strip():
                    st.error("সাইডবারে Gemini API Key দিন।")
                elif not target_txt.strip() and ext_upload is None:
                    st.warning("প্রথমে ফাইল/URL এক্সট্র্যাক্ট করুন বা টেক্সট দিন।")
                else:
                    with st.spinner("সব ব্যক্তি, বই, সংস্থা, স্থান, আইন ও তারিখ আলাদা করা হচ্ছে..."):
                        try:
                            ai_names = extract_names_with_gemini(
                                api_key.strip(),
                                api_url,
                                model_name,
                                target_txt,
                                ext_upload if not target_txt.strip() else None,
                            )
                            st.session_state.extractor_names_ai = ai_names
                            st.success("AI Deep Name Extraction সম্পন্ন!")
                        except Exception as ex:
                            st.error(f"Name Extractor Error: {ex}")

        if st.session_state.extractor_text:
            with st.expander(f"📄 Extracted Text ({st.session_state.extractor_source_label} • {len(st.session_state.extractor_pages)} পৃষ্ঠা)", expanded=False):
                st.text_area("Extracted Content", value=st.session_state.extractor_text, height=240, key="ext_text_preview")
                dl_c1, dl_c2 = st.columns(2)
                with dl_c1:
                    st.download_button(
                        "⬇️ টেক্সট ডাউনলোড (.txt)",
                        data=st.session_state.extractor_text,
                        file_name="extracted_text.txt",
                        mime="text/plain",
                        use_container_width=True,
                    )
                with dl_c2:
                    if st.button("🚀 এই সম্পূর্ণ টেক্সট দিয়ে Detailed শিট বানান", type="primary", use_container_width=True):
                        if not api_key.strip():
                            st.error("সাইডবারে Gemini API Key দিন।")
                        else:
                            prog_ext = st.progress(0)
                            stat_ext = st.empty()
                            try:
                                def _ext_prog(cur: int, tot: int, msg: str) -> None:
                                    prog_ext.progress(min(95, int((cur / max(1, tot)) * 95)))
                                    stat_ext.info(f"⏳ {msg}")

                                res = generate_study_sheet(
                                    api_key.strip(),
                                    api_url,
                                    model_name,
                                    "auto",
                                    st.session_state.extractor_source_label or "Extracted Topic",
                                    "full_extract",
                                    "Deep & Detailed (সব তথ্য)",
                                    "বাংলা + English Mix (BCS Style)",
                                    st.session_state.global_instruction.strip(),
                                    st.session_state.extractor_text,
                                    None,
                                    [],
                                    progress_cb=_ext_prog,
                                )
                                prog_ext.progress(100)
                                stat_ext.empty()
                                new_sheet = {
                                    "id": f"sheet_{int(time.time() * 1000)}",
                                    "subject": res.get("subject") if res.get("subject") in SUBJECTS else "অন্যান্য",
                                    "topic": res.get("topic") or st.session_state.extractor_source_label or "Extracted",
                                    "title": res.get("title") or st.session_state.extractor_source_label or "Study Sheet",
                                    "mastered": False,
                                    "revisions": 0,
                                    "mem_matches": [],
                                    "data": res,
                                }
                                st.session_state.sheets.insert(0, new_sheet)
                                st.session_state.active_id = new_sheet["id"]
                                st.session_state.quiz_data = res.get("autoMcqs") or None
                                st.session_state.quiz_submitted = False
                                st.success("সম্পূর্ণ বিস্তারিত শিট তৈরি হয়েছে! '📖 পড়া ও রিভিশন' ট্যাবে দেখুন।")
                            except Exception as ex:
                                prog_ext.empty()
                                stat_ext.empty()
                                st.error(f"Error: {ex}")

        if st.session_state.extractor_names_regex:
            nr = st.session_state.extractor_names_regex
            with st.expander("⚡ Fast Extracted Names & Dates (Local)", expanded=not bool(st.session_state.extractor_names_ai)):
                nc1, nc2 = st.columns(2)
                with nc1:
                    st.markdown("**👤 বাংলা ব্যক্তি/সংস্থা:** " + (", ".join(f"`{x}`" for x in nr.get("bangla_titles_entities", [])) or "পাওয়া যায়নি"))
                    st.markdown("**📖 উদ্ধৃত বই/নাম:** " + (", ".join(f"`{x}`" for x in nr.get("quoted_titles", [])) or "পাওয়া যায়নি"))
                with nc2:
                    st.markdown("**🔤 English Names/Acronyms:** " + (", ".join(f"`{x}`" for x in nr.get("english_names", [])) or "None"))
                    st.markdown("**📅 সাল/অনুচ্ছেদ/তারিখ:** " + (", ".join(f"`{x}`" for x in nr.get("dates_and_laws", [])) or "পাওয়া যায়নি"))

        if st.session_state.extractor_names_ai:
            na = st.session_state.extractor_names_ai
            st.markdown(f"### 🧠 AI Extracted Names: {na.get('summaryTitle', '')}")
            cat_specs = [
                ("persons", "👤 ব্যক্তি / লেখক / চরিত্র", "name", "role"),
                ("works", "📚 বই / রচনা / পত্রিকা", "title", "meta"),
                ("organizations", "🏛️ সংস্থা / প্রতিষ্ঠান / জোট", "name", "detail"),
                ("places", "🌍 স্থান / দেশ / নদী", "name", "detail"),
                ("lawsAndTreaties", "⚖️ আইন / অনুচ্ছেদ / চুক্তি / পুরস্কার", "name", "detail"),
                ("datesAndEvents", "📅 গুরুত্বপূর্ণ তারিখ ও ঘটনা", "date", "event"),
            ]
            for key_name, heading, k1, k2 in cat_specs:
                items = na.get(key_name) or []
                if items:
                    st.markdown(f"**{heading} ({len(items)})**")
                    st.table([{"নাম": it.get(k1, ""), "তথ্য / ভূমিকা": it.get(k2, "")} for it in items])
            st.download_button(
                "⬇️ Extracted Names ডাউনলোড (.json)",
                data=json.dumps(na, ensure_ascii=False, indent=2),
                file_name="extracted_names.json",
                mime="application/json",
            )

    with tab_quiz:
        if not active_sheet:
            st.info("কুইজ দিতে প্রথমে একটি শিট তৈরি বা সিলেক্ট করুন।")
        else:
            q_col1, q_col2 = st.columns(2)
            with q_col1:
                if st.button("📝 নতুন ৫টি BCS MCQ তৈরি করুন", use_container_width=True):
                    if not api_key.strip():
                        st.error("সাইডবারে Gemini API Key দিন।")
                    else:
                        with st.spinner("প্রশ্ন তৈরি হচ্ছে..."):
                            try:
                                sys = (
                                    "Create 5 fresh BCS-style MCQs based on this study data.\n"
                                    f"{BANGLA_AND_HUMANOID_RULES}\n"
                                    'Return ONLY JSON: {"questions":[{"q":"...","options":["A","B","C","D"],"answerIndex":0,"explanation":"..."}]}'
                                )
                                q_res = call_gemini_json(api_key.strip(), api_url, model_name, sys, [{"text": json.dumps(active_sheet["data"], ensure_ascii=False)[:6000]}])
                                st.session_state.quiz_data = q_res.get("questions", [])
                                st.session_state.quiz_submitted = False
                            except Exception as e:
                                st.error(f"Quiz Error: {e}")
            with q_col2:
                if st.button("💡 মনে রাখার ছন্দ (Mnemonic)", use_container_width=True):
                    if not api_key.strip():
                        st.error("সাইডবারে Gemini API Key দিন।")
                    else:
                        with st.spinner("ছন্দ তৈরি হচ্ছে..."):
                            try:
                                sys = (
                                    "Create 3-5 catchy Bengali mnemonics/tricks for the facts in this data.\n"
                                    f"{BANGLA_AND_HUMANOID_RULES}\n"
                                    'Return ONLY JSON: {"tricks":["..."]}'
                                )
                                m_res = call_gemini_json(api_key.strip(), api_url, model_name, sys, [{"text": json.dumps(active_sheet["data"], ensure_ascii=False)[:5000]}])
                                active_sheet["mnemonics"] = m_res.get("tricks", [])
                            except Exception as e:
                                st.error(f"Mnemonic Error: {e}")

            if active_sheet.get("mnemonics"):
                st.success("**মনে রাখার ছন্দ ও টেকনিক:**\n" + "\n".join(f"- {t}" for t in active_sheet["mnemonics"]))

            if st.session_state.quiz_data:
                st.subheader("Quick MCQ Test")
                user_answers = []
                for idx, q in enumerate(st.session_state.quiz_data):
                    ans = st.radio(f"{idx + 1}. {q['q']}", q["options"], key=f"q_{active_sheet['id']}_{idx}", index=None)
                    user_answers.append(ans)
                if st.button("✅ উত্তর চেক করুন", type="primary"):
                    st.session_state.quiz_submitted = True
                if st.session_state.quiz_submitted:
                    score = 0
                    for idx, q in enumerate(st.session_state.quiz_data):
                        opts = q.get("options") or []
                        ans_idx = q.get("answerIndex", 0)
                        correct_opt = opts[ans_idx] if isinstance(ans_idx, int) and 0 <= ans_idx < len(opts) else (opts[0] if opts else "")
                        if user_answers[idx] == correct_opt and correct_opt:
                            score += 1
                            st.success(f"{idx + 1}. সঠিক! ({correct_opt}) — {q.get('explanation', '')}")
                        else:
                            st.error(f"{idx + 1}. ভুল। সঠিক উত্তর: {correct_opt} — {q.get('explanation', '')}")
                    st.info(f"মোট স্কোর: {score} / {len(st.session_state.quiz_data)}")

    with tab_search:
        st.subheader("🔍 আপনার সব ফাইল ও Exam-Tag খুঁজুন (৩,৮৪৩+ ফাইল)")
        q_search = st.text_input("যেকোনো টপিক, লেখক, সাল বা প্রশ্ন লিখুন (বাংলা বা ইংরেজি/Banglish যেকোনোভাবে):", placeholder="যেমন: Kazi Nazrul Islam, রবীন্দ্রনাথ, সংবিধান, Coleridge...")
        if q_search.strip():
            found = search_memorized_sheets(q_search.strip(), idx_data, limit=10000)
            if not found:
                st.warning("কোনো সরাসরি ম্যাচ পাওয়া যায়নি। অন্য কীওয়ার্ড দিয়ে চেষ্টা করুন।")
            else:
                unique_files = list(dict.fromkeys(m["file"] for m in found))
                st.success(f"{len(found)}টি ম্যাচ পাওয়া গেছে ({len(unique_files)}টি ফাইলে):")
                if st.button("🚀 এই সার্চ রেজাল্ট ও ফাইলগুলো থেকে ফুল ডিটেইলস শিট বানান", type="primary"):
                    if not api_key.strip():
                        st.error("সাইডবারে Gemini API Key দিন।")
                    else:
                        prog_s = st.progress(0)
                        stat_s = st.empty()
                        try:
                            def _s_prog(cur: int, tot: int, msg: str) -> None:
                                prog_s.progress(min(95, int((cur / max(1, tot)) * 95)))
                                stat_s.info(f"⏳ {msg}")

                            res = generate_study_sheet(
                                api_key.strip(),
                                api_url,
                                model_name,
                                "auto",
                                q_search.strip(),
                                "auto",
                                "Deep & Detailed (সব তথ্য)",
                                "বাংলা + English Mix (BCS Style)",
                                st.session_state.global_instruction.strip(),
                                q_search.strip(),
                                None,
                                found,
                                progress_cb=_s_prog,
                            )
                            prog_s.progress(100)
                            stat_s.empty()
                            new_sheet = {
                                "id": f"sheet_{int(time.time() * 1000)}",
                                "subject": res.get("subject") if res.get("subject") in SUBJECTS else "অন্যান্য",
                                "topic": res.get("topic") or q_search.strip(),
                                "title": res.get("title") or q_search.strip(),
                                "mastered": False,
                                "revisions": 0,
                                "mem_matches": found[:200],
                                "data": res,
                            }
                            st.session_state.sheets.insert(0, new_sheet)
                            st.session_state.active_id = new_sheet["id"]
                            st.session_state.quiz_data = res.get("autoMcqs") or None
                            st.session_state.quiz_submitted = False
                            st.success("ফুল ডিটেইলস শিট তৈরি হয়ে গেছে! '📖 পড়া ও রিভিশন' ট্যাবে দেখুন।")
                        except Exception as e:
                            prog_s.empty()
                            stat_s.empty()
                            st.error(f"Error: {e}")

                for m in found:
                    tags_str = " ".join(f"`{t}`" for t in m["tags"]) if m["tags"] else "`Sheet Fact`"
                    st.markdown(f"- **{m['file']}** (Page {m['page']}) • {tags_str}  \n  {m['line']}")

    with tab_trans:
        st.subheader("🔄 Bangla ↔ English Editorial Translation & Precis Lab")
        st.caption("BCS Written-এর Translation ও Precis অংশে সর্বোচ্চ নম্বর পাওয়ার জন্য")
        t_mode = st.selectbox(
            "মোড বেছে নিন",
            [
                "English → বাংলা (Standard BCS Editorial)",
                "বাংলা → English (Standard Editorial)",
                "Precis Writing (১/৩ অংশ + ৩টি Title + Word Count)",
            ],
        )
        passage = st.text_area(
            "অনুবাদ বা Precis করার জন্য প্যাসেজ দিন:",
            height=170,
            placeholder="যেকোনো পত্রিকার সম্পাদকীয় বা BCS Written প্যাসেজ পেস্ট করুন...",
        )
        if st.button("✨ অনুবাদ / Precis তৈরি করুন", type="primary", use_container_width=True):
            if not api_key.strip():
                st.error("সাইডবারে Gemini API Key দিন।")
            elif not passage.strip():
                st.warning("একটি প্যাসেজ দিন।")
            else:
                with st.spinner("Editorial Translation & Precis তৈরি হচ্ছে..."):
                    try:
                        sys = f"""You are a senior BCS Written English & Bangla examiner.
Task: {t_mode}
{BANGLA_AND_HUMANOID_RULES}
Analyze the passage and return ONLY valid JSON:
{{
  "editorialVersion": "High-scoring, natural, idiomatic BCS Written translation (or empty if Precis only)",
  "literalVersion": "Simple/accurate translation for clear understanding",
  "sentenceBreakdown": [
    {{"source": "Original sentence", "translated": "Best translation", "vocabNote": "Key phrase/idiom/grammar tip"}}
  ],
  "precis": {{
    "titles": ["Title 1", "Title 2", "Title 3"],
    "summary": "1/3rd length crisp precis in formal tone",
    "originalWords": 0,
    "precisWords": 0
  }}
}}"""
                        t_res = call_gemini_json(api_key.strip(), api_url, model_name, sys, [{"text": passage.strip()}])
                        st.session_state.translation_result = t_res
                    except Exception as e:
                        st.error(f"Translation Error: {e}")

        tr = st.session_state.translation_result
        if tr:
            if tr.get("editorialVersion"):
                st.success(f"**🏆 Standard Editorial Translation (BCS Written):**\n\n{tr['editorialVersion']}")
            if tr.get("literalVersion"):
                st.info(f"**📘 সহজ / Literal Translation:**\n\n{tr['literalVersion']}")
            if tr.get("precis") and tr["precis"].get("summary"):
                pr = tr["precis"]
                st.warning(
                    f"**✂️ Precis (Titles: {', '.join(pr.get('titles', []))})**\n\n"
                    f"{pr.get('summary')}\n\n"
                    f"*Word count: {pr.get('precisWords', '-')} / {pr.get('originalWords', '-')}*"
                )
            if tr.get("sentenceBreakdown"):
                with st.expander("🔍 Sentence-by-Sentence Breakdown & Vocabulary"):
                    for idx, sb in enumerate(tr["sentenceBreakdown"], 1):
                        st.markdown(
                            f"**{idx}.** {sb.get('source', '')}  \n"
                            f"➔ **{sb.get('translated', '')}**  \n"
                            f"*Tip:* `{sb.get('vocabNote', '')}`"
                        )


if __name__ == "__main__":
    main()
