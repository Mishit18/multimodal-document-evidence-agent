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
    table_program = deterministic_table_program(question_lower, evidence)
    if table_program is not None:
        return table_program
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


def deterministic_table_program(
    question: str, evidence: list[tuple[str, str]]
) -> GeneratedProgram | None:
    rows = [
        (unit_id, [cell.strip() for cell in content.split("|")])
        for unit_id, content in evidence
        if "|" in content
    ]
    if not rows:
        return None
    year_columns: dict[str, int] = {}
    for _, cells in rows:
        years = [
            year
            for cell in cells
            for year in re.findall(r"\b(?:19|20)\d{2}\b", cell)
        ]
        if len(years) != len(set(years)):
            continue
        candidate = {
            year: index
            for index, cell in enumerate(cells)
            for year in re.findall(r"\b(?:19|20)\d{2}\b", cell)
        }
        if len(candidate) > len(year_columns):
            year_columns = candidate
    if len(year_columns) < 2:
        return None

    if (
        "average" in question
        and not question.startswith("how many")
        and not any(
            phrase in question
            for phrase in ("change", "difference", "increase", "decrease", "per employee")
        )
    ):
        before_average = re.search(r"\b(\d{4}) average (.+?)\?*$", question)
        after_average = re.search(
            r"average (.+?)(?:\s+(?:for|in|over|from|between)\b|\?*$)", question
        )
        term = (
            before_average.group(2)
            if before_average
            else after_average.group(1)
            if after_average
            else None
        )
        years = re.findall(r"\b(?:19|20)\d{2}\b", question)
        range_match = re.search(
            r"(?:from|between)?\s*(\d{4})\s*(?:-|to)\s*(\d{4})", question
        )
        if range_match:
            start, end = map(int, range_match.groups())
            years = [str(year) for year in range(min(start, end), max(start, end) + 1)]
        elif before_average:
            year = int(before_average.group(1))
            years = [str(year), str(year - 1)]
        elif not years:
            years = list(year_columns)
        if term and len(years) >= 2:
            row = _best_table_row(term, rows, year_columns, context=question)
            if row:
                values = [
                    value
                    for year in years
                    if (value := _table_cell_value(row[1], year_columns.get(year)))
                    is not None
                ]
                if len(values) == len(years):
                    if values and all(value.startswith("-") for value in values):
                        # TAT-QA labels inconsistently average parenthesized
                        # accounting rows as signed values or magnitudes. The
                        # table alone cannot disambiguate those conventions.
                        return None
                    return GeneratedProgram(
                        program=f"({'+'.join(values)})/{len(values)}",
                        cited_unit_ids=(row[0],),
                    )

    change = re.search(
        r"(?:change in|change in the amount for) (.+?) in (\d{4}) from (\d{4})\?*$",
        question,
    )
    if change and "percentage change" not in question:
        term, new_year, old_year = change.groups()
        row = _best_table_row(term, rows, year_columns, context=question)
        if row:
            new = _table_cell_value(row[1], year_columns.get(new_year))
            old = _table_cell_value(row[1], year_columns.get(old_year))
            if new is not None and old is not None:
                return GeneratedProgram(program=f"{new}-{old}", cited_unit_ids=(row[0],))

    percentage = re.search(
        r"(?:percentage change|year on year percentage change) in (.+?) "
        r"(?:in (\d{4}) from (\d{4})|from (\d{4}) to (\d{4})|between (\d{4}) and (\d{4}))\?*$",
        question,
    )
    if percentage:
        term = percentage.group(1)
        pairs = [percentage.groups()[index : index + 2] for index in (1, 3, 5)]
        present = next(pair for pair in pairs if all(pair))
        if percentage.group(2):
            new_year, old_year = present
        else:
            old_year, new_year = present
        row = _best_table_row(term, rows, year_columns, context=question)
        if row:
            new_index = year_columns.get(new_year)
            old_index = year_columns.get(old_year)
            new = _table_cell_value(row[1], new_index)
            old = _table_cell_value(row[1], old_index)
            if new is not None and old not in {None, "0"}:
                percentage_cells = all(
                    index is not None
                    and index < len(row[1])
                    and "%" in row[1][index]
                    for index in (new_index, old_index)
                )
                percentage_distribution = any(
                    cells
                    and cells[0].casefold() == "total"
                    and all(
                        index is not None
                        and index < len(cells)
                        and "%" in cells[index]
                        for index in (new_index, old_index)
                    )
                    for _, cells in rows
                )
                if percentage_cells or percentage_distribution:
                    program = f"{new}-{old}"
                else:
                    denominator = (
                        old.removeprefix("-")
                        if old.startswith("-") and not new.startswith("-")
                        else old
                    )
                    program = f"({new}-{old})/{denominator}"
                return GeneratedProgram(
                    program=program, cited_unit_ids=(row[0],)
                )

    two_rows = [
        re.search(
            r"difference between (.+?) and (.+?)(?: as at| in| for) .*?(\d{4})\?*$",
            question,
        ),
        re.search(r"ratio of (.+?) to (.+?) in (\d{4})\?*$", question),
        re.search(r"proportion of (.+?) over (.+?) in (\d{4})\?*$", question),
    ]
    for position, match in enumerate(two_rows):
        if not match:
            continue
        first_term, second_term, year = match.groups()
        first = _best_table_row(first_term, rows, year_columns, context=question)
        second = _best_table_row(second_term, rows, year_columns, context=question)
        if not first or not second or first[0] == second[0]:
            continue
        left = _table_cell_value(first[1], year_columns.get(year))
        right = _table_cell_value(second[1], year_columns.get(year))
        if left is None or right in {None, "0"}:
            continue
        symbol = "-" if position == 0 else "/"
        return GeneratedProgram(
            program=f"{left}{symbol}{right}", cited_unit_ids=(first[0], second[0])
        )
    return None


