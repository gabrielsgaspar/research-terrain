"""The ITR rules (terrain.itr) on made-up numbers."""

import polars as pl
import pytest

from terrain import itr
from terrain.builds.polling_place_tenure import BuildError


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Alta Floresta d'Oeste", "ALTA FLORESTA D OESTE"),
        ("ALTA FLORESTA D OESTE", "ALTA FLORESTA D OESTE"),
        ("Brasiléia", "BRASILEIA"),
        ("São João do Pau-d'Alho", "SAO JOAO DO PAU D ALHO"),
        ("  Acrelândia  ", "ACRELANDIA"),
        (None, ""),
    ],
)
def test_normalise_name(text, expected):
    assert itr.normalise_name(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1234.56", 1234.56),
        ("1.234,56", 1234.56),
        ("16,00", 16.0),
        ("-35,10", -35.1),
        ("-12.5", -12.5),
        ("", 0.0),
        ("-", 0.0),
        (" - ", 0.0),
        (None, 0.0),
        ("abc", None),
    ],
)
def test_amount(text, expected):
    frame = pl.DataFrame({"v": [text]}, schema={"v": pl.Utf8})
    got = frame.select(itr.amount("v")).item()
    assert got == (pytest.approx(expected) if expected is not None else None)


def flat(value, years=range(2007, 2026)):
    return dict.fromkeys(years, value)


def test_a_doubling_that_lasts_is_the_agreement_year():
    series = flat(100.0) | {y: 200.0 for y in range(2014, 2026)}
    assert itr.agreement_year(series) == 2014


def test_a_one_year_spike_is_not_an_agreement():
    series = flat(100.0) | {2014: 300.0}
    assert itr.agreement_year(series) is None


def test_below_the_jump_is_not_an_agreement():
    series = flat(100.0) | {y: 170.0 for y in range(2014, 2026)}
    assert itr.agreement_year(series) is None
    assert itr.agreement_year(series, jump=1.6) == 2014


def test_the_base_is_the_median_of_up_to_three_years():
    series = {2007: 100.0, 2008: 100.0, 2009: 1000.0, 2010: 100.0, 2011: 200.0, 2012: 200.0}
    # 2011: median(100, 1000, 100) = 100 -> 200 and 200 are at least 180 (a mean, 400, would
    # hide the jump); 2009's spike does not last
    assert itr.agreement_year(series) == 2011
    # 2008: one base year (2007) is enough
    assert itr.agreement_year({2007: 10.0, 2008: 30.0, 2009: 30.0}) == 2008


def test_zero_base_and_unknown_years_are_skipped():
    assert itr.agreement_year(flat(0.0) | {2015: 50.0, 2016: 50.0}) is None
    series = flat(100.0) | {2014: None, 2015: 250.0, 2016: 250.0}
    assert itr.agreement_year(series) == 2015  # 2014 unknown; 2015's base is 2012-2013
    assert itr.agreement_year(flat(100.0) | {2025: 300.0}) is None  # no 2026 to confirm


def test_october_2022_makes_2022_unknown_for_every_town():
    assert (2022, 10) in itr.UNPUBLISHED and itr.UNKNOWN_YEARS == frozenset({2022})
    months = [(2022, m) for m in range(1, 13) if m != 10]
    itr.check_months(months, 2022, 2022)  # the unpublished month is not missing
    s = sums([("AC", "X", y, m, 10.0, 1) for y in (2021, 2022) for m in range(1, 13)])
    t = towns([("AC", "X", y, m) for y in (2021, 2022) for m in range(1, 13)])
    assert itr.yearly(s, t, [2021, 2022]).select("year", "itr").rows() == [(2021, 120.0)]


def test_the_agreement_rule_skips_an_unknown_year():
    # a doubling in 2021 is confirmed by 2023, the next year with data
    series = flat(100.0) | {2021: 200.0, 2022: None, 2023: 200.0, 2024: 200.0}
    assert itr.agreement_year(series) == 2021
    # without the skip, 2022 cannot confirm 2021, and 2023's base (100, 200) hides the doubling
    assert itr.agreement_year(series, unknown=frozenset()) is None
    # a doubling in 2023 is judged against 2019-2021 (2022 skipped), and 2022 is never t
    series = flat(100.0) | {2021: 150.0, 2022: 900.0, 2023: 250.0, 2024: 250.0}
    # 2021 is below 180; 2023's base is median(100, 100, 150) = 100, and 2022's 900 is not read
    assert itr.agreement_year(series) == 2023
    assert itr.agreement_year(series, unknown=frozenset()) == 2022


def test_nothing_before_the_first_jump_year():
    assert itr.agreement_year({2006: 10.0, 2007: 30.0, 2008: 30.0}) is None


def test_check_months_names_the_missing():
    months = [(y, m) for y in (2020, 2021) for m in range(1, 13) if (y, m) != (2021, 8)]
    itr.check_months(months + [(2021, 8)], 2020, 2021)
    with pytest.raises(BuildError, match="1 months of 2020-2021: 2021-08"):
        itr.check_months(months, 2020, 2021)


def sums(rows):
    return pl.DataFrame(
        rows,
        schema={"uf": pl.Utf8, "name": pl.Utf8, "year": pl.Int64, "month": pl.Int64,
                "amount": pl.Float64, "n_rows": pl.UInt32},
        orient="row",
    )  # fmt: skip


