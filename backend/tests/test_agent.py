from agent import FALLBACK_MESSAGE, ProductionAgent, message_text
from tests.conftest import ScriptedLLM


def test_happy_path_generates_from_docs(vectorstore):
    llm = ScriptedLLM(grade_mode="always")
    out = ProductionAgent(llm=llm, vectorstore=vectorstore).invoke("What is LangGraph?")
    assert out["retries"] == 0
    assert out["answer"] == llm.answer
    assert out["sources"]  # cited something
    assert llm.calls.count("generate") == 1


def test_self_correction_rewrites_then_answers(vectorstore):
    llm = ScriptedLLM(grade_mode="after_rewrite")
    out = ProductionAgent(llm=llm, vectorstore=vectorstore).invoke("tell me about graphs")
    assert out["retries"] == 1
    assert "rewrite" in llm.calls and llm.calls[-1] == "generate"
    assert out["answer"] == llm.answer


def test_gives_up_with_fallback_after_max_retries(vectorstore):
    llm = ScriptedLLM(grade_mode="never")
    out = ProductionAgent(llm=llm, vectorstore=vectorstore, max_retries=2).invoke("blah")
    assert out["retries"] == 2
    assert out["answer"] == FALLBACK_MESSAGE
    assert out["sources"] == [] and "generate" not in llm.calls


def test_score_parsing_and_content_blocks():
    p = ProductionAgent._parse_score
    assert p("0.7") == 0.7 and p("Score: 1.5") == 1.0 and p("n/a") == 0.5
    assert message_text([{"type": "text", "text": "hi"}, {"type": "thinking", "x": 1}]) == "hi"
