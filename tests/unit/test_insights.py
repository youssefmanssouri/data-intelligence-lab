"""Unit tests for core.insights: every rule, its thresholds, ranking and determinism."""

from __future__ import annotations

from datetime import date, timedelta
import itertools
import json

import pytest

from core import ingest_csv
from core.insights import (
    MAX_INSIGHTS,
    SAMPLE_ROWS,
    fmt_number,
    fmt_pct,
    generate_insights,
    sample_indices,
)


def col(name, inferred_type="float", *, total=100, nulls=0, distinct=50, unique=False, stats=None):
    return {
        "name": name,
        "inferred_type": inferred_type,
        "total_count": total,
        "null_count": nulls,
        "null_ratio": nulls / total if total else 0.0,
        "distinct_count": distinct,
        "is_unique": unique,
        "stats": stats or {},
    }


def codes(result):
    return [item["code"] for item in result["items"]]


def by_code(result, code):
    return [item for item in result["items"] if item["code"] == code]


def run(columns, values=None, row_count=100, duplicates=0, **kw):
    return generate_insights(columns, values or {}, row_count=row_count, duplicate_rows=duplicates, **kw)


# ---------------------------------------------------------------- formatting

def test_number_and_percent_formatting():
    assert fmt_number(1234567) == "1,234,567"
    assert fmt_number(12.0) == "12"
    assert fmt_number(3.14159) == "3.142"
    assert fmt_number(0.012345) == "0.01235"
    assert fmt_number(12345.678) == "12,345.7"
    assert fmt_pct(0.5) == "50%"
    assert fmt_pct(0.034) == "3.4%"
    assert fmt_pct(0.0012) == "0.12%"


# ---------------------------------------------------------------- profile rules

def test_missing_values_thresholds_and_severity():
    result = run([
        col("a", nulls=4), col("b", nulls=5), col("c", nulls=20), col("d", nulls=50), col("e", nulls=100),
    ])
    missing = {item["columns"][0]: item for item in result["items"] if item["code"] in ("MISSING_VALUES", "EMPTY_COLUMN")}
    assert "a" not in missing  # 4% is below the 5% threshold
    assert missing["b"]["severity"] == "info"
    assert missing["c"]["severity"] == "medium"
    assert missing["d"]["severity"] == "high"
    assert missing["e"]["code"] == "EMPTY_COLUMN"
    assert "missing 20% of its values (20 rows)" in missing["c"]["title"]


def test_duplicate_rows():
    assert by_code(run([], row_count=100, duplicates=0), "DUPLICATE_ROWS") == []
    medium = by_code(run([], row_count=100, duplicates=3), "DUPLICATE_ROWS")[0]
    assert medium["severity"] == "medium"
    assert medium["title"].startswith("3 rows are exact duplicates (3.0%")
    assert by_code(run([], row_count=100, duplicates=10), "DUPLICATE_ROWS")[0]["severity"] == "high"


def test_constant_and_identifier_columns():
    result = run([
        col("status", "string", distinct=1),
        col("order_id", "integer", distinct=100, unique=True),
        col("price", "float", distinct=100, unique=True),
    ])
    assert by_code(result, "CONSTANT_COLUMN")[0]["columns"] == ["status"]
    ids = by_code(result, "IDENTIFIER_COLUMN")
    assert [i["columns"] for i in ids] == [["order_id"]]  # unique floats are measurements, not ids


def test_identifier_needs_enough_rows():
    assert by_code(run([col("id", "integer", total=5, distinct=5, unique=True)], row_count=5), "IDENTIFIER_COLUMN") == []


def test_skew_uses_moment_skewness_from_values():
    right = [1.0] * 30 + [2.0] * 20 + [3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 25.0, 40.0, 80.0]
    result = run([col("income")], {"income": right})
    skew = by_code(result, "SKEWED_DISTRIBUTION")
    assert [s["columns"] for s in skew] == [["income"]]
    assert "pull the average up" in skew[0]["title"]
    assert skew[0]["evidence"]["skewness"] > 1


