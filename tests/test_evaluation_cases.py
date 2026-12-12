import hashlib
from pathlib import Path

import pytest

from evidencegraph.evaluation.cases import CandidateUnit, EvaluationCase
from scripts.build_locked_benchmarks import relevant_table_units

ROOT = Path(__file__).resolve().parents[1]


def test_locked_case_requires_present_gold_evidence() -> None:
    case = EvaluationCase(
        case_id="case-1",
        source_dataset="fixture",
        source_revision="abc",
        task_type="retrieval",
        question="What changed?",
        candidate_units=[CandidateUnit(unit_id="u1", content_type="text", content="Revenue")],
        relevant_unit_ids=["missing"],
        expected_answer="Revenue",
    )
    with pytest.raises(ValueError, match="absent"):
        case.validate_gold()


def test_locked_case_accepts_valid_gold() -> None:
    case = EvaluationCase(
        case_id="case-1",
        source_dataset="fixture",
        source_revision="abc",
        task_type="retrieval",
        question="What changed?",
        candidate_units=[CandidateUnit(unit_id="u1", content_type="text", content="Revenue")],
        relevant_unit_ids=["u1"],
        expected_answer="Revenue",
    )
    case.validate_gold()


def test_table_gold_uses_derivation_and_question_terms() -> None:
    tables = [
        CandidateUnit(unit_id="revenue", content_type="table", content="Revenue | 120 | 100"),
        CandidateUnit(unit_id="cost", content_type="table", content="Cost | 80 | 75"),
    ]
    question = {
        "question": "What was the percentage change in revenue?",
        "answer": "20%",
        "derivation": "(120-100)/100",
    }
    assert relevant_table_units(question, tables) == ["revenue"]


def test_v2_lock_has_expected_digest_and_case_count() -> None:
    path = ROOT / "evaluation/locked_financial_qa_320_v2.jsonl"
    assert len(path.read_text(encoding="utf-8").splitlines()) == 320
    canonical = path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
    assert hashlib.sha256(canonical).hexdigest() == (
        "f7a0566630e436f3a7ac2ee3bd462c5bdb58cd36e24995fdb153904379b83bad"
    )


def test_v3_acceptance_lock_has_expected_digest_and_case_count() -> None:
    path = ROOT / "evaluation/locked_financial_qa_320_v3.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 320
    assert sum('"source_dataset":"FinQA"' in line for line in lines) == 160
    assert sum('"source_dataset":"TAT-QA"' in line for line in lines) == 160
    canonical = path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
    assert hashlib.sha256(canonical).hexdigest() == (
        "17eab53dd8b1bd2f63267526c9a6683034e04609713633e1f9ceceaf8684e4e9"
    )


