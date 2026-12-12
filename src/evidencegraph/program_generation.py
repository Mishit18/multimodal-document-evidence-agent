import json
from dataclasses import dataclass

import httpx

Demonstration = tuple[str, str] | tuple[str, str, str]


@dataclass(frozen=True)
class GeneratedProgram:
    program: str
    cited_unit_ids: tuple[str, ...]


class OllamaProgramGenerator:
    def __init__(
        self,
        model: str = "qwen2.5:7b-instruct-q4_K_M",
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: float = 120,
        think: bool | None = None,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.think = think

    def generate(
        self,
        *,
        question: str,
        evidence: list[tuple[str, str]],
        source_dataset: str,
        answer_type: str = "",
        examples: list[Demonstration] | None = None,
        draft_program: str | None = None,
    ) -> GeneratedProgram:
        labels = {
            f"EVIDENCE_{_label(index)}": unit_id for index, (unit_id, _) in enumerate(evidence)
        }
        evidence_text = "\n".join(
            f"[{label}] {content}" for label, (_, content) in zip(labels, evidence, strict=True)
        )
        demonstration_text = "\n".join(_format_demonstration(example) for example in examples or [])
        user_content = f"Question: {question}\nEvidence:\n{evidence_text}"
        if demonstration_text:
            user_content = f"Training-split demonstrations:\n{demonstration_text}\n\n{user_content}"
        system_content = _system_prompt(source_dataset, answer_type)
        if draft_program is not None:
            system_content += (
                " Act as an independent verification pass. Re-derive the operation from the "
                "question and evidence, check operand selection and order, respectively mappings, "
                "and percentage scaling. Return the draft unchanged only if every part is "
                "supported; "
                "otherwise return a corrected program and corrected evidence labels."
            )
            user_content += f"\nDraft program to verify: {draft_program}"
        request = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {
                    "role": "system",
                    "content": system_content,
                },
                {
                    "role": "user",
                    "content": user_content,
                },
            ],
            "options": {"temperature": 0, "num_ctx": 8192},
        }
        if self.think is not None:
            request["think"] = self.think
        response = httpx.post(
            f"{self.base_url}/api/chat",
            json=request,
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = json.loads(response.json()["message"]["content"])
        program = str(payload["program"]).strip()
        citations = tuple(
            labels.get(str(item), str(item)) for item in payload.get("cited_unit_ids", [])
        )
        if not program:
            raise ValueError("model returned an empty program")
        return GeneratedProgram(program=program, cited_unit_ids=citations)


def _format_demonstration(example: Demonstration) -> str:
    if len(example) == 2:
        question, program = example
        return f"Example question: {question}\nExample program: {program}"
    question, program, evidence = example
    return (
        f"Example question: {question}\nExample evidence: {evidence}\n"
        f"Example program: {program}"
    )


def _label(index: int) -> str:
    label = ""
    current = index + 1
    while current:
        current, remainder = divmod(current - 1, 26)
        label = chr(ord("A") + remainder) + label
    return label


def _system_prompt(source_dataset: str, answer_type: str) -> str:
    if answer_type == "count":
        syntax = "Return the exact counted evidence items separated by ##."
    else:
        syntax = (
            "Return one arithmetic expression using only numbers, +, -, *, /, parentheses, "
            "and comparison signs. Percent literals are allowed. For a percentage question, "
            "use an expression such as (60 / 243) * 100. Never use # references or function calls."
        )
    return (
        "You are a restricted financial calculation planner. Use only numbers explicitly present "
        "in the supplied evidence. Adjacent table rows share the supplied table header, and values "
        "may need to be combined across those rows. Make the best supported plan; do not require a "
        "prose sentence that restates table values. Respect a table header's units for every row. "
        "Normalize units before calculating: one billion equals one thousand million, and one "
        "million equals one thousand thousand. Do not sum component rows when a total row is "
        "already supplied. If a current value increased by a stated delta, "
        "reconstruct the prior value as current minus delta; percentage increase is delta divided "
        "by that prior "
        "value. For 'A percent higher than B', use (A - B) / B. Preserve the direction and sign "
        "implied by increase, decrease, higher, and lower. For change from an earlier period to a "
        "later period, use (later - earlier) / earlier. If average columns repeat across periods, "
        "average all values identified by those columns before comparing categories. "
        "Do not calculate the final answer yourself. "
        f"{syntax} Return JSON only with keys program and cited_unit_ids. cited_unit_ids must list "
        "only the EVIDENCE_A-style labels actually used by the program. If evidence is "
        "insufficient, "
        'return {"program":"INSUFFICIENT_EVIDENCE","cited_unit_ids":[]}.'
    )
