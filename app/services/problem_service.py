import csv
import io
import json
import re

from app.extensions import db
from app.models.language import Language
from app.models.problem import (
    HiddenTestCase,
    Problem,
    ProblemCategory,
    ProblemTag,
    PublicTestCase,
    ReferenceSolution,
)

DEFAULT_DIFFICULTY_XP = {"easy": 10, "medium": 20, "hard": 30}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return s or "item"


def ensure_unique_problem_slug(base_slug: str, exclude_id: int | None = None) -> str:
    slug = slugify(base_slug)
    candidate = slug
    counter = 2
    while True:
        q = Problem.query.filter_by(slug=candidate)
        if exclude_id is not None:
            q = q.filter(Problem.id != exclude_id)
        if not q.first():
            return candidate
        candidate = f"{slug}-{counter}"
        counter += 1


def upsert_tags(tag_names: list[str]) -> list[ProblemTag]:
    tags = []
    seen = set()
    for raw in tag_names or []:
        name = str(raw).strip()
        if not name:
            continue
        t_slug = slugify(name)
        if t_slug in seen:
            continue
        seen.add(t_slug)
        tag = ProblemTag.query.filter_by(slug=t_slug).first()
        if not tag:
            tag = ProblemTag(slug=t_slug, name=name[:64])
            db.session.add(tag)
            db.session.flush()
        tags.append(tag)
    return tags


