import argparse
import hashlib
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Any

from evidencegraph.evaluation.cases import EvaluationCase
from evidencegraph.numeric import (
    display_numerically_equal,
    execute_finqa_program,
    numerically_equal,
)
from evidencegraph.numeric_policy import FROZEN_ADAPTER_POLICY, accept_generated_program

BASE_MODEL = "Qwen/Qwen3-4B"
BASE_REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"
ADAPTER_MODEL = "sudiptoHaldar/qwen3-4b-finqa-program-qlora"
ADAPTER_REVISION = "789ee8536389db3f11402e787dacd068798b0fe4"
PROMPT_ID = "d63742a62b76d526ecf3d92df4cbad832846d4da7aa1ef13d15401ac28391641"
MAX_INPUT_TOKENS = 1856
SYSTEM_PROMPT = "\n".join(
    [
        (
            "You are a financial calculation assistant. You are given text from a company "
            "report, a table from the same report, and a question. Write the calculation that "
            "answers the question as a program, then give the result of the program."
        ),
        "",
        'A program is one or more steps separated by ", ". Each step is: operation(first, second)',
        "",
        "Operations:",
        "- add, subtract, multiply, divide",
        "- exp: the first argument raised to the power of the second",
        "- greater: yes if the first argument is larger than the second, otherwise no",
        (
            "- table_sum, table_average, table_max, table_min: the first argument is the exact "
            "name of a table row (the text of its first cell) and the second argument is none; "
            "the operation is applied to the numbers in that row"
        ),
        "",
        "An argument is one of:",
        (
            "- a number from the text or the table, written without thousands separators; a "
            "percentage may be written as 12.5% and counts as 0.125"
        ),
        "- #N, the result of step N, where the first step is #0",
        (
            "- a constant, for a number that is not in the text or the table: const_1, const_2, "
            "const_3, const_4, const_5, const_6, const_7, const_8, const_9, const_10, const_100, "
            "const_1000, const_10000, const_100000, const_1000000, const_1000000000, const_m1 "
            "(minus one)"
        ),
        "",
        "Reply with exactly two lines and nothing else:",
        "PROGRAM: <the program>",
        "ANSWER: <the result of the last step: a plain number, or yes or no>",
    ]
)


def finqa_program_consistent_equal(prediction: Decimal | bool, case: EvaluationCase) -> bool:
    candidates = [prediction]
    if not isinstance(prediction, bool) and "%" in str(case.metadata.get("display_answer", "")):
        candidates.append(prediction / Decimal(100))
    return any(numerically_equal(value, case.expected_answer) for value in candidates)


def user_prompt(case: EvaluationCase, *, text_indices: set[int] | None = None) -> str:
    text = [unit.content for unit in case.candidate_units if unit.content_type == "text"]
    if text_indices is not None:
        text = [line for index, line in enumerate(text) if index in text_indices]
    table = [
        unit.content.split("|") for unit in case.candidate_units if unit.content_type == "table"
    ]
    context = "\n".join(f"- {line}" for line in text) if text else "(none)"
    table_lines = []
    if table:
        table_lines.append("| " + " | ".join(cell.strip() for cell in table[0]) + " |")
        table_lines.append("| " + " | ".join("---" for _ in table[0]) + " |")
        table_lines.extend(
            "| " + " | ".join(cell.strip() for cell in row) + " |" for row in table[1:]
        )
    table_text = "\n".join(table_lines)
    return f"Context:\n{context}\n\nTable:\n{table_text}\n\nQuestion: {case.question}"


