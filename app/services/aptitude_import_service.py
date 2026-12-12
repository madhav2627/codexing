"""Document, PDF (with OCR fallback), CSV, JSON, and XLSX import/export engine for Aptitude Arena."""

import csv
import hashlib
import io
import json
import re
import shutil
import uuid
from pathlib import Path

from flask import current_app
import openpyxl
from openpyxl.styles import Font, PatternFill

from app.extensions import db
from app.models.aptitude import (
    AptitudeCategory,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeTopic,
    AptitudeUploadedDocument,
)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB limit per uploaded file
MAX_PDF_PAGES = 60
MAX_SPREADSHEET_ROWS = 500

TEMPLATE_HEADERS = [
    "Question ID",
    "Question Number",
    "Category",
    "Module",
    "Topic",
    "Subtopic",
    "Difficulty",
    "Question Type",
    "Question Text",
    "Option A",
    "Option B",
    "Option C",
    "Option D",
    "Correct Answer",
    "Explanation",
    "Step-by-Step Solution",
    "Hint",
    "Shortcut",
    "Wrong Options Note",
    "Marks",
    "Negative Marks",
    "Time Limit",
    "Tags",
    "Status",
]


def sanitize_text(val) -> str:
    """Strip unsafe control bytes and inline script tags while preserving math notation."""
    if val is None:
        return ""
    text = str(val)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r"<\s*/?\s*script[^>]*>", "", text, flags=re.I)
    return text.strip()


def normalize_prompt_key(prompt: str) -> str:
    return re.sub(r"\s+", " ", (prompt or "").strip().lower())


def get_ocr_capabilities() -> dict:
    """Report actual OCR capability cleanly without inventing fake OCR support."""
    tess_cmd = shutil.which("tesseract")
    return {
        "pymupdf_available": True,
        "tesseract_available": bool(tess_cmd),
        "tesseract_path": tess_cmd or "",
    }


def _run_ocr_on_pil_image(img) -> tuple[str, bool, str | None]:
    """Run local Tesseract OCR when available; otherwise return explicit non-failing notice."""
    tess_cmd = shutil.which("tesseract")
    if not tess_cmd:
        return "", False, "Tesseract OCR binary is not installed on this server."
    try:
        import pytesseract

        text = pytesseract.image_to_string(img) or ""
        return text, True, None
    except Exception as exc:
        return "", False, f"OCR execution failed: {exc}"


def save_uploaded_document(
    user_id: int | None,
    file_storage,
    purpose: str,
    allowed_exts: tuple[str, ...],
) -> tuple[AptitudeUploadedDocument | None, bytes | None, str | None]:
    """Validate extension, size, magic signature, hash, and save securely outside web static root."""
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None, None, "Please select a file to upload."

    orig_name = Path(file_storage.filename).name
    ext = Path(orig_name).suffix.lower()
    if ext not in allowed_exts:
        return (
            None,
            None,
            f"Unsupported file format '{ext or 'unknown'}'. Allowed: {', '.join(allowed_exts)}.",
        )

    raw_bytes = file_storage.read()
    if not raw_bytes:
        return None, None, f"Uploaded file '{orig_name}' is empty."
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        return (
            None,
            None,
            f"File '{orig_name}' exceeds the maximum {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit.",
        )

    # Validate actual file header signatures to reject masqueraded/corrupted/macro files
    if ext == ".pdf" and not raw_bytes.lstrip().startswith(b"%PDF-"):
        return None, None, "Invalid or corrupted PDF file signature."
    if ext == ".xlsx" and not raw_bytes.startswith(b"PK\x03\x04"):
        return None, None, "Invalid or corrupted XLSX spreadsheet file."
    if ext in (".csv", ".json"):
        if b"\x00" in raw_bytes[:2048]:
            return None, None, f"File '{orig_name}' contains binary bytes and is not valid {ext.upper()} text."

    sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
    upload_dir = Path(current_app.instance_path) / "aptitude_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    (upload_dir / stored_name).write_bytes(raw_bytes)

    doc = AptitudeUploadedDocument(
        uploaded_by_id=user_id,
        purpose=purpose,
        original_filename=orig_name[:255],
        stored_filename=stored_name,
        mime_type=(getattr(file_storage, "mimetype", "") or "application/octet-stream")[:120],
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256_hex,
        page_count=1,
        extraction_status="pending",
    )
    db.session.add(doc)
    db.session.flush()
    return doc, raw_bytes, None


# ---------------------------------------------------------------------------
# Templates & Export (CSV, JSON, XLSX)
# ---------------------------------------------------------------------------
SAMPLE_TEMPLATE_ROWS = [
    [
        "Q-101",
        "1",
        "Quantitative Aptitude",
        "Arithmetic",
        "Percentages",
        "Successive Change",
        "easy",
        "mcq",
        "If the price of sugar increases by 25%, by what percent must consumption drop to keep expenditure unchanged?",
        "20%",
        "25%",
        "16.67%",
        "15%",
        "A",
        "Drop % = (25 / 125) * 100 = 20%.",
        "1. Let old price = 100, consumption = 1. New price = 125. 2. Need qty = 100/125 = 0.80 -> 20% drop.",
        "Apply r / (100 + r) * 100 formula.",
        "1/4 rise offsets 1/5 = 20% drop.",
        "25% forgets new denominator 125.",
        "1",
        "0",
        "60",
        "percentages,arithmetic",
        "draft",
    ],
    [
        "Q-102",
        "2",
        "Logical Reasoning",
        "Basic Reasoning",
        "Number Series",
        "Square Differences",
        "medium",
        "numerical",
        "Find the missing number in the series: 3, 7, 16, 32, 57, ?",
        "",
        "",
        "",
        "",
        "93",
        "Differences are 2^2=4, 3^2=9, 4^2=16, 5^2=25. Next difference = 6^2=36 -> 57 + 36 = 93.",
        "Subtract consecutive terms to reveal squares.",
        "Compute consecutive first differences.",
        "Add 36 directly to 57.",
        "",
        "2",
        "0.5",
        "75",
        "series,squares",
        "draft",
    ],
]


