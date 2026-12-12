"""Idempotent seeder for Codexing Aptitude Arena (3 Categories, 15 Modules, 112 Topics, 560+ Questions)."""

from datetime import date
import hashlib

from app.extensions import db
from app.models.aptitude import (
    AptitudeCategory,
    AptitudeDailyChallenge,
    AptitudeModule,
    AptitudeQuestion,
    AptitudeTopic,
)
from app.seeds.aptitude.seed_logical_1 import LOGICAL_TOPICS_1
from app.seeds.aptitude.seed_logical_2 import LOGICAL_TOPICS_2
from app.seeds.aptitude.seed_quant_1 import QUANT_TOPICS_1
from app.seeds.aptitude.seed_quant_2 import QUANT_TOPICS_2
from app.seeds.aptitude.seed_verbal_1 import VERBAL_TOPICS_1
from app.seeds.aptitude.seed_verbal_2 import VERBAL_TOPICS_2


DIFFICULTY_XP = {
    "easy": 2,
    "medium": 4,
    "hard": 6,
}

CATEGORY_SPECS = [
    {
        "slug": "quantitative-aptitude",
        "name": "Quantitative Aptitude",
        "subtitle": "Number Systems, Arithmetic, Algebra, Geometry, Modern Math & Data Interpretation",
        "description": (
            "Master quantitative problem-solving from core arithmetic and algebra through "
            "combinatorics, coordinate geometry, and multi-chart data interpretation."
        ),
        "icon_name": "calculator",
        "sort_order": 1,
        "modules": [
            ("A", "Number System and Basic Mathematics", "Divisibility, LCM/HCF, remainders, cyclicity, surds, indices, and fractions."),
            ("B", "Arithmetic", "Percentages, profit & loss, SI/CI, ratios, mixtures, averages, and partnerships."),
            ("C", "Time and Work", "Work efficiency rates, wages, and pipes & cisterns."),
            ("D", "Speed, Distance and Time", "Relative speed, trains, boats & streams, circular tracks, and races."),
            ("E", "Algebra", "Linear & quadratic equations, inequalities, functions, graphs, and logarithms."),
            ("F", "Advanced Mathematics", "Progressions, P&C, probability, mensuration 2D/3D, geometry, trigonometry & sets."),
            ("G", "Data Interpretation", "Tables, bar graphs, line charts, pie charts, caselets, and mixed DI."),
        ],
        "topics": lambda: QUANT_TOPICS_1 + QUANT_TOPICS_2,
    },
    {
        "slug": "logical-reasoning",
        "name": "Logical Reasoning",
        "subtitle": "Series, Puzzles, Seating Arrangements, Syllogisms, Deductions & Visual Logic",
        "description": (
            "Build structured deduction across coding-decoding, blood relations, linear & circular "
            "arrangements, syllogisms, data sufficiency, and spatial visualization."
        ),
        "icon_name": "puzzle",
        "sort_order": 2,
        "modules": [
            ("A", "Basic Reasoning", "Number & letter series, analogies, odd-one-out, coding, directions, and blood relations."),
            ("B", "Analytical Reasoning", "Seating arrangements, puzzles, clocks, calendars, ranking, and mathematical operations."),
            ("C", "Logical Deduction", "Syllogisms, Venn diagrams, statement-assumptions, conclusions, arguments, and data sufficiency."),
            ("D", "Critical and Non-Verbal Reasoning", "Course of action, cause-effect, series images, mirror/water folding, dice & decision making."),
        ],
        "topics": lambda: LOGICAL_TOPICS_1 + LOGICAL_TOPICS_2,
    },
    {
        "slug": "verbal-ability",
        "name": "Verbal Ability",
        "subtitle": "Para Jumbles, Grammar Mastery, Contextual Vocabulary, Reading Comprehension & Reasoning",
        "description": (
            "Sharpen reading comprehension, critical reasoning, error detection, sentence restructuring, "
            "vocabulary precision, and logical coherence."
        ),
        "icon_name": "book",
        "sort_order": 3,
        "modules": [
            ("A", "Sentence and Paragraph Arrangement", "Para jumbles, logical sentence ordering, paragraph completion, and sentence completion."),
            ("B", "Grammar", "Parts of speech, S-V agreement, tenses, articles, prepositions, modifiers, voice, speech & punctuation."),
            ("C", "Vocabulary", "Synonyms, antonyms, one-word substitution, idioms, phrasal verbs, confused words & usage."),
            ("D", "Reading and Comprehension", "Reading passages, cloze tests, error spotting, sentence correction, critical reasoning & analogies."),
        ],
        "topics": lambda: VERBAL_TOPICS_1 + VERBAL_TOPICS_2,
    },
]


def _slugify_module(cat_slug: str, code: str) -> str:
    prefix = cat_slug.split("-")[0]
    return f"{prefix}-module-{code.lower()}"