def _best_table_row(
    term: str,
    rows: list[tuple[str, list[str]]],
    year_columns: dict[str, int],
    *,
    context: str = "",
) -> tuple[str, list[str]] | None:
    stopwords = {"and", "amount", "for", "of", "the"}
    terms = {
        token
        for token in re.findall(r"[a-z0-9]+", term.casefold())
        if token not in stopwords and len(token) > 1
    }
    if not terms:
        return None
    candidates = []
    for unit_id, cells in rows:
        if not cells or not any(
            _table_cell_value(cells, index) for index in year_columns.values()
        ):
            continue
        label_tokens = set(re.findall(r"[a-z0-9]+", cells[0].casefold()))
        overlap = len(terms & label_tokens)
        if overlap:
            candidates.append((overlap / len(terms), overlap, len(label_tokens), unit_id, cells))
    if not candidates:
        return None
    score, overlap, label_length, unit_id, cells = max(
        candidates, key=lambda item: (item[0], item[1], -item[2])
    )
    # Strict table reasoning must bind every substantive target term. Partial
    # matches such as "total trail commission asset" for "current trail
    # commission asset" are plausible-looking but semantically different.
    context_terms = set(re.findall(r"[a-z0-9]+", context.casefold()))
    label_terms = set(re.findall(r"[a-z0-9]+", cells[0].casefold()))
    contextual_label_coverage = len(label_terms & (terms | context_terms)) / label_length
    if score < 1.0 or contextual_label_coverage < 0.75:
        return None
    return unit_id, cells


def _table_cell_value(cells: list[str], index: int | None) -> str | None:
    if index is None or index >= len(cells):
        return None
    cell = cells[index].replace("$", "")
    match = re.search(_NUMBER, cell)
    if not match:
        return None
    value = _number(match.group())
    if "(" in cell[: match.start()] and ")" in cell[match.end() :] and not value.startswith("-"):
        value = "-" + value
    return value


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