def test_no_skew_claim_for_coarse_ratings_or_symmetric_data():
    ratings = [3, 4, 4, 5, 5, 5] * 20  # mean > median only because the median is a whole number
    assert by_code(run([col("rating", "integer", distinct=3)], {"rating": ratings}), "SKEWED_DISTRIBUTION") == []
    symmetric = [float(i) for i in range(100)]
    assert by_code(run([col("x")], {"x": symmetric}), "SKEWED_DISTRIBUTION") == []


def test_date_range():
    result = run([col("day", "date", stats={"min_date": "2024-01-01", "max_date": "2024-12-31"})])
    assert by_code(result, "DATE_RANGE")[0]["title"] == "'day' runs from 2024-01-01 to 2024-12-31."


# ---------------------------------------------------------------- value rules

def test_outliers_tukey_fences():
    values = list(range(1, 21)) + [500]
    result = run([col("amount", "integer", total=21, distinct=21)], {"amount": values}, row_count=21)
    item = by_code(result, "OUTLIERS")[0]
    assert item["evidence"]["above_fence"] == 1
    assert item["evidence"]["below_fence"] == 0
    assert item["evidence"]["most_extreme"] == 500
    assert item["severity"] == "medium"  # 1 of 21 is more than 1%
    assert "1 of 21 examined" in item["title"]
    assert item["detail"].startswith("The other values lie between 1 and 20;")


def test_no_outliers_for_uniform_or_short_columns():
    assert by_code(run([col("x")], {"x": list(range(100))}), "OUTLIERS") == []
    assert by_code(run([col("x")], {"x": [1, 2, 3, 1000]}), "OUTLIERS") == []  # fewer than 8 values


def test_dominant_category():
    values = ["Morocco"] * 85 + ["France"] * 10 + ["Spain"] * 5
    result = run([col("country", "string", distinct=3)], {"country": values})
    item = by_code(result, "DOMINANT_CATEGORY")[0]
    assert item["evidence"]["top_value"] == "Morocco"
    assert "85%" in item["title"]
    balanced = ["a", "b"] * 50
    assert by_code(run([col("c", "string", distinct=2)], {"c": balanced}), "DOMINANT_CATEGORY") == []


def test_date_gap():
    start = date(2024, 1, 1)
    days = [start + timedelta(days=i) for i in range(30)] + [start + timedelta(days=i) for i in range(60, 90)]
    result = run([col("day", "date", total=60)], {"day": days}, row_count=60)
    gap = by_code(result, "DATE_GAP")[0]
    assert gap["evidence"]["gap_days"] == 31
    assert gap["evidence"]["gap_start"] == "2024-01-30"
    assert gap["evidence"]["typical_step_days"] == 1
    regular = [start + timedelta(days=7 * i) for i in range(20)]
    assert by_code(run([col("week", "date", total=20)], {"week": regular}, row_count=20), "DATE_GAP") == []


def test_correlation_wording_and_threshold():
    xs = list(range(50))
    ys = [2 * x + (x % 3) for x in xs]
    zs = [((x * 37) % 11) for x in xs]
    result = run([col("ads"), col("sales"), col("noise")], {"ads": xs, "sales": ys, "noise": zs}, row_count=50)
    corr = by_code(result, "CORRELATION")
    assert [c["columns"] for c in corr] == [["ads", "sales"]]
    assert "rise together" in corr[0]["title"]
    assert "does not show that one causes the other" in corr[0]["detail"]
    negative = run([col("a"), col("b")], {"a": xs, "b": [-v for v in xs]}, row_count=50)
    assert "opposite directions" in by_code(negative, "CORRELATION")[0]["title"]


def test_correlation_needs_ten_pairs():
    xs = list(range(9))
    assert by_code(run([col("a"), col("b")], {"a": xs, "b": xs}), "CORRELATION") == []