def build_spreadsheet_template(fmt: str = "csv", sample: bool = False) -> tuple[bytes, str, str]:
    """Generate empty or sample-filled CSV or XLSX template bytes safely."""
    rows = [TEMPLATE_HEADERS] + (SAMPLE_TEMPLATE_ROWS if sample else [])
    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Aptitude Questions"
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=10)
        for r_idx, row in enumerate(rows, start=1):
            for c_idx, val in enumerate(row, start=1):
                cell = ws.cell(row=r_idx, column=c_idx, value=val)
                if r_idx == 1:
                    cell.fill = header_fill
                    cell.font = header_font
        ws.freeze_panes = "A2"
        buf = io.BytesIO()
        wb.save(buf)
        name = "aptitude_template_sample.xlsx" if sample else "aptitude_template_empty.xlsx"
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            name,
        )

    out = io.StringIO()
    writer = csv.writer(out)
    for row in rows:
        writer.writerow(row)
    name = "aptitude_template_sample.csv" if sample else "aptitude_template_empty.csv"
    return out.getvalue().encode("utf-8"), "text/csv; charset=utf-8", name


def export_questions_bundle(questions: list[AptitudeQuestion], fmt: str = "csv") -> tuple[bytes, str, str]:
    """Export AptitudeQuestion rows to CSV, JSON, or XLSX."""
    if fmt == "json":
        payload = [
            {
                "question_id": q.slug,
                "category": q.category.name if q.category else "",
                "module": q.module.title if q.module else (q.topic.module.title if q.topic and q.topic.module else ""),
                "topic": q.topic.title if q.topic else "",
                "topic_slug": q.topic.slug if q.topic else "",
                "subtopic": q.subtopic or "",
                "difficulty": q.difficulty,
                "question_type": q.question_type,
                "prompt": q.prompt,
                "options": q.options_json or [],
                "correct_option_index": q.correct_option_index,
                "numerical_answer": q.numerical_answer,
                "explanation": q.explanation,
                "approach": q.approach,
                "hint": q.hint,
                "shortcut": q.shortcut,
                "wrong_options_note": q.wrong_options_note,
                "marks": float(q.marks or 1.0),
                "negative_marks": float(q.negative_marks or 0.0),
                "time_limit_seconds": q.time_limit_seconds or 60,
                "tags": q.tags_json or [],
                "status": q.status or "published",
            }
            for q in questions
        ]
        return (
            json.dumps({"questions": payload}, indent=2, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            "aptitude_questions_export.json",
        )

    rows = [TEMPLATE_HEADERS]
    for idx, q in enumerate(questions, start=1):
        opts = list(q.options_json or [])
        while len(opts) < 4:
            opts.append("")
        corr = (
            str(q.numerical_answer)
            if q.question_type == "numerical"
            else (
                chr(65 + int(q.correct_option_index))
                if q.correct_option_index is not None and 0 <= int(q.correct_option_index) < 4
                else ""
            )
        )
        rows.append(
            [
                q.slug,
                str(idx),
                q.category.name if q.category else "",
                q.module.title if q.module else (q.topic.module.title if q.topic and q.topic.module else ""),
                q.topic.title if q.topic else "",
                q.subtopic or "",
                q.difficulty,
                q.question_type,
                q.prompt,
                opts[0],
                opts[1],
                opts[2],
                opts[3],
                corr,
                q.explanation or "",
                q.approach or "",
                q.hint or "",
                q.shortcut or "",
                q.wrong_options_note or "",
                str(q.marks if q.marks is not None else 1.0),
                str(q.negative_marks if q.negative_marks is not None else 0.0),
                str(q.time_limit_seconds or 60),
                ",".join(q.tags_json or []),
                q.status or ("published" if q.is_active else "draft"),
            ]
        )

    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Exported Questions"
        for row in rows:
            ws.append(row)
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "aptitude_questions_export.xlsx",
        )

    out = io.StringIO()
    writer = csv.writer(out)
    for row in rows:
        writer.writerow(row)
    return out.getvalue().encode("utf-8"), "text/csv; charset=utf-8", "aptitude_questions_export.csv"


# ---------------------------------------------------------------------------
# Tabular Row Normalization & Validation (CSV, JSON, XLSX)
# ---------------------------------------------------------------------------
def _norm_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (name or "").strip().lower()).strip("_")


