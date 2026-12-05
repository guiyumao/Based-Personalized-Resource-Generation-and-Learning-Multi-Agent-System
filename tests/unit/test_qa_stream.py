"""Tests for streaming QA, long conversation context and answer-only deltas."""

from types import SimpleNamespace

from common.models.learning import ChatMessage, ChatSession
from common.schemas.agent import QARequest
from services.agent_service.app.services.qa_service import (
    CONVERSATION_SUMMARY_KIND,
    QAService,
    _DelimitedAnswerParser,
)


def _make_session(db_session, test_user, title="测试会话"):
    session = ChatSession(user_id=test_user.id, title=title, subject="", is_active=True)
    db_session.add(session)
    db_session.commit()
    db_session.refresh(session)
    return session


def test_message_history_returns_latest_turns_not_first_ones(db_session, test_user) -> None:
    """A long session must keep advancing instead of freezing at message 30."""
    session = _make_session(db_session, test_user)
    for index in range(35):
        db_session.add(
            ChatMessage(
                session_id=session.id,
                role="user",
                content=f"msg-{index}",
                metadata_json={},
            )
        )
    db_session.commit()

    history = QAService(db_session)._get_message_history(session.id, limit=5)
    assert [item["content"] for item in history] == [f"msg-{index}" for index in range(30, 35)]


def test_delimited_parser_emits_only_answer_across_split_chunks() -> None:
    """Markers split anywhere in the stream must not leak suggestions into the chat."""
    source = (
        "<<<ANSWER>>>\n## 结论\n第一步 A\n第二步 B\n"
        "<<<SUGGESTIONS>>>\n[\"再做一道同类题\"]"
    )
    parser = _DelimitedAnswerParser()
    emitted: list[str] = []
    for offset in range(0, len(source), 3):
        emitted.extend(parser.feed(source[offset:offset + 3]))
    emitted.extend(parser.finish())

    assert "## 结论\n第一步 A\n第二步 B" in "".join(emitted)
    assert "SUGGESTIONS" not in "".join(emitted)
    assert "再做一道同类题" in parser.suggestions
    assert "再做一道同类题" not in "".join(emitted)


def test_stream_question_emits_stages_deltas_and_persists_final_answer(
    db_session, test_user, monkeypatch
) -> None:
    """The streaming path should keep the same saved payload as the sync path."""
    service = QAService(db_session)
    answer_chunks = [
        "<<<ANSWER>>>\n",
        "## 结论\n",
        "量子纠缠是一种 correlated state。\n",
        "<<<SUGGESTIONS>>>\n[\"再读一遍定义\"]",
    ]

    class FakeModel:
        def stream(self, messages):
            assert any("严格按下面格式" in str(getattr(item, "content", "")) for item in messages)
            for chunk in answer_chunks:
                yield SimpleNamespace(content=chunk)

    monkeypatch.setattr(service.llm_factory, "build_chat_model", lambda **kwargs: FakeModel())
    monkeypatch.setattr(service.web_search, "should_search", lambda question: False)

    request = QARequest(
        student_id=str(test_user.id),
        subject="",
        grade="大学",
        question="帮我解释量子纠缠",
        analysis_depth="deep",
    )
    events = list(service.stream_question(request))

    stages = [item["data"]["stage"] for item in events if item["event"] == "stage"]
    assert stages[0] == "understanding"
    assert "generating" in stages
    assert "analyzing" in stages
    assert events[0]["event"] == "start"

    deltas = "".join(item["data"]["text"] for item in events if item["event"] == "delta")
    assert "## 结论" in deltas
    assert "SUGGESTIONS" not in deltas
    assert "再读一遍定义" not in deltas

    final = next(item["data"] for item in events if item["event"] == "final")
    assert final["student_response"].strip() == deltas.strip()
    assert final["session_id"]
    assert final["message_id"]
    roles = [item.role for item in db_session.query(ChatMessage).filter(
        ChatMessage.session_id == final["session_id"]
    ).order_by(ChatMessage.id.asc()).all()]
    assert roles == ["user", "assistant"]


def test_conversation_summary_is_hidden_from_prompt_history(db_session, test_user) -> None:
    """Rolling summaries inform the model but never appear as chat messages."""
    session = _make_session(db_session, test_user)
    db_session.add(
        ChatMessage(
            session_id=session.id,
            role="system",
            content="此前讨论过定积分的定义。",
            model_used="qa_summary",
            metadata_json={"kind": CONVERSATION_SUMMARY_KIND, "source_message_count": 4},
        )
    )
    db_session.add(
        ChatMessage(session_id=session.id, role="user", content="继续", metadata_json={})
    )
    db_session.commit()

    service = QAService(db_session)
    history = service._get_message_history(session.id)
    assert service._get_conversation_summary(session.id) == "此前讨论过定积分的定义。"
    assert service._visible_history(history) == [item for item in history if item["role"] == "user"]
    assert service._prompt_history(history) == [("user", "继续")]
