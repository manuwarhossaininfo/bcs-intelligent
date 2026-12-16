import base64
import html
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Tuple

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


def expand_query_terms(query: str) -> List[str]:
    raw_words = [w.strip().lower() for w in re.split(r"[\s,.;:?!()\[\]]+", query) if len(w.strip()) >= 2]
    expanded: List[str] = []
    for w in raw_words:
        if w not in expanded:
            expanded.append(w)
        if w in BANGLISH_TO_BENGALI:
            bn = BANGLISH_TO_BENGALI[w]
            if bn not in expanded:
                expanded.append(bn)
    return expanded


def read_local_source_text(file_label: str, max_chars: int = 24000) -> str:
    """If running locally and the source file exists on disk, read its full text."""
    candidate = Path(file_label)
    if not candidate.is_absolute():
        candidate = WORKSPACE_DIR / file_label
    if not candidate.exists() or not candidate.is_file():
        return ""
    try:
        if candidate.suffix.lower() == ".pdf":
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
        elif candidate.suffix.lower() in (".html", ".htm"):
            raw = candidate.read_text(encoding="utf-8", errors="ignore")
            clean = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
            clean = re.sub(r"<[^>]+>", " ", clean)
            clean = re.sub(r"\s+", " ", clean).strip()
            return f"\n--- [File: {candidate.name}] ---\n{clean[:max_chars]}"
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


def search_memorized_sheets(query: str, index_data: Dict[str, Any], limit: int = 10000) -> List[Dict[str, Any]]:
    words = expand_query_terms(query)
    if not words:
        return []
    matches: List[Dict[str, Any]] = []
    for sh in index_data.get("sheets", []):
        fname = sh.get("file", "")
        fname_l = fname.lower()
        fname_hits = sum(1 for w in words if w in fname_l)
        for hit in sh.get("exam_hits", []):
            line = hit.get("line", "")
            line_l = line.lower()
            line_hits = sum(1 for w in words if w in line_l)
            if line_hits > 0 or fname_hits >= 2:
                score = line_hits * 3 + fname_hits * 4 + len(hit.get("tags", []))
                matches.append({
                    "score": score,
                    "file": fname,
                    "page": hit.get("page", 1),
                    "tags": hit.get("tags", []),
                    "line": line,
                })
        for kl in sh.get("key_lines", []):
            kl_l = kl.lower()
            kl_hits = sum(1 for w in words if w in kl_l)
            if kl_hits > 0 or fname_hits >= 2:
                score = kl_hits * 2 + fname_hits * 3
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
        key = (m["file"], m["line"])
        if key not in seen:
            seen.add(key)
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


def call_gemini_json(
    api_key: str,
    api_url: str,
    model: str,
    system_instruction: str,
    parts: List[Dict[str, Any]],
) -> Dict[str, Any]:
    endpoint = build_endpoint(api_url, model, api_key)
    payload = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.35,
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
    text = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
    )
    if not text:
        raise RuntimeError("Gemini কোনো উত্তর দেয়নি।")
    return json.loads(text)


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


def fetch_url_text(url: str, max_chars: int = 20000) -> str:
    """Fetch a webpage/news article URL and extract clean readable text."""
    url = url.strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    session = get_http_session()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
    }
    resp = session.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    parser = TextExtractor()
    parser.feed(resp.text)
    text = re.sub(r"\s+", " ", "".join(parser.chunks)).strip()
    return text[:max_chars]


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