def test_group_difference():
    regions = ["North"] * 10 + ["South"] * 10
    revenue = [100.0] * 10 + [30.0] * 10
    result = run([col("region", "string", distinct=2), col("revenue")], {"region": regions, "revenue": revenue}, row_count=20)
    item = by_code(result, "GROUP_DIFFERENCE")[0]
    assert item["evidence"]["highest_group"] == "North"
    assert item["evidence"]["lowest_group"] == "South"
    assert item["title"].startswith("Typical 'revenue' is 3.3x higher for 'North' (median 100)")
    assert "not proof of a cause" in item["detail"]


def test_group_difference_uses_medians_so_one_extreme_row_does_not_decide():
    regions = ["North"] * 10 + ["South"] * 10
    revenue = [50.0] * 9 + [5000.0] + [40.0] * 10  # a single extreme North row
    result = run([col("region", "string", distinct=2), col("revenue")], {"region": regions, "revenue": revenue}, row_count=20)
    assert by_code(result, "GROUP_DIFFERENCE") == []


def test_group_difference_skips_small_groups_and_non_positive_means():
    regions = ["North"] * 10 + ["South"] * 4
    small = run([col("region", "string", distinct=2), col("v")], {"region": regions, "v": [10.0] * 10 + [1.0] * 4})
    assert by_code(small, "GROUP_DIFFERENCE") == []
    signed = run([col("g", "string", distinct=2), col("v")],
                 {"g": ["a"] * 10 + ["b"] * 10, "v": [5.0] * 10 + [-5.0] * 10})
    assert by_code(signed, "GROUP_DIFFERENCE") == []


def test_columns_without_values_skip_value_rules():
    result = run([col("amount", "integer", total=21, distinct=21)], {}, row_count=21)
    assert by_code(result, "OUTLIERS") == []


# ---------------------------------------------------------------- ordering, limits, determinism

def test_items_are_sorted_by_severity_and_capped():
    columns = [col(f"c{i}", nulls=5 + i) for i in range(40)]
    result = run(columns + [col("empty", nulls=100)])
    severities = [item["severity"] for item in result["items"]]
    order = {"high": 0, "medium": 1, "info": 2}
    assert severities == sorted(severities, key=order.get)
    assert result["items"][0]["code"] == "EMPTY_COLUMN"
    assert len(result["items"]) == MAX_INSIGHTS
    assert result["truncated"] is True
    assert all("_rank" not in item for item in result["items"])


def test_time_budget_marks_result_partial():
    ticks = itertools.count(0, 100)  # each clock read advances 100 s
    xs = list(range(50))
    result = run([col("a"), col("b")], {"a": xs, "b": xs}, row_count=50, clock=lambda: next(ticks))
    assert result["partial"] is True
    assert by_code(result, "CORRELATION") == []


def test_sample_indices_are_even_and_deterministic():
    assert sample_indices(10) == list(range(10))
    picked = sample_indices(1_000_000)
    assert len(picked) == SAMPLE_ROWS
    assert picked[0] == 0 and picked[1] == 50 and picked[-1] == 999_950
    assert picked == sample_indices(1_000_000)


def test_sampled_flag():
    result = run([col("a")], {"a": [1.0] * 10}, row_count=1000, rows_examined=10)
    assert result["sampled"] is True and result["rows_examined"] == 10
    assert run([col("a")], {"a": [1.0] * 10}, row_count=10)["sampled"] is False


def test_end_to_end_from_ingested_csv_is_deterministic_and_json_safe():
    lines = ["order_id,region,amount,discount,day"]
    for i in range(60):
        region = "North" if i % 3 else "South"
        amount = 900.0 if i == 59 else (40.0 if region == "North" else 12.0) + (i % 5)
        discount = "" if i % 4 == 0 else str(amount / 10)
        lines.append(f"{i + 1},{region},{amount},{discount},2024-01-{(i % 28) + 1:02d}")
    result = ingest_csv(("\n".join(lines) + "\n").encode())
    columns = [
        {
            "name": c.name, "inferred_type": c.inferred_type, "total_count": c.total_count,
            "null_count": c.null_count, "null_ratio": c.null_ratio, "distinct_count": c.distinct_count,
            "is_unique": c.is_unique, "stats": {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in c.stats.items()},
        }
        for c in result.profile.columns
    ]
    values = {name: [row[name] for row in result.records] for name in (c["name"] for c in columns)}
    first = generate_insights(columns, values, row_count=60, duplicate_rows=0)
    second = generate_insights(columns, values, row_count=60, duplicate_rows=0)
    assert first == second
    json.dumps(first)  # serializable as returned
    found = set(codes(first))
    assert {"IDENTIFIER_COLUMN", "MISSING_VALUES", "OUTLIERS", "GROUP_DIFFERENCE", "DATE_RANGE"} <= found
    assert all(item["severity"] in ("high", "medium", "info") for item in first["items"])