def _extract_row_dict(raw_dict: dict) -> dict:
    """Normalize flexible column keys from CSV / XLSX / JSON into canonical question dict."""
    norm = {_norm_col(k): v for k, v in raw_dict.items() if k is not None}

    def pick(*keys):
        for k in keys:
            if k in norm and norm[k] not in (None, ""):
                return norm[k]
        return None

    qtype_raw = sanitize_text(pick("question_type", "type", "qtype") or "mcq").lower()
    if qtype_raw in ("numeric", "integer", "float", "nat", "number"):
        qtype_raw = "numerical"

    opts = []
    if isinstance(raw_dict.get("options"), list):
        opts = [sanitize_text(o) for o in raw_dict["options"] if sanitize_text(o)]
    else:
        for k in ("option_a", "opt_a", "a"):
            if pick(k) is not None:
                opts.append(sanitize_text(pick(k)))
                break
        for k in ("option_b", "opt_b", "b"):
            if pick(k) is not None:
                opts.append(sanitize_text(pick(k)))
                break
        for k in ("option_c", "opt_c", "c"):
            if pick(k) is not None:
                opts.append(sanitize_text(pick(k)))
                break
        for k in ("option_d", "opt_d", "d"):
            if pick(k) is not None:
                opts.append(sanitize_text(pick(k)))
                break

    tags_raw = pick("tags", "tag")
    if isinstance(tags_raw, list):
        tags = [sanitize_text(t) for t in tags_raw if sanitize_text(t)]
    elif tags_raw:
        tags = [sanitize_text(t) for t in str(tags_raw).split(",") if sanitize_text(t)]
    else:
        tags = []

    raw_corr = pick(
        "correct_answer",
        "answer",
        "correct_option",
        "correct_option_index",
        "numerical_answer",
        "key",
    )

    return {
        "question_id": sanitize_text(pick("question_id", "qid", "id", "slug")),
        "question_number": sanitize_text(pick("question_number", "q_no", "qno", "number")),
        "category": sanitize_text(pick("category", "category_slug", "category_name", "section")),
        "module": sanitize_text(pick("module", "module_code", "module_title")),
        "topic": sanitize_text(pick("topic", "topic_slug", "topic_title")),
        "subtopic": sanitize_text(pick("subtopic")),
        "difficulty": sanitize_text(pick("difficulty", "level") or "medium").lower(),
        "question_type": qtype_raw,
        "prompt": sanitize_text(pick("question_text", "prompt", "question")),
        "options": opts,
        "raw_correct_answer": sanitize_text(raw_corr) if raw_corr is not None else "",
        "explanation": sanitize_text(pick("explanation", "solution", "detailed_explanation")),
        "approach": sanitize_text(pick("step_by_step_solution", "approach", "steps", "method")),
        "hint": sanitize_text(pick("hint")),
        "shortcut": sanitize_text(pick("shortcut")),
        "wrong_options_note": sanitize_text(pick("wrong_options_note")),
        "marks": pick("marks"),
        "negative_marks": pick("negative_marks", "negative_marking"),
        "time_limit_seconds": pick("time_limit", "time_limit_seconds"),
        "tags": tags,
        "status": sanitize_text(pick("status", "publication_status") or "draft").lower(),
    }


def parse_spreadsheet_bytes(raw_bytes: bytes, ext: str) -> tuple[list[dict], list[str]]:
    """Parse CSV or macro-safe read-only XLSX bytes into raw normalized row dicts."""
    errors: list[str] = []
    rows_out: list[dict] = []

    if ext == ".csv":
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                text = raw_bytes.decode("latin-1")
            except Exception:
                return [], ["Unable to decode CSV text encoding cleanly."]
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            return [], ["CSV file contains no header row."]
        for i, row in enumerate(reader, start=1):
            if i > MAX_SPREADSHEET_ROWS:
                errors.append(f"Row limit ({MAX_SPREADSHEET_ROWS}) exceeded; extra rows truncated.")
                break
            if any(v is not None and str(v).strip() != "" for v in row.values()):
                rows_out.append(row)
        return rows_out, errors

    if ext == ".xlsx":
        try:
            wb = openpyxl.load_workbook(
                io.BytesIO(raw_bytes), read_only=True, data_only=True, keep_links=False
            )
            ws = wb.active
            it = ws.iter_rows(values_only=True)
            header_raw = next(it, None)
            if not header_raw:
                return [], ["XLSX worksheet is empty."]
            headers = [sanitize_text(h) for h in header_raw]
            if not any(headers):
                return [], ["XLSX header row is empty."]
            for idx, rvals in enumerate(it, start=1):
                if idx > MAX_SPREADSHEET_ROWS:
                    errors.append(f"Row limit ({MAX_SPREADSHEET_ROWS}) exceeded; extra rows truncated.")
                    break
                if not rvals or not any(v is not None and str(v).strip() != "" for v in rvals):
                    continue
                row_dict = {
                    headers[c]: rvals[c] if c < len(rvals) else ""
                    for c in range(len(headers))
                    if headers[c]
                }
                rows_out.append(row_dict)
            wb.close()
        except Exception as exc:
            return [], [f"Malformed or unreadable XLSX workbook: {exc}"]
        return rows_out, errors

    return [], [f"Unsupported tabular format '{ext}'."]


def parse_json_questions(text_or_bytes) -> tuple[list[dict], list[str]]:
    try:
        raw = (
            text_or_bytes.decode("utf-8-sig")
            if isinstance(text_or_bytes, (bytes, bytearray))
            else str(text_or_bytes)
        )
        data = json.loads(raw)
    except Exception as exc:
        return [], [f"Invalid JSON payload: {exc}"]

    if isinstance(data, dict):
        items = data.get("questions") or data.get("items") or []
    elif isinstance(data, list):
        items = data
    else:
        return [], ["JSON must be a list or an object containing a 'questions' list."]

    if not isinstance(items, list):
        return [], ["'questions' field must be an array."]
    if len(items) > MAX_SPREADSHEET_ROWS:
        return items[:MAX_SPREADSHEET_ROWS], [f"JSON truncated to maximum {MAX_SPREADSHEET_ROWS} records."]
    return items, []


def _resolve_category_and_topic(cat_str: str, mod_str: str, topic_str: str, lookups: dict):
    cats_by_key = lookups["cats_by_key"]
    topics_by_key = lookups["topics_by_key"]

    cat = cats_by_key.get(cat_str.lower()) if cat_str else None
    topic = topics_by_key.get(topic_str.lower()) if topic_str else None

    if topic and not cat:
        cat = lookups["cats_by_id"].get(topic.category_id)
    if topic and cat and topic.category_id != cat.id:
        # Try scoped lookup for topics sharing titles across categories cleanly
        scoped = lookups["topics_by_cat_and_key"].get((cat.id, topic_str.lower()))
        if scoped:
            topic = scoped

    return cat, topic