def towns(rows):
    return pl.DataFrame(
        [r[:4] for r in rows],
        schema={"uf": pl.Utf8, "name": pl.Utf8, "year": pl.Int64, "month": pl.Int64},
        orient="row",
    )


def test_a_month_in_two_files_is_kept_once_when_they_agree():
    a = [("AC", "X", 2020, 1, 10.0, 2), ("AC", "X", 2020, 2, 5.0, 2)]
    b = [("AC", "X", 2020, 2, 5.004, 2)]
    kept, t, counts = itr.merge_months([("b.csv", sums(b), towns(b)), ("a.csv", sums(a), towns(a))])
    assert counts["months_twice"] == ["2020-02"]
    assert kept.height == 2
    assert counts["months"] == [(2020, 1), (2020, 2)]


def test_a_month_in_two_files_that_differ_is_a_conflict():
    a = [("AC", "X", 2020, 2, 5.0, 2)]
    b = [("AC", "X", 2020, 2, 6.0, 2)]
    _, _, counts = itr.merge_months([("a.csv", sums(a), towns(a)), ("b.csv", sums(b), towns(b))])
    assert counts["conflicts"] == [
        "2020-02 is in a.csv and b.csv with different ITR for 1 municipalities and 0 "
        "municipalities in one only"
    ]
    c = [("AC", "Y", 2020, 2, 0.0, 0)]
    _, _, counts = itr.merge_months(
        [("a.csv", sums(a), towns(a)), ("c.csv", sums(a), towns(a + c))]
    )
    assert counts["conflicts"] and "1 municipalities in one only" in counts["conflicts"][0]
    _, _, counts = itr.merge_months([("a.csv", sums(a), towns(a)), ("b.csv", sums(a), towns(a))])
    assert counts["conflicts"] == []


HEADER = "Município;UF;ANO;Mês;1º Decêndio;2º Decêndio;3º Decêndio;Item transferência;Transferência"


def write_tesouro(path, lines, *, header=HEADER):
    path.write_bytes(("\r\n".join([header, *lines]) + "\r\n").encode("latin-1"))
    return path


def test_read_file_sums_every_itr_row_and_counts_its_sub_labels(tmp_path):
    path = write_tesouro(
        tmp_path / "f.csv",
        [
            "Acrelândia;AC;2020;1;1,00;2,00;3,00;ITR;ITR",
            "Acrelândia;AC;2020;1;0;0;1.5;ITR;FUNDEB",
            "Acrelândia;AC;2020;1;;;-0,5;ITR;AJUSTE FUNDEB",
            "Acrelândia;AC;2020;1;9;9;9;FPM;FPM",
        ],
    )
    sums_, towns_, counts = itr.read_file(path, tmp_path, "f.csv")
    assert sums_.select("amount", "n_rows").rows() == [(7.0, 3)]
    assert towns_.height == 1
    assert counts["sub_labels"] == {"AJUSTE FUNDEB": 1, "FUNDEB": 1, "ITR": 1}
    assert counts["bad_period"] == 0 and counts["unread"] == 0
    assert itr.file_problems({"f.csv": counts}) == []


def test_read_file_without_a_sub_label_column(tmp_path):
    header = HEADER.rsplit(";", 1)[0]
    path = write_tesouro(tmp_path / "g.csv", ["X;AC;2018;5;1;1;1;ITR"], header=header)
    _, _, counts = itr.read_file(path, tmp_path, "g.csv")
    assert counts["sub_labels"] == {itr.NO_SUB: 1}
    assert itr.file_problems({"g.csv": counts}) == []


def test_file_problems_lists_every_problem_of_every_file(tmp_path):
    a = write_tesouro(
        tmp_path / "a.csv",
        [
            "X;AC;2020;13;1;1;1;FPM;FPM",
            "X;AC;2020;1;abc;1;1;ITR;ITR",
            "X;AC;2020;1;1;1;1;ITR;OUTRO",
        ],
    )
    b = write_tesouro(tmp_path / "b.csv", ["X;AC;2020;2;1;1;1;ITR;OUTRO"])
    per_file = {p.name: itr.read_file(p, tmp_path, p.name)[2] for p in (a, b)}
    assert itr.file_problems(per_file) == [
        "a.csv: 1 rows have no readable year or month",
        "a.csv: 1 ITR rows have an amount that cannot be read",
        "ITR sub-label 'OUTRO' is not in ['ITR', 'FUNDEB', 'AJUSTE FUNDEB']: 2 rows in 2 files",
    ]


def test_yearly_gives_zero_to_a_present_municipality_without_itr():
    s = sums([("AC", "X", 2020, m, 10.0, 2) for m in range(1, 13)])
    t = towns([("AC", n, 2020, m) for n in ("X", "Y") for m in range(1, 13)])
    t = pl.concat([t, towns([("AC", "Z", 2021, 1)])])
    out = itr.yearly(s, t, [2020]).sort("name")
    assert out.select("name", "itr").rows() == [("X", 120.0), ("Y", 0.0)]


def test_map_columns_takes_either_year_spelling_and_the_optional_sub_label():
    header = ["Município", "UF", "Ano", "Mês", "1º Decêndio", "2º Decêndio", "3º Decêndio"]
    header += ["Item transferência"]
    mapping = itr.map_columns(header, "f.csv")
    assert mapping["year"] == "Ano" and "sub" not in mapping
    with pytest.raises(BuildError, match=r"lacks columns for \['month'\]"):
        itr.map_columns([h for h in header if h != "Mês"], "f.csv")