def test_many_far_values_are_described_as_a_separate_group_not_errors():
    values = [100.0 + (i % 10) for i in range(80)] + [300.0 + (i % 10) for i in range(20)]  # 20% at a second level
    result = run([col("price")], {"price": values})
    assert by_code(result, "OUTLIERS") == []
    group = by_code(result, "SEPARATE_VALUE_GROUP")[0]
    assert group["severity"] == "info"
    assert "separate group of high values: 20%" in group["title"]
    assert "mixes different kinds of rows" in group["detail"]


def test_group_difference_ignores_median_flips_on_discrete_values():
    groups = ["a"] * 20 + ["b"] * 20
    b = [5] * 11 + [10] * 9  # median 5, mean 7.25
    a = [10] * 11 + [5] * 9  # median 10, mean 7.75
    result = run([col("g", "string", distinct=2), col("discount")], {"g": groups, "discount": a + b}, row_count=40)
    assert by_code(result, "GROUP_DIFFERENCE") == []


# ---------------------------------------------------------------- numbers stored as text

def test_numbers_stored_as_text_are_reported():
    values = [str(i) for i in range(18)] + ["1,200", "12 kg"]  # 18 of 20 parse as numbers
    result = run([col("price", "string", total=20, distinct=20)], {"price": values}, row_count=20)
    item = by_code(result, "NUMBERS_AS_TEXT")[0]
    assert item["severity"] == "medium"
    assert item["evidence"]["numeric_share"] == 0.9
    assert item["evidence"]["non_numeric_values"] == 2
    assert "'1,200'" in item["title"] and "'12 kg'" in item["title"]
    assert "90%" in item["title"]


def test_mostly_text_column_is_not_reported():
    values = [str(i) for i in range(10)] + [f"item {i}" for i in range(10)]  # 50% numbers
    assert by_code(run([col("c", "string", total=20, distinct=20)], {"c": values}), "NUMBERS_AS_TEXT") == []


def test_nan_and_inf_do_not_count_as_numbers():
    values = [str(i) for i in range(8)] + ["nan", "inf", "-inf", "NaN"]  # only 8 of 12 are real numbers
    assert by_code(run([col("c", "string", total=12, distinct=12)], {"c": values}), "NUMBERS_AS_TEXT") == []


def test_fully_numeric_text_and_small_columns_are_not_reported():
    codes = [f"{i:05d}" for i in range(20)]  # postal codes: all parse, nothing blocks them
    assert by_code(run([col("zip", "string", total=20, distinct=20)], {"zip": codes}), "NUMBERS_AS_TEXT") == []
    few = [str(i) for i in range(8)] + ["x"]  # only 9 non-empty values
    assert by_code(run([col("c", "string", total=9, distinct=9)], {"c": few}), "NUMBERS_AS_TEXT") == []


def test_empty_strings_are_ignored_and_examples_are_capped():
    values = [str(i) for i in range(40)] + ["", "", ""] + ["a1", "b2", "c3", "d4"]
    item = by_code(run([col("c", "string", total=47, distinct=44)], {"c": values}), "NUMBERS_AS_TEXT")[0]
    assert item["evidence"]["values_checked"] == 44
    assert item["evidence"]["non_numeric_values"] == 4
    assert item["title"].count("'") == 2 + 3 * 2  # the column name plus three examples