def expand_query_with_gemini(api_key: str, api_url: str, model: str, user_query: str) -> str:
    """Expand any English/Banglish/Bengali topic into bilingual BCS search keywords."""
    if not api_key or not user_query.strip():
        return user_query
    try:
        sys = (
            "Extract 12-18 search keywords for this BCS study query in BOTH Bengali script and English "
            "(including Bengali transliteration, synonyms, key authors, and related terms). "
            'Return ONLY JSON: {"keywords": ["..."]}'
        )
        res = call_gemini_json(api_key, api_url, model, sys, [{"text": user_query[:600]}])
        kws = res.get("keywords") or []
        return user_query + " " + " ".join(str(k) for k in kws)
    except Exception:
        return user_query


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
) -> Dict[str, Any]:
    mem_context = ""
    if mem_matches:
        mem_lines = [
            f"- [{m['file']} | p.{m['page']} | Exam: {', '.join(m['tags']) or 'Sheet Fact'}] {m['line']}"
            for m in mem_matches[:150]
        ]
        # Read full text of top 4 matching local files if available on disk
        top_files = []
        for m in mem_matches:
            if m["file"] not in top_files:
                top_files.append(m["file"])
            if len(top_files) >= 4:
                break
        full_file_texts = "".join(read_local_source_text(f, max_chars=15000) for f in top_files)
        mem_context = (
            "\nMEMORIZED USER SHEETS & PAST EXAM MATCHES (Include ALL of these facts & exam tags!):\n"
            + "\n".join(mem_lines)
            + (f"\n\nFULL SOURCE FILE CONTENT FROM USER'S DISK:\n{full_file_texts}" if full_file_texts else "")
        )

    is_written_mode = mode in ("written", "newspaper_prep", "problem_solve") or any(
        w in (raw_text + " " + custom_instruction + " " + topic_hint).lower()
        for w in ("written", "রিটেন", "লিখিত", "essay", "রচনা", "focus writing", "editorial")
    )

    written_rule = (
        '4. WRITTEN SECTION REQUIRED: Since this is a Written/Analytical/Editorial request, populate "writtenGuide" (backgroundHistory, hook, bodyPoints with transitions, conclusion) AND "problemAnalysis" (rootCauses, theoryAndLogic, solutionPoints, challenges).'
        if is_written_mode
        else '4. PRILI-ONLY MODE (NO HOOK/CONCLUSION): This is a Preliminary (Prili) sheet, NOT a Written essay. Leave "writtenGuide" COMPLETELY EMPTY ({}) — DO NOT generate hook, bodyPoints, or conclusion!'
    )

    system_instruction = f"""You are an expert BCS (Bangladesh Civil Service) mentor & study-sheet designer who makes studying effortless, lively, fast, and deeply detail-oriented.

USER PREFERENCES (HIGHEST PRIORITY — FOLLOW STRICTLY):
- Detail Level: {detail_level}
- Language Preference: {lang_pref}
- Custom User Instructions: {custom_instruction or "None"}
{mem_context}

CORE RULES:
1. EXHAUSTIVE PRILI DETAILS (CRITICAL): Never compress a rich topic or 5-page sheet into 20-25 lines! Extract EVERY SINGLE fact, date, work, poem, novel, essay, magazine, title/epithet, quote, character, and past exam question (aim for 50-150+ items across oneliners, entities, and cards).
2. IMPORTANT LINES & EXAM INDICATION: Always extract 8-15 highest-yield, must-know lines in "importantLines" with exam tags (e.g. "44th", "৩৬তম", "PSC").
3. NEWSPAPER PRE-READ & WRITING PREP: Whenever the user gives a newspaper article/news OR mode is "newspaper_prep", populate "newsPrep" (background, coreIssue, keyTerms, dataAndPolicy, editorialVocab).
{written_rule}
5. ENGLISH FOCUS: Whenever the content is English or mode is "english_focus", populate "englishFocus" with "grammarRules" and "vocabulary".
6. COMPLETE PRILI + MCQ: Always include 5-10 high-yield BCS Preliminary MCQs in "autoMcqs".
7. LIVELY & JOYFUL LEARNING: Include "funBreakdown" with an easy, lively explanation, analogy, or memory hook.
8. CLASSIFICATION: If subject_hint != "auto", prefer "{subject_hint}".

{get_schema_text()}"""

    parts: List[Dict[str, Any]] = [
        {
            "text": (
                f"Mode: {mode}\n"
                f"Subject Hint: {subject_hint}\n"
                f"Topic Hint: {topic_hint or 'Auto'}\n\n"
                f"Content:\n{raw_text or 'See attached file.'}"
            )
        }
    ]

    if uploaded_file is not None:
        file_bytes = uploaded_file.getvalue()
        b64 = base64.b64encode(file_bytes).decode("utf-8")
        mime = uploaded_file.type or "application/octet-stream"
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})

    return call_gemini_json(api_key, api_url, model, system_instruction, parts)