def seed_aptitude() -> dict:
    """Upsert aptitude categories, modules, topics, and questions idempotently without erasing user records."""
    existing_cats = {c.slug: c for c in AptitudeCategory.query.all()}
    existing_mods = {m.slug: m for m in AptitudeModule.query.all()}
    existing_topics = {t.slug: t for t in AptitudeTopic.query.all()}
    existing_qs = {q.slug: q for q in AptitudeQuestion.query.all()}

    for cat_spec in CATEGORY_SPECS:
        cat = existing_cats.get(cat_spec["slug"])
        if not cat:
            cat = AptitudeCategory(slug=cat_spec["slug"])
            db.session.add(cat)
            existing_cats[cat.slug] = cat
        cat.name = cat_spec["name"]
        cat.subtitle = cat_spec["subtitle"]
        cat.description = cat_spec["description"]
        cat.icon_name = cat_spec["icon_name"]
        cat.sort_order = cat_spec["sort_order"]
        db.session.flush()

        mod_by_code = {}
        for m_idx, (code, title, desc) in enumerate(cat_spec["modules"], start=1):
            mslug = _slugify_module(cat.slug, code)
            mod = existing_mods.get(mslug)
            if not mod:
                mod = AptitudeModule(slug=mslug, category_id=cat.id)
                db.session.add(mod)
                existing_mods[mslug] = mod
            mod.category_id = cat.id
            mod.code = code
            mod.title = title
            mod.description = desc
            mod.sort_order = m_idx
            db.session.flush()
            mod_by_code[code] = mod

        for t_spec in cat_spec["topics"]():
            mod = mod_by_code[t_spec["module_code"]]
            t = existing_topics.get(t_spec["slug"])
            if not t:
                t = AptitudeTopic(slug=t_spec["slug"], category_id=cat.id, module_id=mod.id)
                db.session.add(t)
                existing_topics[t.slug] = t
            t.category_id = cat.id
            t.module_id = mod.id
            t.topic_number = t_spec["topic_number"]
            t.title = t_spec["title"]
            t.summary = t_spec["summary"]
            t.priority_level = t_spec["priority_level"]
            t.difficulty = t_spec.get("difficulty") or "mixed"
            t.subtopics_json = list(t_spec.get("subtopics") or [])
            t.learning_objectives_json = list(t_spec.get("learning_objectives") or [])
            t.prerequisite_slugs_json = list(t_spec.get("prerequisites") or [])
            t.definition = t_spec["definition"]
            t.formulas_rules_json = list(t_spec.get("formulas_rules") or [])
            t.step_by_step_method = t_spec["step_by_step_method"]
            t.shortcuts_json = list(t_spec.get("shortcuts") or [])
            t.solved_examples_json = list(t_spec.get("solved_examples") or [])
            t.common_mistakes_json = list(t_spec.get("common_mistakes") or [])
            t.exam_tips_json = list(t_spec.get("exam_tips") or [])
            if t.status != "archived":
                t.status = "published"
                t.is_published = True
            t.sort_order = t_spec["topic_number"]
            db.session.flush()

            for q_idx, q_spec in enumerate(t_spec["questions"], start=1):
                qslug = f"{t.slug}-q{q_idx}"
                q = existing_qs.get(qslug)
                if not q:
                    q = AptitudeQuestion(slug=qslug, topic_id=t.id, module_id=mod.id, category_id=cat.id)
                    db.session.add(q)
                    existing_qs[qslug] = q
                q.topic_id = t.id
                q.module_id = mod.id
                q.category_id = cat.id
                q.question_type = q_spec["question_type"]
                q.difficulty = q_spec["difficulty"]
                q.prompt = q_spec["prompt"]
                q.visual_spec_json = q_spec.get("visual_spec")
                q.options_json = list(q_spec.get("options") or [])
                q.correct_option_index = q_spec.get("correct_option_index")
                q.numerical_answer = q_spec.get("numerical_answer")
                q.numerical_tolerance = float(q_spec.get("numerical_tolerance") or 0.01)
                q.hint = q_spec.get("hint") or ""
                q.explanation = q_spec.get("explanation") or ""
                q.approach = q_spec.get("approach") or ""
                q.shortcut = q_spec.get("shortcut") or ""
                q.wrong_options_note = q_spec.get("wrong_options_note") or ""
                q.xp_value = DIFFICULTY_XP.get(q.difficulty, 3)
                if q.status != "archived":
                    q.status = "published"
                    q.is_active = True

    db.session.commit()
    return {
        "categories": AptitudeCategory.query.count(),
        "modules": AptitudeModule.query.count(),
        "topics": AptitudeTopic.query.count(),
        "questions": AptitudeQuestion.query.count(),
    }


def get_or_create_daily_aptitude_challenge(target_date: date | None = None) -> AptitudeDailyChallenge | None:
    """Return today's balanced 3-question (Quant, Logical, Verbal) Aptitude Daily Challenge."""
    target = target_date or date.today()
    existing = (
        AptitudeDailyChallenge.query.filter_by(challenge_date=target, status="published")
        .order_by(AptitudeDailyChallenge.id.desc())
        .first()
    )
    if not existing:
        existing = AptitudeDailyChallenge.query.filter_by(challenge_date=target).first()
    if existing and existing.question_ids_json:
        return existing

    # Deterministic daily rotation across the 3 main sections
    cats = AptitudeCategory.query.order_by(AptitudeCategory.sort_order).all()
    picked_ids: list[int] = []
    seed_int = int(hashlib.sha256(target.isoformat().encode("utf-8")).hexdigest()[:12], 16)

    for c_idx, cat in enumerate(cats):
        # Rotate difficulty across categories daily while keeping challenge balanced
        pool = (
            AptitudeQuestion.query.filter_by(category_id=cat.id, is_active=True)
            .order_by(AptitudeQuestion.id)
            .all()
        )
        if not pool:
            continue
        picked = pool[(seed_int + c_idx * 17) % len(pool)]
        picked_ids.append(picked.id)

    if not picked_ids:
        return None

    challenge = existing or AptitudeDailyChallenge(challenge_date=target)
    challenge.question_ids_json = picked_ids
    challenge.bonus_points = 15
    if not existing:
        db.session.add(challenge)
    db.session.commit()
    return challenge