def build_taxonomy_lookups() -> dict:
    cats = AptitudeCategory.query.all()
    topics = AptitudeTopic.query.all()
    mods = AptitudeModule.query.all()
    existing_prompts = {
        normalize_prompt_key(p): qid
        for qid, p in db.session.query(AptitudeQuestion.id, AptitudeQuestion.prompt).all()
    }
    existing_slugs = {
        slug: qid for qid, slug in db.session.query(AptitudeQuestion.id, AptitudeQuestion.slug).all()
    }

    cats_by_key = {}
    cats_by_id = {}
    for c in cats:
        cats_by_id[c.id] = c
        cats_by_key[c.slug.lower()] = c
        cats_by_key[c.name.lower()] = c

    topics_by_key = {}
    topics_by_cat_and_key = {}
    for t in topics:
        topics_by_key[t.slug.lower()] = t
        topics_by_key[t.title.lower()] = t
        topics_by_cat_and_key[(t.category_id, t.slug.lower())] = t
        topics_by_cat_and_key[(t.category_id, t.title.lower())] = t

    return {
        "cats_by_id": cats_by_id,
        "cats_by_key": cats_by_key,
        "topics_by_key": topics_by_key,
        "topics_by_cat_and_key": topics_by_cat_and_key,
        "mods_by_id": {m.id: m for m in mods},
        "topics_list": topics,
        "existing_prompts": existing_prompts,
        "existing_slugs": existing_slugs,
    }


def _resolve_correct_answer(qtype: str, raw_ans: str, options: list[str]):
    """Parse MCQ option key/letter/index/text or numerical float cleanly without guessing."""
    val = (raw_ans or "").strip()
    if val == "":
        return None, None, "Missing correct answer."

    if qtype == "numerical":
        cleaned = re.sub(r"[%,\s$]", "", val)
        if "/" in cleaned and cleaned.count("/") == 1:
            num, den = cleaned.split("/")
            try:
                den_f = float(den)
                if den_f == 0:
                    return None, None, "Division by zero in numerical answer."
                return None, float(num) / den_f, None
            except ValueError:
                return None, None, f"Invalid numerical fraction '{val}'."
        try:
            return None, float(cleaned), None
        except ValueError:
            return None, None, f"Invalid numerical answer '{val}'."

    # MCQ resolution
    if len(options) < 2:
        return None, None, "MCQ must have at least 2 valid options (typically A–D)."

    up = val.upper().rstrip(").")
    letter_map = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4, "F": 5}
    if up in letter_map:
        idx = letter_map[up]
        if idx >= len(options):
            return None, None, f"Correct answer '{up}' points beyond the {len(options)} available options."
        return idx, None, None

    m = re.match(r"^OPTION\s+([A-F])$", up)
    if m:
        idx = letter_map[m.group(1)]
        if idx >= len(options):
            return None, None, f"Correct answer '{val}' exceeds option count."
        return idx, None, None

    if val.isdigit():
        num_i = int(val)
        # Support 0-based JSON exports ONLY when 0, else check range sensibly: 1..len(options) for CSV
        if 0 <= num_i < len(options) and val in ("0",):
            return num_i, None, None
        if 1 <= num_i <= len(options):
            return num_i - 1, None, None
        if 0 <= num_i < len(options):
            return num_i, None, None
        return None, None, f"Option index/number '{val}' out of range for {len(options)} options."

    # Match exact option text case-insensitively
    for idx, opt in enumerate(options):
        if opt.strip().lower() == val.lower():
            return idx, None, None

    return None, None, f"Correct answer '{val}' does not match A–{chr(64 + len(options))} or option text."


def validate_import_batch(
    raw_items: list[dict],
    default_publish: bool = False,
) -> dict:
    """Validate and summarize CSV/JSON/XLSX question records before preview or commit."""
    lookups = build_taxonomy_lookups()
    seen_prompts: set[str] = set()
    items_out = []
    valid_count = 0
    error_count = 0

    for idx, raw in enumerate(raw_items, start=1):
        rec = _extract_row_dict(raw) if "raw_correct_answer" not in raw else raw
        row_errors: list[str] = []
        row_warnings: list[str] = []

        cat, topic = _resolve_category_and_topic(
            rec.get("category", ""), rec.get("module", ""), rec.get("topic", ""), lookups
        )
        if not cat:
            row_errors.append(f"Category '{rec.get('category') or '(blank)'}' does not exist.")
        if not topic:
            row_errors.append(f"Topic '{rec.get('topic') or '(blank)'}' does not exist.")
        elif cat and topic.category_id != cat.id:
            row_errors.append(f"Topic '{topic.title}' does not belong to category '{cat.name}'.")

        qtype = rec.get("question_type") or "mcq"
        if qtype not in ("mcq", "numerical"):
            row_errors.append(f"Invalid question_type '{qtype}' (use 'mcq' or 'numerical').")

        diff = (rec.get("difficulty") or "medium").lower()
        if diff not in ("easy", "medium", "hard"):
            row_errors.append(f"Invalid difficulty '{diff}' (use 'easy', 'medium', or 'hard').")

        prompt = rec.get("prompt") or ""
        if len(prompt) < 6:
            row_errors.append("Question text is missing or too short.")

        corr_idx, num_ans, ans_err = _resolve_correct_answer(
            qtype, rec.get("raw_correct_answer", ""), rec.get("options") or []
        )
        if ans_err:
            row_errors.append(ans_err)

        norm_p = normalize_prompt_key(prompt)
        is_dup = False
        if norm_p:
            if norm_p in lookups["existing_prompts"]:
                row_warnings.append("Duplicate prompt already exists in Question Bank.")
                is_dup = True
            elif norm_p in seen_prompts:
                row_errors.append("Duplicate question prompt repeated inside this upload.")
                is_dup = True
            seen_prompts.add(norm_p)

        if not rec.get("explanation"):
            row_warnings.append("Missing explanation.")
            if default_publish:
                row_errors.append("Cannot publish without an explanation (import as Draft or supply explanation).")

        try:
            marks_val = float(rec["marks"]) if rec.get("marks") not in (None, "") else 1.0
        except (TypeError, ValueError):
            marks_val = 1.0
            row_errors.append("Invalid Marks value.")

        try:
            neg_val = float(rec["negative_marks"]) if rec.get("negative_marks") not in (None, "") else 0.0
        except (TypeError, ValueError):
            neg_val = 0.0
            row_errors.append("Invalid Negative Marks value.")

        try:
            tlim = int(float(rec["time_limit_seconds"])) if rec.get("time_limit_seconds") not in (None, "") else 60
        except (TypeError, ValueError):
            tlim = 60
            row_errors.append("Invalid Time Limit value.")

        is_valid = len(row_errors) == 0
        if is_valid:
            valid_count += 1
        else:
            error_count += 1

        normalized = {
            "question_id": rec.get("question_id") or "",
            "question_number": rec.get("question_number") or str(idx),
            "category_id": cat.id if cat else None,
            "category_name": cat.name if cat else rec.get("category", ""),
            "module_id": topic.module_id if topic else None,
            "topic_id": topic.id if topic else None,
            "topic_title": topic.title if topic else rec.get("topic", ""),
            "subtopic": rec.get("subtopic") or "",
            "difficulty": diff,
            "question_type": qtype,
            "prompt": prompt,
            "options": rec.get("options") if qtype == "mcq" else [],
            "correct_option_index": corr_idx,
            "numerical_answer": num_ans,
            "raw_correct_answer": rec.get("raw_correct_answer", ""),
            "explanation": rec.get("explanation") or "",
            "approach": rec.get("approach") or "",
            "hint": rec.get("hint") or "",
            "shortcut": rec.get("shortcut") or "",
            "wrong_options_note": rec.get("wrong_options_note") or "",
            "marks": marks_val,
            "negative_marks": max(0.0, neg_val),
            "time_limit_seconds": max(10, tlim),
            "tags": rec.get("tags") or [],
            "status": "published" if (default_publish and is_valid) else "draft",
        }

        items_out.append(
            {
                "row_number": idx,
                "valid": is_valid,
                "is_duplicate": is_dup,
                "errors": row_errors,
                "warnings": row_warnings,
                "record": normalized,
            }
        )

    return {
        "total": len(items_out),
        "valid_count": valid_count,
        "error_count": error_count,
        "items": items_out,
    }


