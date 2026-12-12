from evidencegraph.program_generation import OllamaProgramGenerator, _label, _system_prompt


def test_prompts_constrain_program_syntax() -> None:
    assert "Never use # references" in _system_prompt("FinQA", "")
    assert "separated by ##" in _system_prompt("TAT-QA", "count")
    assert "INSUFFICIENT_EVIDENCE" in _system_prompt("TAT-QA", "arithmetic")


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