def _lexical_tokens(value: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", value.casefold()) if len(token) > 1}


def render_prompt(
    tokenizer: Any,
    case: EvaluationCase,
    *,
    max_input_tokens: int = MAX_INPUT_TOKENS,
) -> tuple[str, int, bool]:
    """Render the pinned prompt without ever truncating its table or question.

    FinQA records can exceed the adapter's 2,048-token training length. For those
    records only, passages are admitted in question-overlap order and then restored
    to document order. The policy uses no gold evidence or answer annotations.
    """

    def render(indices: set[int] | None) -> tuple[str, int]:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt(case, text_indices=indices)},
        ]
        value = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
        token_count = len(tokenizer(value, add_special_tokens=False).input_ids)
        return value, token_count

    full, full_count = render(None)
    if full_count <= max_input_tokens:
        return full, full_count, False

    passages = [unit.content for unit in case.candidate_units if unit.content_type == "text"]
    question_tokens = _lexical_tokens(case.question)
    ranked = sorted(
        range(len(passages)),
        key=lambda index: (
            -len(question_tokens & _lexical_tokens(passages[index])),
            index,
        ),
    )
    selected: set[int] = set()
    compact, compact_count = render(selected)
    if compact_count > max_input_tokens:
        raise ValueError("table and question exceed the pinned adapter input budget")
    for index in ranked:
        candidate, candidate_count = render(selected | {index})
        if candidate_count <= max_input_tokens:
            selected.add(index)
            compact, compact_count = candidate, candidate_count
    return compact, compact_count, True


def parse_program(response: str) -> str:
    for line in response.splitlines():
        if line.strip().startswith("PROGRAM:"):
            program = line.split(":", 1)[1].strip()
            if program:
                return program
    raise ValueError("response did not contain a PROGRAM line")


def parse_answer(response: str) -> str | None:
    for line in response.splitlines():
        if line.strip().startswith("ANSWER:"):
            answer = line.split(":", 1)[1].strip()
            return answer or None
    return None


