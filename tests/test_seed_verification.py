from app.compiler.service import evaluate_submission
from app.models.learning import Lesson
from app.models.problem import Problem


def test_all_seeded_problems_pass_reference_solutions(app):
    """Every seeded problem must have public/hidden cases and a reference solution passing 100%."""
    with app.app_context():
        problems = Problem.query.order_by(Problem.id).all()
        assert len(problems) >= 35, f"Expected >= 35 seeded problems, found {len(problems)}"

        for prob in problems:
            assert prob.case_study, f"Missing case_study on {prob.slug}"
            assert prob.description, f"Missing description on {prob.slug}"
            assert len(prob.public_test_cases) >= 1, f"Missing public cases on {prob.slug}"
            assert len(prob.hidden_test_cases) >= 1, f"Missing hidden cases on {prob.slug}"
            assert len(prob.reference_solutions) >= 1, f"Missing reference solution on {prob.slug}"

            ref = prob.reference_solutions[0]
            res = evaluate_submission(
                language=prob.language,
                code=ref.code,
                public_cases=prob.public_test_cases,
                hidden_cases=prob.hidden_test_cases,
                default_time_limit=prob.time_limit,
                default_memory_kb=prob.memory_limit_kb,
            )
            assert res["status"] == "accepted", (
                f"Reference solution failed for {prob.slug}: {res['status']} - {res['error_message']}"
            )
            assert res["passed_test_cases"] == res["total_test_cases"]


def test_all_15_python_lessons_seeded(app):
    with app.app_context():
        lessons = Lesson.query.order_by(Lesson.module_number).all()
        assert len(lessons) == 15
        for l in lessons:
            assert l.explanation_markdown
            assert len(l.examples_json) >= 1
            assert len(l.quiz_json) >= 1
            assert l.practice_expected_output
