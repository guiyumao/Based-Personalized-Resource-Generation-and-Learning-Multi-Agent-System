"""Tests for coordinator synchronous QA and evaluation execution."""

from common.schemas.agent import CoordinationRequest
from services.agent_service.app.agents import coordinator as coordinator_module
from services.agent_service.app.agents.coordinator import CoordinatorWorkflow
from services.evaluation_service.app.schemas.report import AnalyticsSuggestion


def test_coordinator_executes_qa_and_evaluation_agents(monkeypatch):
    """Coordinator should synchronously run QA and evaluation agents when selected."""

    published_messages: list[tuple[str, dict]] = []

    class FakeKnowledgeGraphRepository:
        def find_dependency_path(self, knowledge_point: str, max_depth: int):
            return [{"name": knowledge_point, "relation": "current"}]

        def get_visualization_graph(self, knowledge_point: str, max_depth: int):
            return {"nodes": [{"id": knowledge_point, "label": knowledge_point}], "edges": []}

        def close(self):
            return None

    class FakeQAService:
        def __init__(self, db, personalization_snapshot=None):
            self.db = db

        def analyze_question(self, request):
            return {
                "student_id": request.student_id,
                "subject": request.subject,
                "grade": request.grade,
                "student_response": f"answer: {request.question}",
                "structured_analysis": {
                    "identified_knowledge_gaps": request.current_knowledge_points,
                    "misconceptions": [],
                    "difficulty_level": "foundation",
                    "learning_state": "",
                    "recommended_next_knowledge_points": [],
                    "learning_route_updates": [],
                    "resource_recommendations": [],
                    "study_suggestions": [],
                    "mistake_book_update": {
                        "should_add": False,
                        "question_summary": "",
                        "wrong_reason": "",
                        "correct_approach": "",
                    },
                },
                "message_history": [],
                "context_snippets": [],
                "confidence": 0.8,
            }

    class FakeReportService:
        async def generate_dashboard(self, user_id: int):
            from types import SimpleNamespace

            return SimpleNamespace(
                learning_suggestions=AnalyticsSuggestion(
                    user_id=user_id,
                    suggestions=["review loops"],
                    focus_areas=["Python loops"],
                    recommended_action="practice next",
                ),
                profile_snapshot={"user_id": user_id, "mastery": 70},
                mistake_notebook=SimpleNamespace(
                    mistake_count=1,
                    items=[SimpleNamespace(exercise_id=1)],
                ),
                stage_report=SimpleNamespace(model_dump=lambda mode=None: {}),
                comprehensive_report=SimpleNamespace(model_dump=lambda mode=None: {}),
            )

    workflow = CoordinatorWorkflow(db=object())
    monkeypatch.setattr(
        workflow.publisher,
        "publish",
        lambda queue_name, message: published_messages.append((queue_name, message)),
    )
    monkeypatch.setattr(coordinator_module, "KnowledgeGraphRepository", FakeKnowledgeGraphRepository)
    monkeypatch.setattr(coordinator_module, "QAService", FakeQAService)
    monkeypatch.setattr(coordinator_module, "ReportService", FakeReportService)

    result = workflow.run(
        CoordinationRequest(
            user_id=9,
            intent="qa question evaluation feedback",
            knowledge_point="Python loops",
            payload={
                "execute": True,
                "question": "Why does my loop never stop?",
                "subject": "Python",
                "grade": "freshman",
            },
        )
    )

    assert result["status"] == "success"
    assert result["selected_agents"] == [
        "evaluation_feedback_agent",
        "knowledge_graph_agent",
        "qa_agent",
    ]
    assert published_messages == []
    assert result["outputs"]["qa_agent"]["qa"]["student_response"] == "answer: Why does my loop never stop?"
    assert result["outputs"]["qa_agent"]["qa"]["structured_analysis"]["identified_knowledge_gaps"] == ["Python loops"]
    evaluation = result["outputs"]["evaluation_feedback_agent"]["evaluation"]
    assert evaluation["suggestions"]["recommended_action"] == "practice next"
    assert evaluation["profile_snapshot"]["mastery"] == 70


def test_learning_qa_without_knowledge_point_still_runs_qa_agent(monkeypatch):
    """Regression: a learning-mode QA request with no resolvable knowledge point
    must not be aborted by the knowledge-point gate before qa_agent runs.

    Previously learner_profiling_agent was (incorrectly) counted as a
    knowledge-point-dependent agent, so forcing
    [learner_profiling_agent, qa_agent] with an empty knowledge point returned
    status=failed and the qa_agent output stayed as the dispatch placeholder,
    which surfaced as HTTP 503 "QA agent did not return an answer".
    """
    from types import SimpleNamespace

    class FakePersonalizationService:
        def __init__(self, db):
            self.db = db

        def build_snapshot(self, **kwargs):
            return SimpleNamespace(
                learner_profile={},
                mastery_score=0,
                correct_rate=0.0,
                answered_count=0,
                recent_mistakes=[],
                basis={},
            )

    class FakeQAService:
        def __init__(self, db, personalization_snapshot=None):
            self.db = db

        def analyze_question(self, request):
            return {
                "student_id": request.student_id,
                "subject": request.subject,
                "grade": request.grade,
                "student_response": "answer without a knowledge point",
                "structured_analysis": {
                    "identified_knowledge_gaps": [],
                    "misconceptions": [],
                    "difficulty_level": "foundation",
                    "learning_state": "",
                    "recommended_next_knowledge_points": [],
                    "learning_route_updates": [],
                    "resource_recommendations": [],
                    "study_suggestions": [],
                    "mistake_book_update": {
                        "should_add": False,
                        "question_summary": "",
                        "wrong_reason": "",
                        "correct_approach": "",
                    },
                },
                "message_history": [],
                "context_snippets": [],
                "confidence": 0.45,
            }

    monkeypatch.setattr(coordinator_module, "PersonalizationService", FakePersonalizationService)
    monkeypatch.setattr(coordinator_module, "QAService", FakeQAService)

    workflow = CoordinatorWorkflow(db=object())
    workflow.publisher.publish = lambda queue_name, message: None

    result = workflow.run(
        CoordinationRequest(
            user_id=96,
            intent="learning qa question analysis",
            knowledge_point="",  # no resolvable point - the trigger condition
            payload={
                "execute": True,
                "force_agents": ["learner_profiling_agent", "qa_agent"],
                "student_id": "96",
                "subject": "",
                "grade": "university",
                "question": "帮我讲解一下这个概念",
                "current_knowledge_points": [],
            },
        )
    )

    assert result["status"] != "failed", result.get("route_reason")
    qa_output = result["outputs"]["qa_agent"]
    assert isinstance(qa_output.get("qa"), dict), qa_output
    assert qa_output["qa"]["student_response"] == "answer without a knowledge point"
