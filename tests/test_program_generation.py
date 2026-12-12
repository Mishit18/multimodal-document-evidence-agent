from evidencegraph.program_generation import _system_prompt


def test_prompts_constrain_program_syntax() -> None:
    assert "Never use # references" in _system_prompt("FinQA", "")
    assert "separated by ##" in _system_prompt("TAT-QA", "count")
    assert "INSUFFICIENT_EVIDENCE" in _system_prompt("TAT-QA", "arithmetic")