def save_problem_from_payload(data: dict, author_id: int | None = None, existing: Problem | None = None) -> Problem:
    title = (data.get("title") or "").strip()
    if not title:
        raise ValueError("Problem title is required.")

    raw_slug = (data.get("slug") or title).strip()
    slug = ensure_unique_problem_slug(raw_slug, exclude_id=existing.id if existing else None)

    difficulty = (data.get("difficulty") or "easy").strip().lower()
    if difficulty not in ("easy", "medium", "hard"):
        raise ValueError("Difficulty must be 'easy', 'medium', or 'hard'.")

    status = (data.get("status") or "draft").strip().lower()
    if status not in ("draft", "published", "archived"):
        raise ValueError("Status must be 'draft', 'published', or 'archived'.")

    # Resolve category
    category = None
    if data.get("category_id"):
        category = db.session.get(ProblemCategory, int(data["category_id"]))
    elif data.get("category"):
        cat_name = str(data["category"]).strip()
        cat_slug = slugify(cat_name)
        category = ProblemCategory.query.filter(
            (ProblemCategory.slug == cat_slug) | (ProblemCategory.name == cat_name)
        ).first()
        if not category and cat_name:
            category = ProblemCategory(slug=cat_slug, name=cat_name[:80], sort_order=99)
            db.session.add(category)
            db.session.flush()
    if not category:
        raise ValueError("A valid problem category is required.")

    # Resolve language
    language = None
    if data.get("language_id"):
        language = db.session.get(Language, int(data["language_id"]))
    elif data.get("language"):
        lang_slug = slugify(str(data["language"]))
        language = Language.query.filter_by(slug=lang_slug).first()
    if not language:
        language = Language.query.filter_by(slug="python").first()
    if not language:
        raise ValueError("A valid programming language is required.")

    xp_reward = int(data.get("xp_reward") or DEFAULT_DIFFICULTY_XP[difficulty])
    time_limit = float(data.get("time_limit") or 2.0)
    memory_limit_kb = int(data.get("memory_limit_kb") or 131072)

    hints = data.get("hints") or []
    if isinstance(hints, str):
        hints = [h.strip() for h in hints.split("\n") if h.strip()]

    problem = existing or Problem(author_id=author_id)
    problem.title = title[:160]
    problem.slug = slug[:160]
    problem.category_id = category.id
    problem.language_id = language.id
    problem.difficulty = difficulty
    problem.xp_reward = max(0, xp_reward)
    problem.status = status
    problem.case_study = (data.get("case_study") or "").strip()
    problem.description = (data.get("description") or "").strip()
    problem.input_format = (data.get("input_format") or "").strip()
    problem.output_format = (data.get("output_format") or "").strip()
    problem.constraints = (data.get("constraints") or "").strip()
    problem.sample_input = data.get("sample_input") if data.get("sample_input") is not None else ""
    problem.sample_output = data.get("sample_output") if data.get("sample_output") is not None else ""
    problem.explanation = (data.get("explanation") or "").strip()
    problem.hints_json = [str(h).strip() for h in hints if str(h).strip()]
    problem.starter_code = data.get("starter_code") or language.starter_template
    problem.time_limit = max(0.5, min(time_limit, 10.0))
    problem.memory_limit_kb = max(32768, min(memory_limit_kb, 262144))

    if not problem.description:
        raise ValueError("Problem description is required.")

    raw_tags = data.get("tags") or []
    if isinstance(raw_tags, str):
        raw_tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
    problem.tags = upsert_tags(raw_tags)

    if not existing:
        db.session.add(problem)
    db.session.flush()

    # Replace test cases if provided
    if "public_test_cases" in data:
        problem.public_test_cases.clear()
        db.session.flush()
        for idx, tc in enumerate(data.get("public_test_cases") or [], start=1):
            exp = tc.get("expected_output")
            if exp is None or str(exp) == "":
                continue
            problem.public_test_cases.append(
                PublicTestCase(
                    input_data=str(tc.get("input_data", "")),
                    expected_output=str(exp),
                    explanation=str(tc.get("explanation", "")),
                    sort_order=int(tc.get("sort_order") or idx),
                    time_limit=float(tc["time_limit"]) if tc.get("time_limit") else None,
                    memory_limit_kb=int(tc["memory_limit_kb"]) if tc.get("memory_limit_kb") else None,
                )
            )

    if "hidden_test_cases" in data:
        problem.hidden_test_cases.clear()
        db.session.flush()
        for idx, tc in enumerate(data.get("hidden_test_cases") or [], start=1):
            exp = tc.get("expected_output")
            if exp is None or str(exp) == "":
                continue
            problem.hidden_test_cases.append(
                HiddenTestCase(
                    input_data=str(tc.get("input_data", "")),
                    expected_output=str(exp),
                    weight=int(tc.get("weight") or 1),
                    sort_order=int(tc.get("sort_order") or idx),
                    time_limit=float(tc["time_limit"]) if tc.get("time_limit") else None,
                    memory_limit_kb=int(tc["memory_limit_kb"]) if tc.get("memory_limit_kb") else None,
                )
            )

    # Save reference solution(s)
    ref_code = data.get("reference_solution_code")
    ref_expl = data.get("reference_solution_explanation") or ""
    if ref_code is not None and str(ref_code).strip():
        ref_lang = language
        if data.get("reference_solution_language"):
            found = Language.query.filter_by(slug=slugify(data["reference_solution_language"])).first()
            if found:
                ref_lang = found
        existing_ref = ReferenceSolution.query.filter_by(
            problem_id=problem.id,
            language_id=ref_lang.id,
        ).first()
        if existing_ref:
            existing_ref.code = str(ref_code)
            existing_ref.explanation = ref_expl
        else:
            db.session.add(
                ReferenceSolution(
                    problem_id=problem.id,
                    language_id=ref_lang.id,
                    code=str(ref_code),
                    explanation=ref_expl,
                )
            )
    elif isinstance(data.get("reference_solutions"), list):
        for rs in data["reference_solutions"]:
            code_val = rs.get("code") or ""
            if not code_val.strip():
                continue
            ref_lang = Language.query.filter_by(slug=slugify(rs.get("language") or language.slug)).first() or language
            existing_ref = ReferenceSolution.query.filter_by(
                problem_id=problem.id,
                language_id=ref_lang.id,
            ).first()
            if existing_ref:
                existing_ref.code = code_val
                existing_ref.explanation = rs.get("explanation") or ""
            else:
                db.session.add(
                    ReferenceSolution(
                        problem_id=problem.id,
                        language_id=ref_lang.id,
                        code=code_val,
                        explanation=rs.get("explanation") or "",
                    )
                )

    db.session.commit()
    return problem