# ---------------------------------------------------------------------------
# Part A: Intelligent Multi-Page PDF + OCR Extractor
# ---------------------------------------------------------------------------
def _suggest_topic_classification(text: str, lookups: dict) -> tuple[int | None, int | None]:
    low = (text or "").lower()
    best_topic = None
    best_score = 0
    for t in lookups["topics_list"]:
        title_words = [w for w in re.split(r"[^a-z0-9]+", t.title.lower()) if len(w) >= 4]
        score = sum(2 if w in low else 0 for w in title_words)
        if t.title.lower() in low:
            score += 5
        if score > best_score:
            best_score = score
            best_topic = t
    if best_topic and best_score >= 2:
        return best_topic.category_id, best_topic.id
    return None, None


def _parse_answer_key_lines(text: str) -> dict[str, str]:
    """Extract trailing Answer Key mappings like '1. B  2. A' or 'Q1: C' without inventing."""
    mapping: dict[str, str] = {}
    key_section_match = re.search(r"(?:ANSWER\s+KEY|ANSWERS)\s*[:\-]?\s*(.+)$", text, flags=re.I | re.S)
    if not key_section_match:
        return mapping
    block = key_section_match.group(1)
    for m in re.finditer(r"\b(?:Q\.?\s*)?(\d{1,3})\s*[:\.\)\-]\s*([A-Da-d]|-?\d+(?:\.\d+)?)\b", block):
        mapping[m.group(1)] = m.group(2).upper() if m.group(2).isalpha() else m.group(2)
    return mapping


def _parse_page_question_blocks(page_num: int, text: str, visual_tables: list[dict]) -> list[dict]:
    """Extract numbered questions, options A-D, inline answers, explanations, and hints from page text."""
    # Strip trailing dedicated ANSWER KEY section so it doesn't become a fake question
    cleaned = re.split(r"\n\s*(?:ANSWER\s+KEY)\s*[:\-]?\s*\n", text, flags=re.I)[0]
    lines = [ln.rstrip() for ln in cleaned.splitlines()]

    q_start_re = re.compile(r"^\s*(?:Q\.?|Question)\s*(\d{1,3})\s*[:\.\)\-]?\s*(.+)$|^\s*(\d{1,3})\s*[\.\)]\s+(.+)$", re.I)
    opt_re = re.compile(r"^\s*\(?([A-Da-d])[\)\.\:]\s+(.+)$")

    blocks = []
    current = None

    def flush():
        if current and (current["stem_lines"] or current["options_map"]):
            blocks.append(current)

    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        qm = q_start_re.match(ln)
        if qm:
            # Avoid accidentally matching option labels or decimals like '1.25'
            qnum = qm.group(1) or qm.group(3)
            rest = (qm.group(2) or qm.group(4) or "").strip()
            if rest:
                flush()
                current = {
                    "page_number": page_num,
                    "question_number": str(int(qnum)),
                    "stem_lines": [rest],
                    "options_map": {},
                    "raw_answer": "",
                    "explanation_lines": [],
                    "hint": "",
                    "mode": "stem",
                }
                continue

        if not current:
            continue

        ans_m = re.match(r"^(?:Correct\s+Answer|Answer|Ans)\s*[:\-]\s*(.+)$", s, flags=re.I)
        if ans_m:
            current["raw_answer"] = ans_m.group(1).strip()
            current["mode"] = "meta"
            continue

        exp_m = re.match(r"^(?:Explanation|Solution|Sol)\s*[:\-]\s*(.*)$", s, flags=re.I)
        if exp_m:
            if exp_m.group(1).strip():
                current["explanation_lines"].append(exp_m.group(1).strip())
            current["mode"] = "exp"
            continue

        hint_m = re.match(r"^Hint\s*[:\-]\s*(.+)$", s, flags=re.I)
        if hint_m:
            current["hint"] = hint_m.group(1).strip()
            current["mode"] = "meta"
            continue

        # Check inline multi-options on one line: "(A) 10 (B) 20 (C) 30 (D) 40"
        inline_opts = list(re.finditer(r"(?:^|\s)\(?([A-Da-d])[\)\.]\s+", s))
        if len(inline_opts) >= 2:
            for idx_m, m_opt in enumerate(inline_opts):
                letter = m_opt.group(1).upper()
                start_txt = m_opt.end()
                end_txt = inline_opts[idx_m + 1].start() if idx_m + 1 < len(inline_opts) else len(s)
                current["options_map"][letter] = s[start_txt:end_txt].strip()
            current["mode"] = "opt"
            continue

        om = opt_re.match(s)
        if om:
            current["options_map"][om.group(1).upper()] = om.group(2).strip()
            current["mode"] = "opt"
            continue

        if current["mode"] == "exp":
            current["explanation_lines"].append(s)
        elif current["mode"] == "stem":
            current["stem_lines"].append(s)

    flush()

    if visual_tables and blocks:
        # Attach first table found on the page neatly to the first question referencing table/data
        blocks[0]["visual_spec"] = visual_tables[0]
    return blocks


