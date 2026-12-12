import re


def slugify_topic(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or "topic"


def ex(title: str, question: str, solution_steps: str, answer: str) -> dict:
    return {
        "title": title,
        "question": question,
        "solution_steps": solution_steps,
        "answer": answer,
    }


def mistake(err: str, fix: str) -> dict:
    return {"mistake": err, "fix": fix}


def mcq(
    difficulty: str,
    prompt: str,
    options: list[str],
    correct_index: int,
    explanation: str,
    approach: str = "",
    shortcut: str = "",
    wrong_options_note: str = "",
    hint: str = "",
    visual_spec: dict | None = None,
) -> dict:
    assert len(options) == 4, f"MCQ must have exactly 4 options: {prompt}"
    assert 0 <= correct_index <= 3, f"Invalid correct_index {correct_index}: {prompt}"
    assert len(set(options)) == 4, f"Duplicate options found in MCQ: {prompt}"
    return {
        "question_type": "mcq",
        "difficulty": difficulty,
        "prompt": prompt,
        "visual_spec": visual_spec,
        "options": options,
        "correct_option_index": correct_index,
        "numerical_answer": None,
        "numerical_tolerance": 0.01,
        "hint": hint,
        "explanation": explanation,
        "approach": approach or explanation,
        "shortcut": shortcut,
        "wrong_options_note": wrong_options_note,
    }


def num(
    difficulty: str,
    prompt: str,
    answer: float | int,
    explanation: str,
    approach: str = "",
    shortcut: str = "",
    wrong_options_note: str = "",
    hint: str = "",
    tolerance: float = 0.01,
    visual_spec: dict | None = None,
) -> dict:
    return {
        "question_type": "numerical",
        "difficulty": difficulty,
        "prompt": prompt,
        "visual_spec": visual_spec,
        "options": [],
        "correct_option_index": None,
        "numerical_answer": float(answer),
        "numerical_tolerance": tolerance,
        "hint": hint,
        "explanation": explanation,
        "approach": approach or explanation,
        "shortcut": shortcut,
        "wrong_options_note": wrong_options_note,
    }


def topic(
    module_code: str,
    topic_number: int,
    title: str,
    slug: str,
    summary: str,
    priority_level: str,
    prerequisites: list[str],
    definition: str,
    formulas_rules: list[str],
    step_by_step_method: str,
    shortcuts: list[str],
    solved_examples: list[dict],
    common_mistakes: list[dict],
    exam_tips: list[str],
    questions: list[dict],
) -> dict:
    return {
        "module_code": module_code,
        "topic_number": topic_number,
        "title": title,
        "slug": slug,
        "summary": summary,
        "priority_level": priority_level,
        "prerequisites": prerequisites,
        "definition": definition,
        "formulas_rules": formulas_rules,
        "step_by_step_method": step_by_step_method,
        "shortcuts": shortcuts,
        "solved_examples": solved_examples,
        "common_mistakes": common_mistakes,
        "exam_tips": exam_tips,
        "questions": questions,
    }