def parse_bulk_import(fmt: str, raw_content: str) -> list[dict]:
    fmt = (fmt or "").strip().lower()
    if fmt == "json":
        parsed = json.loads(raw_content)
        if isinstance(parsed, dict) and isinstance(parsed.get("problems"), list):
            return parsed["problems"]
        if isinstance(parsed, list):
            return parsed
        raise ValueError("JSON import must be a list of problem objects or {'problems': [...]}.")

    if fmt == "csv":
        reader = csv.DictReader(io.StringIO(raw_content))
        items = []
        for row in reader:
            pub_cases = []
            hid_cases = []
            if row.get("sample_output"):
                pub_cases.append(
                    {
                        "input_data": row.get("sample_input", ""),
                        "expected_output": row.get("sample_output", ""),
                        "explanation": row.get("explanation", ""),
                    }
                )
            if row.get("public_test_cases_json"):
                pub_cases = json.loads(row["public_test_cases_json"])
            if row.get("hidden_test_cases_json"):
                hid_cases = json.loads(row["hidden_test_cases_json"])
            elif row.get("hidden_input") is not None and row.get("hidden_output"):
                hid_cases.append(
                    {
                        "input_data": row.get("hidden_input", ""),
                        "expected_output": row.get("hidden_output", ""),
                    }
                )

            items.append(
                {
                    "title": row.get("title", ""),
                    "slug": row.get("slug", ""),
                    "category": row.get("category", "Number Problems"),
                    "language": row.get("language", "python"),
                    "difficulty": row.get("difficulty", "easy"),
                    "xp_reward": row.get("xp_reward") or None,
                    "status": row.get("status", "draft"),
                    "tags": [t.strip() for t in (row.get("tags") or "").split(",") if t.strip()],
                    "case_study": row.get("case_study", ""),
                    "description": row.get("description", ""),
                    "input_format": row.get("input_format", ""),
                    "output_format": row.get("output_format", ""),
                    "constraints": row.get("constraints", ""),
                    "sample_input": row.get("sample_input", ""),
                    "sample_output": row.get("sample_output", ""),
                    "explanation": row.get("explanation", ""),
                    "hints": [h.strip() for h in (row.get("hints") or "").split("|") if h.strip()],
                    "starter_code": row.get("starter_code", ""),
                    "time_limit": row.get("time_limit") or 2.0,
                    "memory_limit_kb": row.get("memory_limit_kb") or 131072,
                    "public_test_cases": pub_cases,
                    "hidden_test_cases": hid_cases,
                    "reference_solution_code": row.get("reference_solution_code", ""),
                }
            )
        return items

    raise ValueError("Unsupported import format. Use 'json' or 'csv'.")


def validate_bulk_records(records: list[dict]) -> dict:
    existing_slugs = {p.slug for p in Problem.query.with_entities(Problem.slug).all()}
    known_langs = {l.slug for l in Language.query.all()}
    batch_slugs = set()

    preview_items = []
    valid_count = 0
    error_count = 0

    for idx, rec in enumerate(records, start=1):
        errors = []
        warnings = []

        title = str(rec.get("title") or "").strip()
        if not title:
            errors.append("Missing required field: title")

        raw_slug = str(rec.get("slug") or title or f"problem-{idx}").strip()
        slug = slugify(raw_slug)
        if slug in existing_slugs:
            warnings.append(f"Slug '{slug}' already exists in database; a unique suffix will be applied.")
        if slug in batch_slugs:
            errors.append(f"Duplicate slug '{slug}' inside import file.")
        batch_slugs.add(slug)

        desc = str(rec.get("description") or "").strip()
        if not desc:
            errors.append("Missing required field: description")

        difficulty = str(rec.get("difficulty") or "easy").strip().lower()
        if difficulty not in ("easy", "medium", "hard"):
            errors.append(f"Invalid difficulty '{difficulty}' (expected easy, medium, hard)")

        status = str(rec.get("status") or "draft").strip().lower()
        if status not in ("draft", "published", "archived"):
            errors.append(f"Invalid status '{status}' (expected draft, published, archived)")

        lang = slugify(str(rec.get("language") or "python"))
        if lang not in known_langs:
            errors.append(f"Unknown language '{lang}'")

        cat = str(rec.get("category") or "").strip()
        if not cat:
            errors.append("Missing required field: category")

        pub_cases = rec.get("public_test_cases") or []
        hid_cases = rec.get("hidden_test_cases") or []

        if not isinstance(pub_cases, list) or len(pub_cases) == 0:
            errors.append("At least 1 public test case is required.")
        else:
            for c_i, tc in enumerate(pub_cases, start=1):
                if not isinstance(tc, dict) or tc.get("expected_output") in (None, ""):
                    errors.append(f"Public test case #{c_i} is missing expected_output.")

        if not isinstance(hid_cases, list) or len(hid_cases) == 0:
            errors.append("At least 1 hidden test case is required.")
        else:
            for c_i, tc in enumerate(hid_cases, start=1):
                if not isinstance(tc, dict) or tc.get("expected_output") in (None, ""):
                    errors.append(f"Hidden test case #{c_i} is missing expected_output.")

        if not str(rec.get("reference_solution_code") or "").strip() and not rec.get("reference_solutions"):
            warnings.append("No reference solution provided.")

        is_valid = len(errors) == 0
        if is_valid:
            valid_count += 1
        else:
            error_count += 1

        preview_items.append(
            {
                "index": idx,
                "title": title or "(Untitled)",
                "slug": slug,
                "category": cat,
                "language": lang,
                "difficulty": difficulty,
                "status": status,
                "public_cases_count": len(pub_cases) if isinstance(pub_cases, list) else 0,
                "hidden_cases_count": len(hid_cases) if isinstance(hid_cases, list) else 0,
                "valid": is_valid,
                "errors": errors,
                "warnings": warnings,
                "record": rec,
            }
        )

    return {
        "total": len(records),
        "valid_count": valid_count,
        "error_count": error_count,
        "items": preview_items,
    }