def extract_questions_from_pdf(raw_bytes: bytes, doc_id: int | None = None) -> dict:
    """Extract questions from multi-page text or scanned PDF using PyMuPDF + OCR fallback."""
    import pymupdf as fitz
    from PIL import Image

    lookups = build_taxonomy_lookups()
    pdf_doc = fitz.open(stream=raw_bytes, filetype="pdf")
    total_pages = len(pdf_doc)
    pages_to_scan = min(total_pages, MAX_PDF_PAGES)

    full_text_chunks = []
    all_blocks = []
    ocr_pages = []
    ocr_warnings = []

    for p_idx in range(pages_to_scan):
        page = pdf_doc[p_idx]
        pnum = p_idx + 1
        text = page.get_text("text") or ""
        images = page.get_images(full=False)

        # Extract detected tables cleanly
        visual_tables = []
        try:
            tabs = page.find_tables()
            for tbl in (tabs.tables if tabs else []):
                extracted = tbl.extract() or []
                if len(extracted) >= 2 and extracted[0]:
                    cols = [sanitize_text(c) or f"Col {i+1}" for i, c in enumerate(extracted[0])]
                    rows = [[sanitize_text(c) for c in r] for r in extracted[1:]]
                    visual_tables.append(
                        {
                            "type": "table",
                            "title": f"Extracted Table (Page {pnum})",
                            "columns": cols,
                            "rows": rows,
                        }
                    )
        except Exception:
            pass

        used_ocr = False
        if len(text.strip()) < 35 and images:
            pix = page.get_pixmap(dpi=200)
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            ocr_text, ok, ocr_err = _run_ocr_on_pil_image(img)
            if ok and ocr_text.strip():
                text = ocr_text
                used_ocr = True
                ocr_pages.append(pnum)
            elif ocr_err:
                ocr_warnings.append(f"Page {pnum} appears scanned/image-based: {ocr_err}")

        full_text_chunks.append(text)
        page_blocks = _parse_page_question_blocks(pnum, text, visual_tables)
        for blk in page_blocks:
            blk["ocr_used"] = used_ocr
            blk["has_images"] = bool(images)
        all_blocks.extend(page_blocks)

    combined_text = "\n".join(full_text_chunks)
    key_map = _parse_answer_key_lines(combined_text)

    extracted_items = []
    seen_prompts = set()
    for blk in all_blocks:
        prompt = sanitize_text(" ".join(blk["stem_lines"]))
        opts = [sanitize_text(blk["options_map"][ch]) for ch in ("A", "B", "C", "D") if ch in blk["options_map"]]
        qtype = "mcq" if len(opts) >= 2 else "numerical"

        raw_ans = blk.get("raw_answer") or key_map.get(blk["question_number"], "")
        if qtype == "mcq" and raw_ans:
            # Clean answers like "(B) 20%" -> "B"
            m_clean = re.match(r"^\(?([A-Da-d])\)?(?:\s|$|\.)", raw_ans.strip())
            if m_clean:
                raw_ans = m_clean.group(1).upper()

        corr_idx, num_ans, ans_err = _resolve_correct_answer(qtype, raw_ans, opts)
        expl = sanitize_text(" ".join(blk.get("explanation_lines") or []))
        cat_id, top_id = _suggest_topic_classification(prompt, lookups)

        warnings = []
        if blk.get("ocr_used"):
            warnings.append("Extracted via OCR — verify mathematical symbols and numbers.")
        if blk.get("has_images") and not blk.get("visual_spec"):
            warnings.append("Source page contained diagram/image(s) — verify visually against page.")
        if qtype == "mcq" and len(opts) < 4:
            warnings.append(f"Extracted {len(opts)} option(s); review A–D.")
        if ans_err:
            warnings.append(ans_err)
        if not expl:
            warnings.append("Missing explanation — recommended before publishing.")

        norm_p = normalize_prompt_key(prompt)
        is_dup = False
        if norm_p in lookups["existing_prompts"] or norm_p in seen_prompts:
            warnings.append("Possible duplicate question.")
            is_dup = True
        if norm_p:
            seen_prompts.add(norm_p)

        extracted_items.append(
            {
                "question_number": blk["question_number"],
                "source_document_id": doc_id,
                "source_page_number": blk["page_number"],
                "ocr_used": blk.get("ocr_used", False),
                "category_id": cat_id,
                "topic_id": top_id,
                "difficulty": "medium",
                "question_type": qtype,
                "prompt": prompt,
                "options": opts,
                "correct_option_index": corr_idx,
                "numerical_answer": num_ans,
                "raw_correct_answer": raw_ans,
                "explanation": expl,
                "hint": sanitize_text(blk.get("hint", "")),
                "visual_spec": blk.get("visual_spec"),
                "is_duplicate": is_dup,
                "warnings": warnings,
                "valid_for_publish": bool(prompt and not ans_err and cat_id and top_id and expl),
            }
        )

    pdf_doc.close()
    return {
        "page_count": total_pages,
        "pages_scanned": pages_to_scan,
        "ocr_capabilities": get_ocr_capabilities(),
        "ocr_pages": ocr_pages,
        "global_warnings": ocr_warnings
        + ([f"PDF truncated to first {MAX_PDF_PAGES} pages."] if total_pages > MAX_PDF_PAGES else []),
        "extracted_count": len(extracted_items),
        "items": extracted_items,
    }