def test_v4_acceptance_lock_corrects_gold_evidence_only() -> None:
    v3_path = ROOT / "evaluation/locked_financial_qa_320_v3.jsonl"
    v4_path = ROOT / "evaluation/locked_financial_qa_320_v4.jsonl"
    v3 = [
        EvaluationCase.model_validate_json(line)
        for line in v3_path.read_text(encoding="utf-8").splitlines()
    ]
    v4 = [
        EvaluationCase.model_validate_json(line)
        for line in v4_path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(v4) == 320
    assert [case.case_id for case in v4] == [case.case_id for case in v3]
    assert sum(
        before.relevant_unit_ids != after.relevant_unit_ids
        for before, after in zip(v3, v4, strict=True)
    ) == 17
    for before, after in zip(v3, v4, strict=True):
        assert before.model_copy(update={"relevant_unit_ids": after.relevant_unit_ids}) == after
    canonical = v4_path.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
    assert hashlib.sha256(canonical).hexdigest() == (
        "f2924f6bebd0a459cd98a1fdb6d76684bc23dad104fbd39f3799febbe32b57af"
    )


def test_v5_lock_is_fresh_balanced_and_immutable() -> None:
    v4_path = ROOT / "evaluation/locked_financial_qa_320_v4.jsonl"
    v5_path = ROOT / "evaluation/locked_financial_qa_320_v5.jsonl"
    v4 = [
        EvaluationCase.model_validate_json(line)
        for line in v4_path.read_text(encoding="utf-8").splitlines()
    ]
    v5_text = v5_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    v5 = [EvaluationCase.model_validate_json(line) for line in v5_text.splitlines()]

    assert len(v5) == 320
    assert sum(case.source_dataset == "FinQA" for case in v5) == 160
    assert sum(case.source_dataset == "TAT-QA" for case in v5) == 160
    assert not {case.case_id for case in v4} & {case.case_id for case in v5}
    assert hashlib.sha256(v5_text.encode()).hexdigest() == (
        "652e55d268d0e89624b53ba11de503d0e6a2a1ef0ba88c51c49c34b675509fcd"
    )


def test_v6_lock_is_fresh_balanced_and_immutable() -> None:
    paths = {
        version: ROOT / f"evaluation/locked_financial_qa_320_{version}.jsonl"
        for version in ("v4", "v5", "v6")
    }
    cases = {
        version: [
            EvaluationCase.model_validate_json(line)
            for line in path.read_text(encoding="utf-8").splitlines()
        ]
        for version, path in paths.items()
    }
    v6_text = paths["v6"].read_text(encoding="utf-8").replace("\r\n", "\n")
    v6 = cases["v6"]
    v6_ids = {case.case_id for case in v6}

    assert len(v6) == len(v6_ids) == 320
    assert sum(case.source_dataset == "FinQA" for case in v6) == 160
    assert sum(case.source_dataset == "TAT-QA" for case in v6) == 160
    assert not {case.case_id for case in cases["v4"]} & v6_ids
    assert not {case.case_id for case in cases["v5"]} & v6_ids
    assert hashlib.sha256(v6_text.encode()).hexdigest() == (
        "2b1da3ba8d9dc682b5ea89a1e5991e9ad33c735ef646d47d9857638bf554a2b8"
    )


def test_v7_lock_is_fresh_balanced_and_immutable() -> None:
    paths = {
        version: ROOT / f"evaluation/locked_financial_qa_320_{version}.jsonl"
        for version in ("v4", "v5", "v6", "v7")
    }
    cases = {
        version: [
            EvaluationCase.model_validate_json(line)
            for line in path.read_text(encoding="utf-8").splitlines()
        ]
        for version, path in paths.items()
    }
    development = {
        EvaluationCase.model_validate_json(line).case_id
        for line in (
            ROOT / "evaluation/development_financial_qa_320_corrected.jsonl"
        ).read_text(encoding="utf-8").splitlines()
    }
    v7_text = paths["v7"].read_text(encoding="utf-8").replace("\r\n", "\n")
    v7 = cases["v7"]
    v7_ids = {case.case_id for case in v7}

    assert len(v7) == len(v7_ids) == 320
    assert sum(case.source_dataset == "FinQA" for case in v7) == 160
    assert sum(case.source_dataset == "TAT-QA" for case in v7) == 160
    assert not development & v7_ids
    for version in ("v4", "v5", "v6"):
        assert not {case.case_id for case in cases[version]} & v7_ids
    assert hashlib.sha256(v7_text.encode()).hexdigest() == (
        "d020b32443c37a868b3dc6fddde127a1edb4be18a3547d9117878acadb6d5771"
    )


def test_v8_lock_is_fresh_balanced_and_immutable() -> None:
    paths = {
        version: ROOT / f"evaluation/locked_financial_qa_320_{version}.jsonl"
        for version in ("v4", "v5", "v6", "v7", "v8")
    }
    cases = {
        version: [
            EvaluationCase.model_validate_json(line)
            for line in path.read_text(encoding="utf-8").splitlines()
        ]
        for version, path in paths.items()
    }
    development = {
        EvaluationCase.model_validate_json(line).case_id
        for line in (
            ROOT / "evaluation/development_financial_qa_320_corrected.jsonl"
        ).read_text(encoding="utf-8").splitlines()
    }
    v8_text = paths["v8"].read_text(encoding="utf-8").replace("\r\n", "\n")
    v8 = cases["v8"]
    v8_ids = {case.case_id for case in v8}

    assert len(v8) == len(v8_ids) == 320
    assert sum(case.source_dataset == "FinQA" for case in v8) == 160
    assert sum(case.source_dataset == "TAT-QA" for case in v8) == 160
    assert not development & v8_ids
    for version in ("v4", "v5", "v6", "v7"):
        assert not {case.case_id for case in cases[version]} & v8_ids
    assert hashlib.sha256(v8_text.encode()).hexdigest() == (
        "d20469eba6b8a8765bc6dbc14102584c91400e1103971a655aa2589556d11c87"
    )
