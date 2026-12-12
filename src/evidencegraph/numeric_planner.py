import re
from decimal import Decimal

from .program_generation import GeneratedProgram

_NUMBER = r"-?\d[\d,]*(?:\.\d+)?"
_SCALE = {
    "": Decimal(1),
    "thousand": Decimal(1_000),
    "million": Decimal(1_000_000),
    "billion": Decimal(1_000_000_000),
}


def _number(value: str) -> str:
    return value.replace(",", "")


def _scaled(value: str, scale: str) -> Decimal:
    return Decimal(_number(value)) * _SCALE[scale.casefold()]


def deterministic_financial_program(
    question: str, evidence: list[tuple[str, str]]
) -> GeneratedProgram | None:
    question_lower = question.casefold()
    for unit_id, content in evidence:
        if "percentage increase" in question_lower:
            match = re.search(
                rf"\$\s*({_NUMBER})\s*(thousand|million|billion)?\s+increased by\s+"
                rf"\$\s*({_NUMBER})",
                content,
                re.IGNORECASE,
            )
            if match:
                current, delta = map(_number, (match.group(1), match.group(3)))
                return GeneratedProgram(
                    program=f"({delta}/({current}-{delta}))*100",
                    cited_unit_ids=(unit_id,),
                )

    years = re.search(r"from\s+(\d{4})\s+to\s+(\d{4})", question_lower)
    if years and ("percentage change" in question_lower or "percentage increase" in question_lower):
        earlier, later = years.groups()
        candidates = []
        question_words = set(re.findall(r"[a-z]+", question_lower))
        for unit_id, content in evidence:
            values = _year_amounts(content)
            if earlier in values and later in values:
                overlap = len(question_words & set(re.findall(r"[a-z]+", content.casefold())))
                candidates.append((overlap, unit_id, values))
        if candidates:
            _, unit_id, values = max(candidates)
            old = values[earlier]
            new = values[later]
            return GeneratedProgram(
                program=f"({new}-{old})/{old}",
                cited_unit_ids=(unit_id,),
            )

    ratio_years = re.search(r"ratio .+? for (\d{4}) to (\d{4})", question_lower)
    if ratio_years:
        first_year, second_year = ratio_years.groups()
        question_words = set(re.findall(r"[a-z]+", question_lower))
        candidates = []
        for unit_id, content in evidence:
            values = _year_amounts(content)
            if first_year in values and second_year in values:
                overlap = len(question_words & set(re.findall(r"[a-z]+", content.casefold())))
                candidates.append((overlap, unit_id, values))
        if candidates:
            _, unit_id, values = max(candidates)
            return GeneratedProgram(
                program=f"{values[first_year]}/{values[second_year]}",
                cited_unit_ids=(unit_id,),
                )

    for unit_id, content in evidence:
        match = re.search(
            rf"\$\s*({_NUMBER})\s*(?:thousand|million|billion)?\s*\(\s*({_NUMBER})\s*"
            r"percent of ([^)]+)\)",
            content,
            re.IGNORECASE,
        )
        label_terms = re.findall(r"[a-z]+", match.group(3).casefold()) if match else []
        if match and any(term in question_lower for term in label_terms):
            value, percent = map(_number, match.group(1, 2))
            return GeneratedProgram(
                program=f"{value}/({percent}/100)", cited_unit_ids=(unit_id,)
            )

    percentage_for_year = re.search(
        r"what (?:is|are) the (.+?) as a percentage of .+?\b(?:in|for)\s+(\d{4})\?*$",
        question_lower,
    )
    if percentage_for_year:
        numerator_term, year = percentage_for_year.groups()
        table_scale = ""
        for _, content in evidence:
            unit_match = re.search(r"in (thousands|millions|billions)", content, re.I)
            if unit_match:
                table_scale = unit_match.group(1)[:-1]
        numerator = _term_value(numerator_term, evidence, default_scale="")
        denominator = _year_value(year, evidence, default_scale=table_scale)
        if numerator and denominator:
            numerator_value, numerator_id = numerator
            denominator_value, denominator_id = denominator
            return GeneratedProgram(
                program=f"{numerator_value}/{denominator_value}",
                cited_unit_ids=(numerator_id, denominator_id),
            )

    percentage_terms = re.search(
        r"what (?:is|are) the (.+?) as a percentage of (.+?)\?*$", question_lower
    )
    if percentage_terms:
        numerator_term, denominator_term = percentage_terms.groups()
        numerator = _term_value(numerator_term, evidence, default_scale="")
        denominator = _term_value(denominator_term, evidence, default_scale="")
        if numerator and denominator and numerator[1] != denominator[1]:
            return GeneratedProgram(
                program=f"{_raw_term_number(numerator_term, evidence)}/"
                f"{_raw_term_number(denominator_term, evidence)}",
                cited_unit_ids=(numerator[1], denominator[1]),
            )

    location_share = re.search(r"what percentage of .+? are in (.+?)\?*$", question_lower)
    if location_share:
        location = re.escape(location_share.group(1).strip())
        for unit_id, content in evidence:
            total = re.search(rf"({_NUMBER})\s+locations?\b", content, re.I)
            part = re.search(rf"({_NUMBER})\s+in\s+{location}\b", content, re.I)
            if total and part:
                return GeneratedProgram(
                    program=f"{_number(part.group(1))}/{_number(total.group(1))}",
                    cited_unit_ids=(unit_id,),
                )

    percentage_of = re.search(
        r"what percentage of (.+?) (?:is|was|were) represented by (.+?)\?*$",
        question_lower,
    )
    if percentage_of:
        denominator_term, numerator_term = percentage_of.groups()
        table_scale = ""
        for _, content in evidence:
            unit_match = re.search(r"in (thousands|millions|billions)", content, re.IGNORECASE)
            if unit_match:
                table_scale = unit_match.group(1)[:-1]
        numerator = _term_value(numerator_term, evidence, default_scale="")
        denominator = _term_value(
            denominator_term, evidence, default_scale=table_scale, prefer_table=True
        )
        if numerator and denominator and numerator[1] == denominator[1]:
            denominator = _term_value(
                denominator_term,
                [item for item in evidence if item[0] != numerator[1]],
                default_scale=table_scale,
                prefer_table=True,
            )
        if numerator and denominator:
            numerator_value, numerator_id = numerator
            denominator_value, denominator_id = denominator
            return GeneratedProgram(
                program=f"{numerator_value}/{denominator_value}",
                cited_unit_ids=tuple(dict.fromkeys((numerator_id, denominator_id))),
            )

    if "post closing adjustments" in question_lower or "post-closing adjustments" in question_lower:
        original = None
        revised = None
        for unit_id, content in evidence:
            amount = re.search(rf"\$\s*({_NUMBER})", content)
            if not amount or "purchase price" not in content.casefold():
                continue
            if "subsequently increased to" in content.casefold():
                revised = (_number(amount.group(1)), unit_id)
            elif "purchase price of" in content.casefold():
                original = (_number(amount.group(1)), unit_id)
        if original and revised:
            return GeneratedProgram(
                program=f"{revised[0]}-{original[0]}",
                cited_unit_ids=(original[1], revised[1]),
            )

    between_years = re.search(r"change .+ between (\d{4}) and (\d{4})", question_lower)
    if between_years:
        first_year, second_year = between_years.groups()
        for unit_id, content in evidence:
            values = _year_amounts(content)
            if first_year in values and second_year in values:
                return GeneratedProgram(
                    program=f"{values[second_year]}-{values[first_year]}",
                    cited_unit_ids=(unit_id,),
                )

    difference = re.search(r"difference .+ between (.+?) and (.+?)(?:,|\?|$)", question_lower)
    if difference:
        first = _term_value(difference.group(1), evidence, default_scale="")
        second = _term_value(difference.group(2), evidence, default_scale="")
        if first and second and first[1] != second[1]:
            first_value = Decimal(first[0])
            second_value = Decimal(second[0])
            high, low = max(first_value, second_value), min(first_value, second_value)
            return GeneratedProgram(
                program=f"{format(high, 'f')}-{format(low, 'f')}",
                cited_unit_ids=(first[1], second[1]),
            )

    due_by = re.search(r"carrying value .+ due by (\d{4})", question_lower)
    if due_by:
        target_year = int(due_by.group(1))
        values = []
        citations = []
        for unit_id, content in evidence:
            year_match = re.search(r"notes due (\d{4})", content, re.I)
            fields = content.split("|")
            if not year_match or int(year_match.group(1)) > target_year or len(fields) < 3:
                continue
            carrying = re.search(_NUMBER, fields[-2])
            if carrying:
                values.append(_number(carrying.group()))
                citations.append(unit_id)
        if values:
            return GeneratedProgram(
                program="+".join(values), cited_unit_ids=tuple(citations)
            )

    return _average_percent_higher(question_lower, evidence)


