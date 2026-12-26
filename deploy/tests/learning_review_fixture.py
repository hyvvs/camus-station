"""Generate synthetic objective reports using native grading and isolated storage."""
import asyncio
import json
import pathlib
import tempfile

from deeptutor.learning.storage import LearningStore

from deeptutor.learning.models import KnowledgePoint, LearningModule, LearningProgress
from deeptutor.learning.policy import objective_report
from deeptutor.learning.service import (
    LearningService, _drop_quiz_evidence_for_attempts, _update_quiz_evidence_for_attempts,
)


def reports():
    service = LearningService(store=object())  # grading must not touch storage
    kp = KnowledgePoint(id="kp",name="Example",type="concept",module_id="m")
    progress = LearningProgress(book_id="sample",modules=[
        LearningModule(id="m",name="First",order=1,knowledge_points=[kp])])

    def snapshot():
        report = objective_report(progress,"kp",now=200)
        report["evidence"] = [e.model_dump(mode="json") for e in reversed(progress.learning_evidence)]
        report["evidence_count"] = len(report["evidence"])
        return report

    for n,(answer,helped) in enumerate([("B",False),("A",True),("A",False)]):
        service._apply_grade(progress, question_id=f"q{n}", knowledge_point_id="kp",
                             module_id="m",user_answer=answer,expected_answer="A",session_id=f"practice-{n}",
                             question_type="single_choice",assistance_used=helped,
                             verdict={"result":"correct" if answer=="A" else "incorrect"})
        progress.quiz_attempts[-1].timestamp = progress.learning_evidence[-1].timestamp = 100+n
    yield snapshot()
    first = progress.quiz_attempts[0]
    first.is_correct = True
    first.result = "correct"
    _update_quiz_evidence_for_attempts(progress,[first])
    yield snapshot()
    first.voided = True
    _drop_quiz_evidence_for_attempts(progress,[first])
    yield snapshot()


def bounded_report():
    """Reopen a real store with one old miss outside the native evidence window."""
    with tempfile.TemporaryDirectory() as root:
        kp = KnowledgePoint(id='kp', name='Example', type='concept', module_id='m')
        store = LearningStore(root=pathlib.Path(root))
        service = LearningService(store)
        with store.transaction('sample',create=True) as tx:
            progress = tx.progress
            progress.modules = [LearningModule(id='m',name='First',order=1,knowledge_points=[kp])]
            for n in range(23):
                service._apply_grade(progress, question_id=f'q{n}', knowledge_point_id='kp',
                                     module_id='m',user_answer='B' if n == 1 else 'A',expected_answer='A',
                                     question_type='single_choice',assistance_used=n==7,session_id=f"practice-{n}",
                                     verdict={'result':'incorrect' if n == 1 else 'correct'})
                progress.quiz_attempts[-1].timestamp = progress.learning_evidence[-1].timestamp = 100+n
            follow = KnowledgePoint(id="follow",name="Apply in context",type="concept",module_id="m",
                                    prerequisite_ids=["kp"])
            progress.modules[0].knowledge_points.append(follow)
            service._apply_grade(progress, question_id="different",knowledge_point_id="follow",module_id="m",
                                 user_answer="A",expected_answer="A",question_type="single_choice",
                                 assistance_used=False,session_id="follow-session",verdict={"result":"correct"})
            progress.quiz_attempts[-1].timestamp = progress.learning_evidence[-1].timestamp = 130
            tx.touch()
        reopened = LearningStore(root=pathlib.Path(root))
        state, batch, total = reopened.load_with_learning_evidence('sample', 'kp', limit=20)
        assert total == 23 and len(state.quiz_attempts) == 24 and len(batch) == 20
        from deeptutor.api.routers import mastery_path
        from unittest.mock import patch
        with patch.object(mastery_path,'LearningStore',return_value=reopened):
            result = asyncio.run(mastery_path.get_objective_report('sample', 'kp'))
            report = result["objective"]
            assert report["evidence_count"] == total and len(report["evidence"]) == 20
            assert len(report["attempts"]) == 23
            async def current():
                return await mastery_path.get_progress("sample")

            before = asyncio.run(current())
            native = LearningService(reopened)
            update = dict(kind="observation", key="teaching", op="upsert", basis="learner_report",
                          knowledge_point_id="kp", text="private teaching observation", strategy="Worked example",
                          outcome="helped", evidence="A worked example helped.")
            def change(prior, op, stamp):
                from deeptutor.learning.models import TeachingObservation
                # Align the otherwise real clock with the synthetic grade dates.
                def dated(**fields):
                    return TeachingObservation(updated_at=stamp, **fields)
                with patch("deeptutor.learning.teaching.TeachingObservation", dated):
                    native.record_learner_profile("sample", fields={}, session_id="lesson", turn_id="teaching-turn",
                        teaching_updates=[op], learner_message=op.get("evidence", ""),
                        expected_revision=prior["version"])
                return asyncio.run(current())

            first = change(before, update, 89)
            corrected = change(first, dict(update, strategy="类比", outcome="not_helped",
                               evidence="I meant that the analogy didn't help."), 120.5)
            removed = change(corrected, dict(kind="observation", key="teaching", op="remove"), 124)
            for record in (first, corrected, removed):
                assert record["quiz_attempts"] == before["quiz_attempts"]
                assert record["learning_evidence"] == before["learning_evidence"]
            return report, [before, first, corrected, removed]


if __name__ == "__main__":
    print(json.dumps([*reports(), *bounded_report()]))