# ---------------------------------------------------------------------------
# Part B: Document & Spreadsheet Mock Test Paper + Answer Key Matcher
# ---------------------------------------------------------------------------
def parse_mock_document_bundle(
    paper_bytes: bytes,
    paper_ext: str,
    paper_doc_id: int | None = None,
    key_bytes: bytes | None = None,
    key_ext: str | None = None,
    expl_bytes: bytes | None = None,
    expl_ext: str | None = None,
) -> dict:
    """Parse question paper (PDF/CSV/XLSX) + optional separate key/explanation sheets cleanly."""
    lookups = build_taxonomy_lookups()
    paper_items: list[dict] = []
    global_errors: list[str] = []
    global_warnings: list[str] = []

    if paper_ext == ".pdf":
        pdf_res = extract_questions_from_pdf(paper_bytes, doc_id=paper_doc_id)
        global_warnings.extend(pdf_res.get("global_warnings") or [])
        for idx, it in enumerate(pdf_res["items"], start=1):
            paper_items.append(
                {
                    "row_number": idx,
                    "question_id": f"Q-{it['question_number']}",
                    "question_number": str(it["question_number"]),
                    "category": lookups["cats_by_id"][it["category_id"]].name
                    if it.get("category_id") in lookups["cats_by_id"]
                    else "",
                    "topic": next((t.title for t in lookups["topics_list"] if t.id == it.get("topic_id")), ""),
                    "difficulty": it.get("difficulty") or "medium",
                    "question_type": it.get("question_type") or "mcq",
                    "prompt": it.get("prompt") or "",
                    "options": it.get("options") or [],
                    "raw_correct_answer": it.get("raw_correct_answer") or "",
                    "explanation": it.get("explanation") or "",
                    "hint": it.get("hint") or "",
                    "marks": 1.0,
                    "negative_marks": 0.0,
                    "time_limit_seconds": 60,
                    "source_page_number": it.get("source_page_number"),
                    "source_document_id": paper_doc_id,
                }
            )
    else:
        raw_rows, parse_errs = parse_spreadsheet_bytes(paper_bytes, paper_ext)
        global_errors.extend(parse_errs)
        for idx, rr in enumerate(raw_rows, start=1):
            rec = _extract_row_dict(rr)
            if not rec.get("question_number"):
                rec["question_number"] = str(idx)
            rec["row_number"] = idx
            rec["source_document_id"] = paper_doc_id
            paper_items.append(rec)

    # Separate Answer Key mapping (ID-first, then Question Number fallback)
    key_by_id: dict[str, dict] = {}
    key_by_num: dict[str, dict] = {}
    dup_key_ids: list[str] = []
    dup_key_nums: list[str] = []

    if key_bytes and key_ext:
        key_rows, k_errs = parse_spreadsheet_bytes(key_bytes, key_ext)
        global_errors.extend(k_errs)
        for kidx, kr in enumerate(key_rows, start=1):
            knorm = {_norm_col(k): sanitize_text(v) for k, v in kr.items() if k}
            qid = knorm.get("question_id") or knorm.get("qid") or knorm.get("id") or ""
            qnum = knorm.get("question_number") or knorm.get("q_no") or knorm.get("number") or ""
            ans = (
                knorm.get("correct_answer")
                or knorm.get("answer")
                or knorm.get("key")
                or ""
            )
            expl_k = knorm.get("explanation") or knorm.get("solution") or ""
            entry = {"qid": qid, "qnum": qnum, "answer": ans, "explanation": expl_k, "used": False}
            if qid:
                k_id = qid.lower()
                if k_id in key_by_id:
                    dup_key_ids.append(qid)
                else:
                    key_by_id[k_id] = entry
            if qnum:
                if qnum in key_by_num:
                    dup_key_nums.append(qnum)
                else:
                    key_by_num[qnum] = entry

    expl_by_id: dict[str, str] = {}
    expl_by_num: dict[str, str] = {}
    if expl_bytes and expl_ext:
        ex_rows, e_errs = parse_spreadsheet_bytes(expl_bytes, expl_ext)
        global_errors.extend(e_errs)
        for er in ex_rows:
            enorm = {_norm_col(k): sanitize_text(v) for k, v in er.items() if k}
            qid = enorm.get("question_id") or enorm.get("qid") or enorm.get("id") or ""
            qnum = enorm.get("question_number") or enorm.get("q_no") or enorm.get("number") or ""
            txt = enorm.get("explanation") or enorm.get("solution") or ""
            if qid and txt:
                expl_by_id[qid.lower()] = txt
            if qnum and txt:
                expl_by_num[qnum] = txt

    if dup_key_ids:
        global_errors.append(f"Duplicate Question IDs in answer key: {', '.join(set(dup_key_ids))}")
    if dup_key_nums:
        global_errors.append(f"Duplicate Question Numbers in answer key: {', '.join(set(dup_key_nums))}")

    # Track paper duplicates and attach matched answers & explanations cleanly
    seen_paper_qids: set[str] = set()
    seen_paper_nums: set[str] = set()
    seen_prompts: set[str] = set()

    matched_answers_count = 0
    missing_answers_count = 0
    duplicate_questions_count = 0
    invalid_questions_count = 0
    unmatched_key_entries: list[str] = []

    final_items = []
    for rec in paper_items:
        item_errors: list[str] = []
        item_warnings: list[str] = []

        qid = rec.get("question_id") or ""
        qnum = rec.get("question_number") or ""

        if qid:
            if qid.lower() in seen_paper_qids:
                item_errors.append(f"Duplicate Question ID '{qid}' in question paper.")
                duplicate_questions_count += 1
            seen_paper_qids.add(qid.lower())
        if qnum:
            if qnum in seen_paper_nums:
                item_errors.append(f"Duplicate Question Number '{qnum}' in question paper.")
                duplicate_questions_count += 1
            seen_paper_nums.add(qnum)

        norm_p = normalize_prompt_key(rec.get("prompt", ""))
        if not norm_p:
            item_errors.append("Missing question text.")
        elif norm_p in seen_prompts:
            item_warnings.append("Duplicate question text inside upload.")
        seen_prompts.add(norm_p)

        # Answer key resolution: NEVER silently guess if duplicate key conflicts
        ans_raw = rec.get("raw_correct_answer") or ""
        match_source = "inline" if ans_raw else "none"
        if key_bytes and key_ext:
            k_entry = None
            if qid and qid.lower() in key_by_id:
                k_entry = key_by_id[qid.lower()]
                match_source = "question_id"
            elif qnum and qnum in key_by_num:
                # Reject ambiguous number fallback when key specified a different non-empty qid
                cand = key_by_num[qnum]
                if not (qid and cand["qid"] and qid.lower() != cand["qid"].lower()):
                    k_entry = cand
                    match_source = "question_number"
                else:
                    item_errors.append(
                        f"Question Number {qnum} mismatch between paper ID '{qid}' and key ID '{cand['qid']}'."
                    )

            if k_entry:
                k_entry["used"] = True
                if k_entry["answer"]:
                    ans_raw = k_entry["answer"]
                if k_entry["explanation"] and not rec.get("explanation"):
                    rec["explanation"] = k_entry["explanation"]

        # Optional explanations mapping
        if qid and qid.lower() in expl_by_id and not rec.get("explanation"):
            rec["explanation"] = expl_by_id[qid.lower()]
        elif qnum and qnum in expl_by_num and not rec.get("explanation"):
            rec["explanation"] = expl_by_num[qnum]

        qtype = rec.get("question_type") or "mcq"
        opts = rec.get("options") or []
        corr_idx, num_ans, ans_err = _resolve_correct_answer(qtype, ans_raw, opts)

        if not ans_raw:
            missing_answers_count += 1
            item_errors.append("Missing correct answer mapping.")
        elif ans_err:
            item_errors.append(ans_err)
        else:
            matched_answers_count += 1

        if not rec.get("explanation"):
            item_warnings.append("No explanation supplied.")

        cat, topic = _resolve_category_and_topic(
            rec.get("category", ""), rec.get("module", ""), rec.get("topic", ""), lookups
        )
        if not topic and rec.get("prompt"):
            s_cat, s_top = _suggest_topic_classification(rec["prompt"], lookups)
            cat = cat or lookups["cats_by_id"].get(s_cat)
            topic = topic or next((t for t in lookups["topics_list"] if t.id == s_top), None)

        if len(item_errors) > 0:
            invalid_questions_count += 1

        final_items.append(
            {
                "row_number": rec.get("row_number"),
                "question_id": qid,
                "question_number": qnum,
                "match_source": match_source,
                "category_id": cat.id if cat else None,
                "category_name": cat.name if cat else (rec.get("category") or "Unassigned"),
                "topic_id": topic.id if topic else None,
                "topic_title": topic.title if topic else (rec.get("topic") or "Unassigned"),
                "difficulty": rec.get("difficulty") if rec.get("difficulty") in ("easy", "medium", "hard") else "medium",
                "question_type": qtype,
                "prompt": rec.get("prompt") or "",
                "options": opts,
                "raw_correct_answer": ans_raw,
                "correct_option_index": corr_idx,
                "numerical_answer": num_ans,
                "explanation": rec.get("explanation") or "",
                "hint": rec.get("hint") or "",
                "marks": float(rec.get("marks") or 1.0),
                "negative_marks": float(rec.get("negative_marks") or 0.0),
                "time_limit_seconds": int(float(rec.get("time_limit_seconds") or 60)),
                "source_page_number": rec.get("source_page_number"),
                "valid": len(item_errors) == 0,
                "errors": item_errors,
                "warnings": item_warnings,
            }
        )

    # Identify unused answer key rows cleanly
    for entry in list(key_by_id.values()) + list(key_by_num.values()):
        if not entry["used"]:
            tag = entry["qid"] or f"Q#{entry['qnum']}"
            if tag and tag not in unmatched_key_entries:
                unmatched_key_entries.append(tag)
    if unmatched_key_entries:
        global_errors.append(
            f"Unmatched Answer Key entries with no matching question in paper: {', '.join(unmatched_key_entries[:15])}"
        )

    return {
        "summary": {
            "total_extracted": len(final_items),
            "matched_answers": matched_answers_count,
            "missing_answers": missing_answers_count,
            "duplicate_questions": duplicate_questions_count,
            "invalid_questions": invalid_questions_count,
            "unmatched_answer_keys": len(unmatched_key_entries),
            "has_blocking_errors": bool(global_errors or invalid_questions_count > 0 or missing_answers_count > 0),
        },
        "global_errors": global_errors,
        "global_warnings": global_warnings,
        "items": final_items,
    }