def test_single_blocking_value_reads_correctly_and_examples_stay_unambiguous():
    values = [str(i) for i in range(20)] + ["ABC12"]
    item = by_code(run([col("zip", "string", total=21, distinct=21)], {"zip": values}), "NUMBERS_AS_TEXT")[0]
    assert "the value 'ABC12' stops it from being treated as numeric" in item["title"]
    many = [str(i) for i in range(20)] + ["1,200", "12 kg"]
    item = by_code(run([col("p", "string", total=22, distinct=22)], {"p": many}), "NUMBERS_AS_TEXT")[0]
    assert item["evidence"]["examples"] == "1,200 | 12 kg"
    assert "2 values such as '1,200' and '12 kg' stop it" in item["title"]


# ---------------------------------------------------------------- lessons from real public datasets

def test_no_ratio_between_groups_for_columns_that_can_be_negative():
    # Seattle weather: temperatures in Celsius have an arbitrary zero, so "17.7x warmer" is meaningless.
    weather = ["sun"] * 10 + ["snow"] * 10
    # Both group medians and means are positive; the column still has a negative day (in 'sun').
    temp = [10.0, 11.0, 12.0, 10.5, 11.5, 12.5, 10.0, 11.0, 12.0, -2.0] + [0.6, 0.5, 0.7, 0.6, 0.6, 0.6, 0.4, 0.8, 0.6, 0.6]
    result = run([col("weather", "string", distinct=2), col("temp_min")], {"weather": weather, "temp_min": temp}, row_count=20)
    assert by_code(result, "GROUP_DIFFERENCE") == []


def test_small_counts_are_not_called_outliers():
    # tips.csv party size / taxi passengers: a party of 6 is ordinary, not "unusually high".
    size = [2] * 150 + [3] * 40 + [4] * 35 + [1] * 4 + [5] * 5 + [6] * 4
    result = run([col("size", "integer", total=238, distinct=6)], {"size": size}, row_count=238)
    assert by_code(result, "OUTLIERS") == [] and by_code(result, "SEPARATE_VALUE_GROUP") == []


def test_skew_needs_a_visible_gap_between_mean_and_median():
    # tips.csv 'tip': skewness passes but mean 3.0 vs median 2.9 pulls nothing in practice.
    tips = [2.9] * 60 + [2.0, 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 3.0, 3.1, 3.2, 3.3] + [10.0, 9.0]
    result = run([col("tip")], {"tip": tips})
    assert by_code(result, "SKEWED_DISTRIBUTION") == []
    # A zero median (precipitation: most days dry) still reports a real skew.
    rain = [0.0] * 60 + [0.3, 0.5, 1.0, 2.0, 3.0, 5.0, 8.0, 13.0, 21.0, 34.0, 55.0, 0.8]
    assert by_code(run([col("rain")], {"rain": rain}), "SKEWED_DISTRIBUTION") != []


def test_a_single_typo_among_few_price_levels_is_still_an_outlier():
    prices = [9.99] * 20 + [19.99] * 15 + [29.99] * 10 + [999.0]
    item = by_code(run([col("price", total=46, distinct=4)], {"price": prices}, row_count=46), "OUTLIERS")[0]
    assert item["evidence"]["above_fence"] == 1
    assert item["evidence"]["most_extreme"] == 999.0
    assert item["detail"].startswith("The other values lie between 9.99 and 29.99;")


# ---------------------------------------------------------------- lessons from business datasets (rule set 1.3)

def test_unique_measurements_are_not_called_identifiers():
    # Apple stock: daily trading volume is unique by chance, not an id.
    volume = [52_000_000 + (i * 7_919_113) % 40_000_000 for i in range(50)]
    assert by_code(run([col("volume", "integer", total=50, distinct=50, unique=True)], {"volume": volume}, row_count=50),
                   "IDENTIFIER_COLUMN") == []
    # Near-sequential integers and id-like names are still identifiers.
    orders = list(range(100_001, 100_051))
    assert by_code(run([col("order_no", "integer", total=50, distinct=50, unique=True)], {"order_no": orders}, row_count=50),
                   "IDENTIFIER_COLUMN") != []
    ids = [83_000 + (i * 977) % 9_000 for i in range(50)]
    assert by_code(run([col("customer_id", "integer", total=50, distinct=50, unique=True)], {"customer_id": ids}, row_count=50),
                   "IDENTIFIER_COLUMN") != []