def refine_study_sheet(
    api_key: str,
    api_url: str,
    model: str,
    existing_data: Dict[str, Any],
    refine_request: str,
) -> Dict[str, Any]:
    system_instruction = f"""You are an expert BCS mentor. The user wants to update/expand an existing study sheet JSON according to their exact instruction while keeping all existing valid facts intact unless asked to change them.
User's Update Request: "{refine_request}"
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

    tab_gen, tab_study, tab_quiz, tab_search, tab_trans = st.tabs(
        ["✨ তৈরি করুন", "📖 পড়া ও রিভিশন", "🧠 কুইজ ও টেকনিক", "🔍 শিট ও Exam খুঁজুন", "🔄 Translation & Precis"]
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
        source_url = st.text_input(
            "🌐 ওয়েবসাইট / নিউজ আর্টিকেল URL (ঐচ্ছিক — লিংক দিলে পেজ পড়ে নিবে):",
            placeholder="https://www.thedailystar.net/... বা https://www.prothomalo.com/...",
        )
        custom_prompt = st.text_input(
            "আপনার বিশেষ নির্দেশনা (ঐচ্ছিক — আপনি ঠিক যেমন চান):",
            placeholder="যেমন: সংবিধানের অনুচ্ছেদগুলো অবশ্যই রাখবে / আরও উদাহরণ দিবে / রিটেন ফোকাস করবে...",
        )
        uploaded_file = st.file_uploader("ছবি বা PDF আপলোড করুন (ঐচ্ছিক)", type=["pdf", "png", "jpg", "jpeg", "webp"])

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
                st.error("টেক্সট, URL, বা একটি PDF/ছবি দিন।")
            else:
                combined_custom = " | ".join(x for x in [st.session_state.global_instruction.strip(), custom_prompt.strip()] if x)
                with st.spinner("Phase 1: ফাইল থেকে সব ম্যাচ খুঁজছে ও Phase 2: AI ফুল শিট তৈরি করছে..."):
                    try:
                        url_text = ""
                        if source_url.strip():
                            url_text = fetch_url_text(source_url.strip())
                        full_input_text = "\n\n".join(x for x in [raw_text.strip(), f"[URL Content from {source_url.strip()}]:\n{url_text}" if url_text else ""] if x)
                        expanded_q = expand_query_with_gemini(api_key.strip(), api_url, model_name, f"{topic_hint} {full_input_text[:600]}")
                        mem_matches = search_memorized_sheets(expanded_q, idx_data, limit=10000)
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
                        )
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
                        st.success(f"সম্পন্ন! Phase 1-এ {len(mem_matches)}টি ফাইল ম্যাচ ও Phase 2-এ AI ফুল শিট তৈরি হয়েছে। 'পড়া ও রিভিশন' ট্যাবে দেখুন।")
                    except Exception as e:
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
                                sys = 'Create 5 fresh BCS-style MCQs based on this study data. Return ONLY JSON: {"questions":[{"q":"...","options":["A","B","C","D"],"answerIndex":0,"explanation":"..."}]}'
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
                                sys = 'Create 3-5 catchy Bengali mnemonics/tricks for the facts in this data. Return ONLY JSON: {"tricks":["..."]}'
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
                        correct_opt = q["options"][q["answerIndex"]]
                        if user_answers[idx] == correct_opt:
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
                        with st.spinner("সবগুলো ম্যাচিং ফাইল ও প্রশ্ন নিয়ে ফুল ডিটেইলস শিট তৈরি হচ্ছে..."):
                            try:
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
                                )
                                new_sheet = {
                                    "id": f"sheet_{int(time.time() * 1000)}",
                                    "subject": res.get("subject") if res.get("subject") in SUBJECTS else "অন্যান্য",
                                    "topic": res.get("topic") or q_search.strip(),
                                    "title": res.get("title") or q_search.strip(),
                                    "mastered": False,
                                    "revisions": 0,
                                    "mem_matches": found[:40],
                                    "data": res,
                                }
                                st.session_state.sheets.insert(0, new_sheet)
                                st.session_state.active_id = new_sheet["id"]
                                st.session_state.quiz_data = res.get("autoMcqs") or None
                                st.session_state.quiz_submitted = False
                                st.success("ফুল ডিটেইলস শিট তৈরি হয়ে গেছে! 'পড়া ও রিভিশন' ট্যাবে দেখুন।")
                            except Exception as e:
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