def write_checkpoint(
    output: Path,
    rows: list[dict[str, object]],
    *,
    configuration: dict[str, object],
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": "partial_checkpoint",
                **configuration,
                "rows": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--cases",
        type=Path,
        default=Path("evaluation/development_financial_qa_320_corrected.jsonl"),
    )
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--base-model", default=BASE_MODEL)
    parser.add_argument("--adapter-model", default=ADAPTER_MODEL)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--evaluation-status",
        choices=("development_experiment", "locked_evaluation"),
        default="development_experiment",
    )
    parser.add_argument("--output", type=Path, default=Path("reports/generated/finqa_adapter.json"))
    args = parser.parse_args()

    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    cases = [
        EvaluationCase.model_validate_json(line)
        for line in args.cases.read_text(encoding="utf-8").splitlines()
    ]
    cases = [case for case in cases if case.source_dataset == "FinQA"]
    cases = cases[args.offset :]
    if args.limit:
        cases = cases[: args.limit]

    configuration = {
        "base_model": args.base_model,
        "base_revision": BASE_REVISION,
        "adapter_model": args.adapter_model,
        "adapter_revision": ADAPTER_REVISION,
        "prompt_id": PROMPT_ID,
        "dataset": args.cases.as_posix(),
        "dataset_sha256": hashlib.sha256(
            args.cases.read_text(encoding="utf-8").replace("\r\n", "\n").encode()
        ).hexdigest(),
        "max_input_tokens": MAX_INPUT_TOKENS,
        "offset": args.offset,
        "limit": args.limit,
        "evaluation_status": args.evaluation_status,
    }
    rows: list[dict[str, object]] = []
    if args.resume and args.output.is_file():
        checkpoint = json.loads(args.output.read_text(encoding="utf-8"))
        for key, value in configuration.items():
            if checkpoint.get(key) != value:
                raise ValueError(f"checkpoint configuration mismatch for {key}")
        rows = list(checkpoint.get("rows", []))
    completed = {str(row["case_id"]) for row in rows}

    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    base_revision = None if Path(args.base_model).exists() else BASE_REVISION
    adapter_revision = None if Path(args.adapter_model).exists() else ADAPTER_REVISION
    tokenizer = AutoTokenizer.from_pretrained(
        args.adapter_model, revision=adapter_revision, local_files_only=adapter_revision is None
    )
    base = AutoModelForCausalLM.from_pretrained(
        args.base_model,
        revision=base_revision,
        quantization_config=quantization,
        device_map="auto",
        dtype=torch.bfloat16,
        # Transformers 5 enables downloadable hub kernels by default.  The
        # optional Liger implementation requires Triton, which is unavailable
        # on native Windows; standard PyTorch kernels are sufficient here and
        # keep this benchmark reproducible across supported environments.
        use_kernels=False,
        local_files_only=base_revision is None,
    )
    model = PeftModel.from_pretrained(
        base,
        args.adapter_model,
        revision=adapter_revision,
        local_files_only=adapter_revision is None,
    )
    model.eval()

    for case in cases:
        if case.case_id in completed:
            continue
        response = ""
        mean_token_log_probability = None
        generated_tokens = 0
        rendered, input_tokens, context_compacted = render_prompt(tokenizer, case)
        inputs = tokenizer(rendered, return_tensors="pt", truncation=False).to(model.device)
        try:
            with torch.inference_mode():
                output = model.generate(
                    **inputs,
                    max_new_tokens=192,
                    do_sample=False,
                    return_dict_in_generate=True,
                    output_scores=True,
                )
            sequence = output.sequences[0]
            generated_tokens = int(sequence.shape[0] - inputs.input_ids.shape[1])
            transition_scores = model.compute_transition_scores(
                output.sequences, output.scores, normalize_logits=True
            )
            if transition_scores.numel():
                mean_token_log_probability = float(transition_scores[0].mean().item())
            response = tokenizer.decode(
                sequence[inputs.input_ids.shape[1] :], skip_special_tokens=True
            )
            dsl = parse_program(response)
            table_rows = [
                unit.content for unit in case.candidate_units if unit.content_type == "table"
            ]
            prediction = execute_finqa_program(dsl, table_rows=table_rows)
            response_answer = parse_answer(response)
            response_is_program_consistent = bool(response_answer) and display_numerically_equal(
                prediction, response_answer
            )
            display_correct = display_numerically_equal(
                prediction, str(case.metadata["display_answer"])
            )
            program_correct = finqa_program_consistent_equal(prediction, case)
            error = None
        except (ArithmeticError, KeyError, ValueError, IndexError) as exception:
            dsl = None
            prediction = None
            display_correct = False
            program_correct = False
            response_answer = parse_answer(response)
            response_is_program_consistent = False
            error = str(exception)
        row = {
            "case_id": case.case_id,
            "program": dsl,
            "prediction": str(prediction) if prediction is not None else None,
            "display_correct": display_correct,
            "program_consistent_correct": program_correct,
            "response_answer": response_answer,
            "response_is_program_consistent": response_is_program_consistent,
            "error": error,
            "response": response,
            "input_tokens": input_tokens,
            "context_compacted": context_compacted,
            "generated_tokens": generated_tokens,
            "mean_token_log_probability": mean_token_log_probability,
        }
        rows.append(row)
        print(json.dumps(row), flush=True)
        write_checkpoint(args.output, rows, configuration=configuration)

    accepted_rows = [row for row in rows if accept_generated_program(row)]
    accepted_correct = sum(bool(row["display_correct"]) for row in accepted_rows)
    report = {
        "schema_version": 1,
        "status": args.evaluation_status,
        **configuration,
        "cases": len(rows),
        "display_accuracy": sum(row["display_correct"] for row in rows) / len(rows),
        "program_consistent_accuracy": sum(row["program_consistent_correct"] for row in rows)
        / len(rows),
        "execution_coverage": sum(row["error"] is None for row in rows) / len(rows),
        "response_program_consistency": sum(
            bool(row["response_is_program_consistent"]) for row in rows
        )
        / len(rows),
        "frozen_acceptance_policy": FROZEN_ADAPTER_POLICY.as_dict(),
        "selective_evaluation": {
            "answered": len(accepted_rows),
            "correct": accepted_correct,
            "coverage": len(accepted_rows) / len(rows),
            "numerical_accuracy": accepted_correct / len(accepted_rows)
            if accepted_rows
            else 0.0,
        },
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