def test_placeholder_code_is_reported_and_not_used_as_a_quantity():
    # Bank marketing: pdays = 999 means "never contacted".
    pdays = [999] * 90 + [3, 6, 4, 2, 10, 12, 5, 7, 1, 27]
    outcome = ["nonexistent"] * 90 + ["success"] * 10
    result = run([col("outcome", "string", distinct=2), col("pdays", "integer", distinct=11)],
                 {"outcome": outcome, "pdays": pdays})
    item = by_code(result, "PLACEHOLDER_VALUE")[0]
    assert item["evidence"]["value"] == 999 and item["evidence"]["rows"] == 90
    assert "'pdays' uses 999 in 90% of filled rows" in item["title"]
    assert by_code(result, "GROUP_DIFFERENCE") == []


def test_values_piled_up_at_the_maximum_are_reported_as_a_cap():
    # California housing: median_house_value is capped at 500,001.
    values = [50_000.0 + i * 1_500 for i in range(300)] + [500_001.0] * 30
    item = by_code(run([col("house_value", total=330, distinct=301)], {"house_value": values}, row_count=330), "CAPPED_VALUE")[0]
    assert item["evidence"]["value"] == 500_001 and item["evidence"]["rows"] == 30
    assert "30 rows" in item["title"] and "500,001" in item["title"]
    # A maximum that occurs once is not a cap; zeros piling at the minimum are not either.
    spread = [float(i) for i in range(300)]
    assert by_code(run([col("x", total=300, distinct=300)], {"x": spread}, row_count=300), "CAPPED_VALUE") == []
    rain = [0.0] * 200 + [float(i) for i in range(1, 101)]
    assert by_code(run([col("rain", total=300, distinct=101)], {"rain": rain}, row_count=300), "CAPPED_VALUE") == []


def test_one_group_difference_per_numeric_column():
    # Telco: three add-on columns all split 'totalcharges' the same way.
    n = 60
    charges = [4000.0 + i for i in range(30)] + [500.0 + i for i in range(30)]
    cols = [col("charges")] + [col(c, "string", distinct=2) for c in ("backup", "protection", "support")]
    groups = ["Yes"] * 30 + ["No internet"] * 30
    vals = {"charges": charges, "backup": groups, "protection": groups, "support": groups}
    assert len(by_code(run(cols, vals, row_count=n), "GROUP_DIFFERENCE")) == 1


def test_near_sequential_integers_are_identifiers_even_without_an_id_name():
    rows = list(range(1_000, 1_050))
    column = col("ticket", "integer", total=50, distinct=50, unique=True, stats={"min": 1_000, "max": 1_049})
    assert by_code(run([column], {"ticket": rows}, row_count=50), "IDENTIFIER_COLUMN") != []
    sparse = col("volume", "integer", total=50, distinct=50, unique=True, stats={"min": 1_000, "max": 9_000_000})
    assert by_code(run([sparse], {"volume": rows}, row_count=50), "IDENTIFIER_COLUMN") == []


def test_no_group_ratio_for_class_codes():
    # Titanic: pclass (1, 2, 3) is a code; "3.0x higher for Third than First" means nothing.
    cls = ["First"] * 20 + ["Second"] * 20 + ["Third"] * 20
    pclass = [1] * 20 + [2] * 20 + [3] * 20
    result = run([col("class", "string", distinct=3), col("pclass", "integer", distinct=3)],
                 {"class": cls, "pclass": pclass}, row_count=60)
    assert by_code(result, "GROUP_DIFFERENCE") == []


# ---------------------------------------------------------------- lessons from random public files (rule set 1.4)

