from evidencegraph.program_generation import OllamaProgramGenerator, _label, _system_prompt


def test_prompts_constrain_program_syntax() -> None:
    assert "Never use # references" in _system_prompt("FinQA", "")
    assert "separated by ##" in _system_prompt("TAT-QA", "count")
    assert "INSUFFICIENT_EVIDENCE" in _system_prompt("TAT-QA", "arithmetic")
    assert "one billion equals one thousand million" in _system_prompt("FinQA", "")
    assert "current minus delta" in _system_prompt("FinQA", "")


def test_training_examples_are_added_to_program_request(monkeypatch) -> None:
    captured = {}

    class Response:
        def raise_for_status(self) -> None:
            pass

        def json(self):
            return {"message": {"content": '{"program":"1+1","cited_unit_ids":[]}'}}

    def post(url, **kwargs):
        captured.update(kwargs["json"])
        return Response()

    monkeypatch.setattr("evidencegraph.program_generation.httpx.post", post)
    OllamaProgramGenerator().generate(
        question="Current question?",
        evidence=[("id", "value 1")],
        source_dataset="FinQA",
        examples=[("Training question?", "divide(1, 2)")],
    )
    content = captured["messages"][1]["content"]
    assert "Training-split demonstrations" in content
    assert "divide(1, 2)" in content


def test_evidence_labels_extend_beyond_z() -> None:
    assert _label(0) == "A"
    assert _label(25) == "Z"
    assert _label(26) == "AA"


def test_verification_pass_includes_draft_and_audit_instructions(monkeypatch) -> None:
    captured = {}

    class Response:
        def raise_for_status(self) -> None:
            pass

        def json(self):
            return {"message": {"content": '{"program":"2/1","cited_unit_ids":[]}'}}

    def post(url, **kwargs):
        captured.update(kwargs["json"])
        return Response()

    monkeypatch.setattr("evidencegraph.program_generation.httpx.post", post)
    OllamaProgramGenerator().generate(
        question="What is the ratio?",
        evidence=[("id", "values 2 and 1")],
        source_dataset="FinQA",
        draft_program="1/2",
    )

    assert "Draft program to verify: 1/2" in captured["messages"][1]["content"]
    assert "independent verification pass" in captured["messages"][0]["content"]


def test_training_evidence_is_added_to_demonstration(monkeypatch) -> None:
    captured = {}

    class Response:
        def raise_for_status(self) -> None:
            pass

        def json(self):
            return {"message": {"content": '{"program":"1+1","cited_unit_ids":[]}'}}

    def post(url, **kwargs):
        captured.update(kwargs["json"])
        return Response()

    monkeypatch.setattr("evidencegraph.program_generation.httpx.post", post)
    OllamaProgramGenerator().generate(
        question="Current question?",
        evidence=[("id", "value 1")],
        source_dataset="FinQA",
        examples=[("Training question?", "1+1", "Training evidence has values 1 and 1")],
    )

    assert "Example evidence: Training evidence" in captured["messages"][1]["content"]


def test_no_think_mode_is_sent_to_ollama(monkeypatch) -> None:
    captured = {}

    class Response:
        def raise_for_status(self) -> None:
            pass

        def json(self):
            return {"message": {"content": '{"program":"1","cited_unit_ids":[]}'}}

    def post(url, **kwargs):
        captured.update(kwargs["json"])
        return Response()

    monkeypatch.setattr("evidencegraph.program_generation.httpx.post", post)
    OllamaProgramGenerator(think=False).generate(
        question="Value?",
        evidence=[("id", "value 1")],
        source_dataset="FinQA",
    )

    assert captured["think"] is False
