from evidencegraph.numeric_planner import deterministic_financial_program


def test_reconstructs_prior_value_for_percentage_increase() -> None:
    result = deterministic_financial_program(
        "What is the percentage increase in interest expense?",
        [("e1", "interest expense, net, of $ 914 million increased by $ 23 million")],
    )
    assert result is not None
    assert result.program == "(23/(914-23))*100"
    assert result.cited_unit_ids == ("e1",)


def test_orders_period_change_from_earlier_to_later() -> None:
    result = deterministic_financial_program(
        "What is the percentage change in total debt from 2014 to 2015?",
        [
            (
                "e1",
                "total debt was $ 28.5 billion at December 31, 2015, "
                "and $ 29.5 billion at December 31, 2014",
            )
        ],
    )
    assert result is not None
    assert result.program == "(28.5-29.5)/29.5"


def test_normalizes_table_thousands_against_text_millions() -> None:
    result = deterministic_financial_program(
        "What percentage of the total purchase price is represented by goodwill?",
        [
            ("header", " | ( in thousands )"),
            ("goodwill", "goodwill was $ 3.4 million"),
            ("total", "total purchase price | $ 15704"),
        ],
    )
    assert result is not None
    assert result.program == "3400000.0/15704000"
    assert result.cited_unit_ids == ("goodwill", "total")


def test_averages_repeated_average_columns_before_comparison() -> None:
    result = deterministic_financial_program(
        "What percent higher is the average var for foreign exchange products "
        "than that of interest rate products?",
        [
            (
                "header",
                "product | 2008 annual average | max | min | "
                "2007 annual average | max | min",
            ),
            ("fx", "foreign exchange products | 1.8 | 4.7 | .3 | 1.8 | 4.0 | .7"),
            ("rates", "interest rate products | 1.1 | 2.4 | .6 | 1.4 | 3.7 | .1"),
        ],
    )
    assert result is not None
    assert result.cited_unit_ids == ("fx", "rates")
    assert result.program == "(((1.8 + 1.8)/2)-((1.1 + 1.4)/2))/((1.1 + 1.4)/2)"


def test_matches_percentage_denominator_to_requested_year() -> None:
    result = deterministic_financial_program(
        "What are the annual other sinking fund requirements as a percentage of "
        "annual debt maturities for debt outstanding in 2007?",
        [
            ("units", "annual debt maturities are as follows (in thousands)"),
            ("sinking", "other sinking fund requirements of $ 30.2 million annually"),
            ("2006", "2006 | $ 139952"),
            ("2007", "2007 | $ 475288"),
        ],
    )
    assert result is not None
    assert result.program == "30200000.0/475288000"
    assert result.cited_unit_ids == ("sinking", "2007")


def test_ratio_respects_respectively_year_order() -> None:
    result = deterministic_financial_program(
        "What was the ratio of pension assets for 2017 to 2018?",
        [
            ("distractor", "costs of $ 251 and $ 255 in 2018 and 2017, respectively"),
            (
                "assets",
                "assets of $ 415 million and $ 480 million in 2018 and 2017, "
                "respectively, with target allocations in 2018",
            ),
        ],
    )
    assert result is not None
    assert result.program == "480/415"


def test_percentage_change_uses_relevant_respectively_series() -> None:
    result = deterministic_financial_program(
        "What is the percentage increase in contributions from 2007 to 2008?",
        [
            ("distractor", "$ 1.2 in 2007 and $ 825 in 2008, respectively"),
            (
                "gold",
                "contributions were $ 25, $ 28.7 and $ 26.7 in "
                "2009, 2008 and 2007, respectively",
            ),
        ],
    )
    assert result is not None
    assert result.program == "(28.7-26.7)/26.7"
    assert result.cited_unit_ids == ("gold",)


def test_location_share_uses_explicit_total() -> None:
    result = deterministic_financial_program(
        "What percentage of warehouse locations are in North America?",
        [("locations", "75 locations: 16 in Europe and 16 in North America")],
    )
    assert result is not None
    assert result.program == "16/75"


def test_separate_terms_are_selected_for_percentage_ratio() -> None:
    result = deterministic_financial_program(
        "What are the deferred fuel cost revisions as a percentage of the increase "
        "in fuel cost recovery revenues?",
        [
            ("revisions", "deferred fuel cost revisions | 59.1"),
            (
                "revenue",
                "2022 an increase of $ 98.0 million in fuel cost recovery revenues",
            ),
        ],
    )
    assert result is not None
    assert result.program == "59.1/98.0"


def test_represented_by_percentage_allows_year_prefix_and_plural() -> None:
    result = deterministic_financial_program(
        "In 2006 what percentage of consumer packaging sales were represented by "
        "foodservice net sales?",
        [
            ("food", "foodservice net sales were $ 396 million in 2006"),
            ("header", "consumer packaging (in millions)"),
            ("growth", "consumer packaging net sales increased 9% compared with 2005"),
            ("sales", "sales | $ 2455"),
        ],
    )
    assert result is not None
    assert result.program == "396000000/2455000000"


def test_post_closing_adjustment_is_revised_minus_original() -> None:
    result = deterministic_financial_program(
        "What was the total post closing adjustments?",
        [
            ("old", "purchase price of $ 171.5 million, subject to post-closing adjustments"),
            ("new", "purchase price was subsequently increased to $ 173.2 million"),
        ],
    )
    assert result is not None
    assert result.program == "173.2-171.5"


def test_change_between_years_uses_respectively_mapping() -> None:
    result = deterministic_financial_program(
        "What was the change in rent expenses between 2011 and 2012?",
        [("rent", "rent was $ 231, $ 205 and $ 210 for 2012, 2011 and 2010, respectively")],
    )
    assert result is not None
    assert result.program == "231-205"


def test_difference_between_entities_is_absolute() -> None:
    result = deterministic_financial_program(
        "What is the difference in payments between Entergy Arkansas and Entergy Louisiana?",
        [("arkansas", "Entergy Arkansas | $ 2"), ("louisiana", "Entergy Louisiana | $ 6")],
    )
    assert result is not None
    assert result.program == "6-2"


def test_carrying_value_due_by_year_sums_eligible_rows() -> None:
    result = deterministic_financial_program(
        "What is the carrying value of notes due by 2017?",
        [
            ("2014", "notes due 2014 | $ 1000 | $ 2014 | $ 1000 | $ 1029"),
            ("2015", "notes due 2015 | 750 | 2014 | 750 | 759"),
            ("2017", "notes due 2017 | 700 | -2 | 698 | 812"),
            ("2020", "notes due 2020 | 900 | -3 | 897 | 950"),
        ],
    )
    assert result is not None
    assert result.program == "1000+750+698"