def _term_value(
    term: str,
    evidence: list[tuple[str, str]],
    *,
    default_scale: str,
    prefer_table: bool = False,
) -> tuple[str, str] | None:
    stopwords = {"and", "for", "the", "that", "this", "with"}
    words = {
        word
        for word in re.findall(r"[a-z]+", term)
        if len(word) > 2 and word not in stopwords
    }
    phrase = re.sub(r"^(?:annual|average)\s+", "", term.strip())
    ranked = sorted(
        evidence,
        key=lambda item: (
            prefer_table and "|" in item[1],
            phrase in item[1].casefold(),
            len(words & set(re.findall(r"[a-z]+", item[1].casefold()))),
            "$" in item[1] or "|" in item[1],
        ),
        reverse=True,
    )
    for unit_id, content in ranked:
        if not words & set(re.findall(r"[a-z]+", content.casefold())):
            continue
        match = re.search(rf"\$?\s*({_NUMBER})\s*(thousand|million|billion)?", content, re.I)
        if match:
            value = _scaled(match.group(1), match.group(2) or default_scale)
            return (format(value, "f"), unit_id)
    return None


def _year_value(
    year: str, evidence: list[tuple[str, str]], *, default_scale: str
) -> tuple[str, str] | None:
    for unit_id, content in evidence:
        if not re.search(rf"\b{re.escape(year)}\b", content):
            continue
        match = re.search(rf"\$\s*({_NUMBER})\s*(thousand|million|billion)?", content, re.I)
        if match:
            value = _scaled(match.group(1), match.group(2) or default_scale)
            return (format(value, "f"), unit_id)
    return None