def commit_import_records(records: list[dict], author_id: int | None = None) -> dict:
    validation = validate_bulk_records(records)
    imported = []
    skipped = []
    for item in validation["items"]:
        if not item["valid"]:
            skipped.append({"index": item["index"], "title": item["title"], "errors": item["errors"]})
            continue
        prob = save_problem_from_payload(item["record"], author_id=author_id)
        imported.append({"id": prob.id, "title": prob.title, "slug": prob.slug, "status": prob.status})
    return {"imported_count": len(imported), "skipped_count": len(skipped), "imported": imported, "skipped": skipped}


def export_problems_json(problem_ids: list[int] | None = None) -> list[dict]:
    q = Problem.query.order_by(Problem.id)
    if problem_ids:
        q = q.filter(Problem.id.in_(problem_ids))
    problems = q.all()
    exported = []
    for p in problems:
        exported.append(
            {
                "title": p.title,
                "slug": p.slug,
                "category": p.category.name if p.category else "Number Problems",
                "language": p.language.slug if p.language else "python",
                "difficulty": p.difficulty,
                "xp_reward": p.xp_reward,
                "status": p.status,
                "tags": [t.name for t in p.tags],
                "case_study": p.case_study,
                "description": p.description,
                "input_format": p.input_format,
                "output_format": p.output_format,
                "constraints": p.constraints,
                "sample_input": p.sample_input,
                "sample_output": p.sample_output,
                "explanation": p.explanation,
                "hints": p.hints_json or [],
                "starter_code": p.starter_code,
                "time_limit": p.time_limit,
                "memory_limit_kb": p.memory_limit_kb,
                "public_test_cases": [tc.to_dict() for tc in p.public_test_cases],
                "hidden_test_cases": [tc.to_dict() for tc in p.hidden_test_cases],
                "reference_solutions": [rs.to_dict() for rs in p.reference_solutions],
            }
        )
    return exported


def get_json_template() -> str:
    sample = {
        "problems": [
            {
                "title": "Sum of Two Numbers",
                "slug": "sum-of-two-numbers",
                "category": "Variables and Data Types",
                "language": "python",
                "difficulty": "easy",
                "xp_reward": 10,
                "status": "draft",
                "tags": ["math", "basics"],
                "case_study": "A billing terminal reads two line-item prices and outputs their total.",
                "description": "Given two integers A and B, print their sum A + B.",
                "input_format": "Two space-separated integers A and B.",
                "output_format": "A single integer representing A + B.",
                "constraints": "-10^9 <= A, B <= 10^9",
                "sample_input": "4 7",
                "sample_output": "11",
                "explanation": "4 + 7 equals 11.",
                "hints": ["Use input().split() and map(int, ...)."],
                "starter_code": "a, b = map(int, input().split())\nprint(a + b)\n",
                "time_limit": 2.0,
                "memory_limit_kb": 131072,
                "public_test_cases": [
                    {"input_data": "4 7", "expected_output": "11", "explanation": "Basic positive addition"}
                ],
                "hidden_test_cases": [
                    {"input_data": "-5 12", "expected_output": "7"},
                    {"input_data": "0 0", "expected_output": "0"},
                ],
                "reference_solution_code": "a, b = map(int, input().split())\nprint(a + b)\n",
            }
        ]
    }
    return json.dumps(sample, indent=2)


def get_csv_template() -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "title",
            "slug",
            "category",
            "language",
            "difficulty",
            "xp_reward",
            "status",
            "tags",
            "case_study",
            "description",
            "input_format",
            "output_format",
            "constraints",
            "sample_input",
            "sample_output",
            "explanation",
            "hints",
            "hidden_input",
            "hidden_output",
            "reference_solution_code",
        ]
    )
    writer.writerow(
        [
            "Multiply Two Numbers",
            "multiply-two-numbers",
            "Operators",
            "python",
            "easy",
            "10",
            "draft",
            "math,operators",
            "Calculate item total given unit price and quantity.",
            "Read two integers and print their product.",
            "Two space-separated integers.",
            "Single integer product.",
            "-10^6 <= a, b <= 10^6",
            "6 7",
            "42",
            "6 * 7 = 42",
            "Use int() after split()",
            "12 10",
            "120",
            "a, b = map(int, input().split())\nprint(a * b)",
        ]
    )
    return buf.getvalue()