def test_free_text_is_not_an_identifier():
    # Horoscope: every 'description' is a different sentence; that is text, not a key.
    sentences = [f"You will meet someone new on day {i} and it will go well." for i in range(30)]
    text_col = col("description", "string", total=30, distinct=30, unique=True,
                   stats={"min_length": 50, "max_length": 60, "avg_length": 55.0})
    assert by_code(run([text_col], {"description": sentences}, row_count=30), "IDENTIFIER_COLUMN") == []
    # Short labels and codes, even with a space, still are identifiers.
    label = col("bigram", "string", total=30, distinct=30, unique=True,
                stats={"min_length": 8, "max_length": 20, "avg_length": 12.0})
    labels = ["data science", "machine learning", "deep learning"] + [f"term {i}" for i in range(27)]
    assert by_code(run([label], {"bigram": labels}, row_count=30), "IDENTIFIER_COLUMN") != []
    sku = col("sku", "string", total=30, distinct=30, unique=True,
              stats={"min_length": 64, "max_length": 64, "avg_length": 64.0})
    hashes = [f"{i:064x}" for i in range(30)]
    assert by_code(run([sku], {"sku": hashes}, row_count=30), "IDENTIFIER_COLUMN") != []


def test_no_group_difference_from_many_tiny_groups():
    # Horoscope: lucky numbers 1-99 split over 18 lucky times of 5 rows each. The highest and
    # lowest of 18 tiny groups always differ a lot by chance.
    groups, numbers = [], []
    pattern = [37, 52, 45, 61, 40]
    for g in range(18):
        groups += [f"{g}pm"] * 5
        numbers += pattern
    groups += ["12am"] * 5 + ["9am"] * 5
    numbers += [70, 75, 78, 85, 90] + [10, 12, 14, 16, 20]
    cols = [col("lucky_time", "string", distinct=20), col("lucky_number", "integer", distinct=60)]
    result = run(cols, {"lucky_time": groups, "lucky_number": numbers}, row_count=len(groups))
    assert by_code(result, "GROUP_DIFFERENCE") == []


def test_a_clear_group_difference_with_enough_rows_is_still_reported():
    groups = ["North"] * 40 + ["South"] * 40 + ["East"] * 40
    revenue = [100.0 + i for i in range(40)] + [300.0 + i for i in range(40)] + [150.0 + i for i in range(40)]
    cols = [col("region", "string", distinct=3), col("revenue", distinct=120)]
    item = by_code(run(cols, {"region": groups, "revenue": revenue}, row_count=120), "GROUP_DIFFERENCE")[0]
    assert item["evidence"]["highest_group"] == "South" and item["evidence"]["lowest_group"] == "North"


def test_small_samples_need_far_out_values_to_be_outliers():
    # A 20-row embedding dimension: one value just past the 1.5 x IQR fence is ordinary noise.
    dim = [-0.21, -0.15, -0.12, -0.1, -0.08, -0.05, -0.03, -0.01, 0.0, 0.02,
           0.03, 0.05, 0.06, 0.08, 0.1, 0.11, 0.13, 0.15, 0.18, 0.42]
    assert by_code(run([col("c_10", distinct=20)], {"c_10": dim}, row_count=20), "OUTLIERS") == []
    # A typo in a small column is still caught.
    prices = [9.99, 10.5, 11.0, 12.0, 9.5, 10.0, 11.5, 12.5, 10.25, 11.25,
              9.75, 10.75, 11.75, 12.25, 10.1, 11.1, 12.1, 9.9, 10.9, 999.0]
    item = by_code(run([col("price", distinct=20)], {"price": prices}, row_count=20), "OUTLIERS")[0]
    assert item["evidence"]["most_extreme"] == 999.0


def test_years_are_written_without_thousands_separators():
    years = [2013, 2014, 2015, 2016] * 10 + [2012, 2011, 2010, 2009] * 3 + [1993]
    item = by_code(run([col("dob_year", "integer", distinct=9)], {"dob_year": years}, row_count=53), "OUTLIERS")[0]
    assert "the most extreme is 1993." in item["title"]
    assert "1,993" not in item["title"] + item["detail"]


def test_numbers_near_one_keep_four_significant_digits():
    assert fmt_number(1.00369) == "1.004"
    assert fmt_number(0.99007) == "0.9901"
    assert fmt_number(3274.04) == "3,274"
    assert fmt_number(156.759) == "156.8"