def _year_amounts(content: str) -> dict[str, str]:
    direct = {
        match.group(2): _number(match.group(1))
        for match in re.finditer(
            rf"\$\s*({_NUMBER})\s*(?:thousand|million|billion)?\s+at\b.*?(\d{{4}})",
            content,
            re.IGNORECASE,
        )
    }
    if direct:
        return direct
    if "respectively" not in content.casefold():
        return {}
    prefix = re.split(r"\brespectively\b", content, maxsplit=1, flags=re.IGNORECASE)[0]
    amounts = re.findall(rf"\$\s*({_NUMBER})", prefix)
    years = re.findall(r"\b(?:19|20)\d{2}\b", prefix)
    if len(amounts) == len(years):
        return {year: _number(amount) for amount, year in zip(amounts, years, strict=True)}
    return {}


def _raw_term_number(term: str, evidence: list[tuple[str, str]]) -> str:
    match = _term_value(term, evidence, default_scale="")
    if match is None:
        raise ValueError("term has no numeric evidence")
    _, unit_id = match
    content = next(content for candidate_id, content in evidence if candidate_id == unit_id)
    number = re.search(rf"\$\s*({_NUMBER})", content) or re.search(
        rf"(?<!\d)({_NUMBER})(?!\d)", content
    )
    if number is None:
        raise ValueError("matched evidence has no number")
    return _number(number.group(1))


def _average_percent_higher(
    question: str, evidence: list[tuple[str, str]]
) -> GeneratedProgram | None:
    match = re.search(r"percent higher is the average (.+?) than that of (.+?)\?*$", question)
    if not match:
        return None
    first_term, second_term = match.groups()
    header = next(
        (content for _, content in evidence if "annual average" in content.casefold()), ""
    )
    average_columns = [
        index
        for index, field in enumerate(header.split("|"))
        if "annual average" in field.casefold()
    ]
    if not average_columns:
        return None
    rows = []
    for term in (first_term, second_term):
        words = {word for word in re.findall(r"[a-z]+", term) if len(word) > 2}
        candidates = [
            (unit_id, content)
            for unit_id, content in evidence
            if words & set(re.findall(r"[a-z]+", content.casefold()))
            and "|" in content
            and "annual average" not in content.casefold()
        ]
        if not candidates:
            return None
        unit_id, content = max(
            candidates,
            key=lambda item: len(words & set(re.findall(r"[a-z]+", item[1].casefold()))),
        )
        fields = content.split("|")
        values = [
            _number(re.search(_NUMBER, fields[index]).group())
            for index in average_columns
            if index < len(fields) and re.search(_NUMBER, fields[index])
        ]
        if not values:
            return None
        rows.append((values, unit_id))
    first, second = rows
    first_average = f"({' + '.join(first[0])})/{len(first[0])}"
    second_average = f"({' + '.join(second[0])})/{len(second[0])}"
    return GeneratedProgram(
        program=f"(({first_average})-({second_average}))/({second_average})",
        cited_unit_ids=(first[1], second[1]),
    )
