"""Idea 0018's registered analysis (`terrain.registered.r0018`), on synthetic data only.

The world is made up inside the test: Rio Grande do Sul towns whose polling places are
flooded or dry, their votes by section, the results files and the TSE sections, in a
MemoryStore with synthetic sealed splits and manifests in a temporary folder. Nothing here
reads confirm/ data, sealed/ or GCS.
"""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import polars as pl
import pytest
import yaml

from terrain import confirm, parties
from terrain.registered.r0018 import analysis as A
from terrain.registered.r0018 import design as D
from terrain.storage import MemoryStore

REPO = Path(__file__).resolve().parents[1]
SPEC_FILE = REPO / "confirm" / "specs" / "0018-flood-blame.yaml"
PAP_FILE = REPO / "confirm" / "pap" / "0018-flood-blame.md"
DRAWS = 100
SEEDS = (0, 1, 2, 3, 4)
EFFECT = -0.15  # flooded places, mayor's party share, 2020 -> 2024
TURNOUT_EFFECT = -0.05
S4_EFFECT = 0.05
FIXED_TIME = (2024, 1, 1, 0, 0, 0)
ELECTION_CODE = {2016: 220, 2020: 426, 2024: 619}
ENV = {
    confirm.SHUFFLED: {
        "GITHUB_ACTIONS": "true",
        "GITHUB_WORKFLOW_REF": "o/r/.github/workflows/confirm-run.yml@refs/heads/main",
    },
    confirm.REAL: {
        "GITHUB_ACTIONS": "true",
        "GITHUB_WORKFLOW_REF": "o/r/.github/workflows/unblind.yml@refs/heads/main",
    },
}
N_TOWNS = 30
N_PLACES = 12


class Recording(MemoryStore):
    """A MemoryStore that logs every path read, and the moment of the assignment."""

    def __init__(self) -> None:
        super().__init__()
        self.log: list[str] = []

    def read_bytes(self, path: str) -> bytes:
        self.log.append(path)
        return super().read_bytes(path)

    def download(self, path: str, local_file: Path) -> None:
        self.log.append(path)
        super().download(path, local_file)


def split_csv(codes: list[str]) -> tuple[bytes, frozenset[str]]:
    half = {c: ("confirm" if i % 2 else "explore") for i, c in enumerate(codes)}
    data = ("code_ibge,half\n" + "".join(f"{c},{half[c]}\n" for c in codes)).encode()
    return data, frozenset(c for c in codes if half[c] == "confirm")


def _parquet(frame: pl.DataFrame) -> bytes:
    buf = io.BytesIO()
    frame.write_parquet(buf)
    return buf.getvalue()


def _zip(name: str, data: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(zipfile.ZipInfo(name, FIXED_TIME), data)
    return buf.getvalue()


def town_parties(ti: int) -> tuple[str, list[str], str]:
    """(2020 winner's party, 2024 mayoral parties, the 2024 party standing for the winner)."""
    if ti == 1:
        return "65", ["13", "22"], "13"  # PCdoB, federated with PT in 2024
    if ti == 2:
        return "17", ["44", "22"], "44"  # PSL, merged into União Brasil
    if ti == 3:
        return "15", ["13", "22"], ""  # the winner's party does not run in 2024
    return "15", ["15", "22"], "15"


def n_flooded(ti: int) -> int:
    return 0 if ti % 10 == 9 else 3  # towns 9, 19, 29 have no flooded place


class World:
    def __init__(self, seed: int, manifests: Path, general: bool = True) -> None:
        rng = np.random.default_rng(seed)
        self.rs = [str(4_300_001 + i) for i in range(N_TOWNS)]
        amazon = [str(1_500_001 + i) for i in range(10)]
        other = [str(3_500_001 + i) for i in range(10)]
        self.split, amazon_c = split_csv(amazon)
        self.split_rest, rest_c = split_csv(self.rs + other)
        self.confirm_half = amazon_c | rest_c
        self.store = Recording()
        self.store.create(confirm.SPLIT_PATH, self.split)
        self.store.create(confirm.SPLIT_PATH_NON_AMAZON, self.split_rest)
        places, sections, votes, general_rows = [], [], {y: [] for y in ELECTION_CODE}, {}
        results = {y: [] for y in ELECTION_CODE}
        general_rows = {2022: [], 2026: []}
        for ti, code in enumerate(self.rs):
            sg = f"{80001 + ti:05d}"
            w20, parties24, target24 = town_parties(ti)
            k = n_flooded(ti)
            base20 = float(rng.uniform(0.3, 0.5))
            base16 = float(rng.uniform(0.3, 0.5))
            pres = float(rng.uniform(0.3, 0.5))
            # counted votes: who wins
            for y, rows in (
                (2016, [("45", 600), ("12", 400)]),
                (2020, [(w20, 600), ("45", 300), ("12", 100)]),
                (2024, [(p, 500 - 10 * j) for j, p in enumerate(parties24)]),
            ):
                for j, (party, v) in enumerate(rows):
                    results[y].append(
                        {
                            "cd_ibge": code,
                            "cd_eleicao": str(ELECTION_CODE[y]),
                            "nr_turno": "1",
                            "cd_cargo": "11",
                            "sq_candidato": f"{y}{ti:03d}{j}",
                            "nr_partido": party,
                            "qt_votos_nominais_validos": str(v),
                            "nr_federacao": ("1" if party in ("13", "65") else "-1")
                            if y == 2024
                            else None,
                        }
                    )
            for i in range(N_PLACES + 1):
                basin = i < N_PLACES
                flooded = basin and i < k
                pid = f"t{ti}p{i}"
                y_noise = {y: float(rng.normal(0, 0.02)) for y in ELECTION_CODE}
                inc20 = base20 + y_noise[2020]
                inc24 = inc20 + EFFECT * flooded + y_noise[2024]
                old16 = base16 + y_noise[2016]
                old20 = old16 + float(rng.normal(0, 0.02))
                cast = {2016: 300, 2020: 300, 2024: 300 + int(400 * TURNOUT_EFFECT * flooded)}
                for y in ELECTION_CODE:
                    if y == 2016 and i == N_PLACES - 1:
                        continue  # not in the 2016 panel
                    local = 1000 + i + (y - 2016)
                    places.append(
                        {
                            "ano": y,
                            "cd_ibge": code,
                            "sg_ue": sg,
                            "nr_zona": 1,
                            "nr_local_votacao": local,
                            "panel_id": pid,
                            "lat": -30.0,
                            "long": -51.0,
                            "conf_dist_km": 0.0,
                            "in_basin": basin,
                            "flooded": flooded,
                            "flooded_100m": basin and i < k + 1,
                            "flooded_ada": flooded,
                        }
                    )
                    moved = y == 2024 and i == 0 and ti % 2 == 1
                    sections.append(
                        {
                            "ano": y,
                            "cd_ibge": code,
                            "sg_ue": sg,
                            "nr_zona": 1,
                            "nr_secao": 1 + i,
                            "nr_local_votacao": local,
                            "qt_eleitor": 400,
                            "nr_local_votacao_original": 77 if moved else None,
                        }
                    )
                    valid = cast[y] - 20
                    if y == 2016:
                        split = [("45", old16), ("12", None)]
                    elif y == 2020:
                        split = [(w20, inc20), ("45", old20), ("12", None)]
                    else:
                        lead = target24 or parties24[0]
                        split = [(lead, inc24), ("22", None)]
                    used = 0
                    for party, share in split:
                        n = valid - used if share is None else int(round(share * valid))
                        used += n
                        votes[y].append((code, y, local, party, n, "candidate"))
                    votes[y].append((code, y, local, "95", 10, "blank"))
                    votes[y].append((code, y, local, "96", 10, "null"))
                if basin:
                    for gy in (2022, 2026):
                        gpres = pres + (S4_EFFECT * flooded if gy == 2026 else 0.0)
                        for cargo, number, share in (
                            (1, "13", gpres),
                            (3, "45" if gy == 2022 else "15", 0.4),
                        ):
                            n = int(round(share * 280))
                            general_rows[gy] += [
                                (sg, 1, 1 + i, cargo, number, n),
                                (sg, 1, 1 + i, cargo, "22", 280 - n),
                                (sg, 1, 1 + i, cargo, "95", 20),
                            ]
            # A supplementary mayoral election in one town: ignored (not the main code).
            if ti == 5:
                votes[2024].append((code, 2024, 1000 + 8, "15", 999, "candidate"))
        # Other states' federation pairs (the file is national): PV and PCdoB with PT.
        for party in ("43", "65"):
            results[2024].append(
                {
                    "cd_ibge": "3500001",
                    "cd_eleicao": "619",
                    "nr_turno": "1",
                    "cd_cargo": "11",
                    "sq_candidato": f"x{party}",
                    "nr_partido": party,
                    "qt_votos_nominais_validos": "5",
                    "nr_federacao": "1",
                }
            )
        self.places = pl.DataFrame(places).with_columns(
            pl.col("ano").cast(pl.Int32),
            pl.col("nr_zona").cast(pl.Int32),
            pl.col("nr_local_votacao").cast(pl.Int32),
        )
        files = {}

        def put(path: str, data: bytes) -> dict:
            self.store.create(path, data)
            return {"path": path, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}

        fp = "data/derived/flood_places/abc/"
        files["flood_places"] = [
            put(fp + "flood_places.parquet", _parquet(self.places)),
            put(
                fp + "flood_sections.parquet",
                _parquet(
                    pl.DataFrame(sections, schema_overrides={"nr_local_votacao_original": pl.Int32})
                ),
            ),
        ]
        sv = "data/derived/section_votes/abc/"
        files["section_votes"] = []
        for y, rows in votes.items():
            frame = pl.DataFrame(
                rows,
                schema=[
                    "cd_ibge",
                    "ano_eleicao",
                    "nr_local_votacao",
                    "nr_votavel",
                    "qt_votos",
                    "vote_type",
                ],
                orient="row",
            ).with_columns(
                pl.lit(ELECTION_CODE[y]).alias("cd_eleicao"),
                pl.lit(1).alias("nr_turno"),
                pl.lit("11").alias("cd_cargo"),
                pl.lit("0001").alias("nr_zona"),
                pl.col("nr_votavel").cast(pl.Int64),
                pl.lit(False).alias("annulled_in_results"),
            )
            # the supplementary election's row
            frame = frame.with_columns(
                pl.when(pl.col("qt_votos") == 999)
                .then(ELECTION_CODE[y] + 50)
                .otherwise(pl.col("cd_eleicao"))
                .alias("cd_eleicao")
            )
            files["section_votes"].append(put(f"{sv}section_votes_{y}_RS.parquet", _parquet(frame)))
        tr = "data/derived/tse_results/abc/"
        files["tse_results"] = [
            put(f"{tr}candidate_votes_{y}.parquet", _parquet(pl.DataFrame(rows)))
            for y, rows in results.items()
        ]
        for name in ("flood_places", "section_votes", "tse_results"):
            (manifests / "build").mkdir(parents=True, exist_ok=True)
            (manifests / "build" / f"{name}.json").write_text(
                json.dumps({"dataset": name, "files": files[name]}), encoding="utf-8"
            )
        if general:
            gfiles = []
            head = (
                '"NR_TURNO";"CD_MUNICIPIO";"NR_ZONA";"NR_SECAO";"CD_CARGO";"NR_VOTAVEL";"QT_VOTOS"'
            )
            for gy, rows in general_rows.items():
                lines = [head] + [
                    f'"1";"{sg}";"{z}";"{s}";"{c}";"{n}";"{v}"' for sg, z, s, c, n, v in rows
                ]
                lines.append('"1";"80001";"1";"999";"1";"13";"50"')  # no 2024 section
                lines.append('"2";"80001";"1";"1";"1";"13";"50"')  # round 2: ignored
                csv_bytes = ("\n".join(lines) + "\n").encode("latin-1")
                gfiles.append(
                    put(
                        f"data/raw/tse/general_sections_rs/2026-12-05/votacao_secao_{gy}_RS.zip",
                        _zip(f"votacao_secao_{gy}_RS.csv", csv_bytes),
                    )
                )
            (manifests / "acquire").mkdir(parents=True, exist_ok=True)
            (manifests / "acquire" / "tse_general_sections_rs.json").write_text(
                json.dumps({"files": gfiles}), encoding="utf-8"
            )
        self.manifests = manifests

    def run(self, mode: str, spec: confirm.Spec | None = None) -> dict:
        spec = spec or confirm.load_spec(spec_bytes())
        old = A.MANIFESTS
        A.MANIFESTS = self.manifests
        try:
            return confirm.run(
                spec,
                self.store,
                mode,
                hashlib.sha256(self.split).hexdigest(),
                ENV[mode],
                hashlib.sha256(self.split_rest).hexdigest(),
            )
        finally:
            A.MANIFESTS = old


def spec_bytes(draws: int = DRAWS, **overrides: object) -> bytes:
    raw = yaml.safe_load(SPEC_FILE.read_text(encoding="utf-8"))
    raw["inference"]["draws"] = draws
    raw.update(overrides)
    return yaml.safe_dump(raw).encode("utf-8")


def est(output: dict, name: str) -> dict:
    return next(e for e in output["results"]["estimates"] if e["name"] == name)


@pytest.fixture(scope="module", params=SEEDS)
def world(request, tmp_path_factory):
    w = World(request.param, tmp_path_factory.mktemp(f"m{request.param}"))
    w.real = w.run(confirm.REAL)
    w.shuffled = w.run(confirm.SHUFFLED)
    return w


# --- The real and shuffled runs


def test_real_run_finds_the_effect(world):
    h1 = est(world.real, "h1_flooded")
    assert h1["confirmatory"] is True
    assert h1["estimate"] == pytest.approx(EFFECT, abs=0.02)
    assert h1["p_value"] < 0.05
    assert h1["clustered_se"] > 0
    assert h1["q025"] < EFFECT < h1["q975"]
    assert sum(e["confirmatory"] for e in world.real["results"]["estimates"]) == 1


def test_real_secondaries(world):
    assert est(world.real, "placebo_flooded")["estimate"] == pytest.approx(0, abs=0.02)
    turnout = est(world.real, "s1_turnout")["estimate"]
    assert turnout == pytest.approx(TURNOUT_EFFECT, abs=0.01)
    assert est(world.real, "s3_flooded_ada")["estimate"] == pytest.approx(EFFECT, abs=0.02)
    # The 100 m flag adds one dry place per town, with no effect: diluted.
    assert EFFECT < est(world.real, "s2_flooded_100m")["estimate"] < 0
    assert est(world.real, "s4_pt_president")["estimate"] == pytest.approx(S4_EFFECT, abs=0.01)
    assert est(world.real, "s5_governor_party")["estimate"] == pytest.approx(0, abs=0.01)
    for label in ("explore", "both"):
        assert est(world.real, f"x_h1_flooded_{label}")["estimate"] == pytest.approx(
            EFFECT, abs=0.02
        )


def test_samples_follow_the_rules(world):
    c = world.real["results"]["counts"]
    conf_rs = [code for code in world.rs if code in world.confirm_half]
    eligible = [
        code
        for code in conf_rs
        if n_flooded(world.rs.index(code)) and town_parties(world.rs.index(code))[2]
    ]
    assert c["h1_flooded_towns"] == len(eligible)
    assert c["h1_flooded_units"] == N_PLACES * len(eligible)
    assert c["h1_flooded_flooded"] == 3 * len(eligible)
    # The placebo panel lacks the last place of each town (not in 2016).
    placebo = [code for code in conf_rs if n_flooded(world.rs.index(code))]
    assert c["placebo_flooded_units"] == (N_PLACES - 1) * len(placebo)
    assert c["general_data"] == 1
    assert c["s4_pt_president_sections_unlinked"] == 2  # one per year
    assert c["sections_moved_2024"] == sum(1 for code in conf_rs if world.rs.index(code) % 2 == 1)
    assert c["draws"] == DRAWS


def test_shuffled_run_finds_nothing(world):
    h1 = est(world.shuffled, "h1_flooded")
    assert abs(h1["estimate"]) < 0.05
    assert world.shuffled["pairs_flipped"] > 0
    assert world.shuffled["pairs"] == world.real["pairs"]
    assert (
        world.shuffled["results"]["counts"]["h1_flooded_units"]
        == world.real["results"]["counts"]["h1_flooded_units"]
    )


def test_runs_are_deterministic(world):
    assert world.run(confirm.REAL) == world.real
    assert world.run(confirm.SHUFFLED) == world.shuffled


def test_no_vote_is_read_before_the_assignment(tmp_path, monkeypatch):
    w = World(0, tmp_path)
    original = confirm.RunContext.assign

    def assign(self, *args, **kwargs):
        w.store.log.append("ASSIGN")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(confirm.RunContext, "assign", assign)
    w.run(confirm.SHUFFLED)
    at = w.store.log.index("ASSIGN")
    before = w.store.log[:at]
    assert all("flood_places" in p or p.startswith("sealed/split/") for p in before)
    assert any("section_votes" in p for p in w.store.log[at:])
    assert not any(p.startswith("sealed/outcomes/") for p in w.store.log)


def test_without_general_data_s4_s5_are_empty(tmp_path):
    w = World(1, tmp_path, general=False)
    out = w.run(confirm.REAL)
    for name in ("s4_pt_president", "s5_governor_party"):
        assert est(out, name)["estimate"] is None
    assert out["results"]["counts"]["general_data"] == 0


def test_a_changed_input_stops_the_run(tmp_path):
    w = World(2, tmp_path)
    path = tmp_path / "build" / "section_votes.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["files"][0]["sha256"] = "0" * 64
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(confirm.ConfirmError, match="SHA-256"):
        w.run(confirm.REAL)


# --- The specification and the plan


def test_the_registered_spec_loads_and_matches_the_analysis():
    spec = confirm.load_spec(SPEC_FILE.read_bytes())
    assert spec.analysis == A.ANALYSIS
    assert A.check_spec(dict(spec.raw)).draws == 2000
    assert spec.id == "0018-flood-blame"
    confirm.load_registered()
    assert A.ANALYSIS in confirm.ANALYSES and A.ANALYSIS in confirm.NATIONAL


def test_check_spec_refuses_other_settings():
    with pytest.raises(confirm.ConfirmError):
        A.check_spec(dict(confirm.load_spec(spec_bytes(draws=50)).raw))
    with pytest.raises(confirm.ConfirmError, match="predicted_sign"):
        A.check_spec(dict(confirm.load_spec(spec_bytes(predicted_sign="negative")).raw))
    raw = yaml.safe_load(spec_bytes())
    raw["params"]["ri_seed"] = 1
    with pytest.raises(confirm.ConfirmError, match="params"):
        A.check_spec(raw)


def test_the_plan_names_every_estimate():
    text = PAP_FILE.read_text(encoding="utf-8")
    names = [
        "h1_flooded",
        "placebo_flooded",
        "s1_turnout",
        "s2_flooded_100m",
        "s3_flooded_ada",
        "s4_pt_president",
        "s5_governor_party",
        "x_h1_flooded_explore",
        "x_h1_flooded_both",
        "x_placebo_flooded_explore",
        "x_placebo_flooded_both",
    ]
    for name in names:
        assert f"`{name}`" in text, name
    assert str(A.SEED) in text


# --- The design functions


def test_fe_ols_matches_pyfixest():
    import pyfixest as pf

    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        town = np.repeat(np.arange(25), 8)
        d = (rng.random(town.size) < 0.3).astype(float)
        y = 0.1 * d + rng.normal(0, 1, town.size) + town * 0.05
        fit = D.fe_ols(y, d, town)
        frame = pl.DataFrame({"y": y, "d": d, "town": town}).to_pandas()
        ref = pf.feols("y ~ d | town", data=frame, vcov={"CRV1": "town"})
        assert fit.b == pytest.approx(float(ref.coef()["d"]), rel=1e-9)
        assert fit.se == pytest.approx(float(ref.se()["d"]), rel=1e-6)


def test_within_town_draws_keep_the_count_per_town():
    town = np.repeat(np.arange(4), 5)
    d = np.tile([1.0, 0, 0, 0, 0], 4)
    y = d * 1.0
    draws = D.within_town_draws(y, d, town, 200, 7)
    assert np.isfinite(draws).all()
    assert np.allclose(draws, D.within_town_draws(y, d, town, 200, 7))
    # Each draw keeps one treated unit per town: b = (m - 0.8) / 3.2, m towns unchanged.
    allowed = {round((m - 0.8) / 3.2, 9) for m in range(5)}
    assert {round(float(b), 9) for b in draws} <= allowed
    assert D.ri_p(1.0, draws) == (1 + int(np.sum(np.abs(draws) >= 1.0 - 1e-12))) / 201


def test_no_variation_gives_nan():
    fit = D.fe_ols(np.ones(6), np.zeros(6), np.repeat([1, 2], 3))
    assert np.isnan(fit.b) and fit.towns == 0


def test_frozen_parties_match_terrain_parties():
    for number in range(10, 100):
        for a, b in ((2016, 2020), (2020, 2024), (2016, 2024)):
            assert D.successor(str(number), a, b) == parties.successor(str(number), a, b)
    pairs = [("13", "1"), ("65", "1"), ("43", "1"), ("45", "2"), ("23", "2"), ("15", "-1")]
    assert D.federation_groups(pairs) == parties.federation_groups(pairs)
    groups = D.federation_groups(pairs)
    assert D.target_parties("65", 2020, 2024, groups) == ["13", "43", "65"]
    assert D.target_parties("17", 2020, 2024, groups) == ["44"]
    assert D.target_parties("15", 2020, 2024, groups) == ["15"]


def test_winner_uses_the_deciding_round():
    rows = []
    for t, party, votes in (
        (1, "15", 500),
        (1, "13", 450),
        (1, "22", 50),
        (2, "15", 400),
        (2, "13", 600),
    ):
        rows.append(
            {
                "cd_ibge": "4300001",
                "cd_eleicao": "426",
                "nr_turno": str(t),
                "cd_cargo": "11",
                "sq_candidato": party,
                "nr_partido": party,
                "qt_votos_nominais_validos": str(votes),
            }
        )
    win = D.mayor_winners(pl.DataFrame(rows))
    assert win.to_dicts() == [{"cd_ibge": "4300001", "party": "13"}]
    cands = D.mayor_candidacies(pl.DataFrame(rows))
    assert sorted(cands["party"].to_list()) == ["13", "15", "22"]


def test_general_zip_reader(tmp_path):
    csv_text = (
        '"X";"NR_TURNO";"CD_MUNICIPIO";"NR_ZONA";"NR_SECAO";"CD_CARGO";"NR_VOTAVEL";"QT_VOTOS"\n'
        '"a";"1";"88013";"0001";"0010";"1";"13";"5"\n'
        '"a";"1";"88013";"1";"10";"6";"1234";"7"\n'
        '"a";"2";"88013";"1";"10";"1";"13";"9"\n'
    )
    path = tmp_path / "v.zip"
    path.write_bytes(_zip("votacao_secao_2022_RS.csv", csv_text.encode("latin-1")))
    out = A.read_general_zip(path, 2022)
    assert out.to_dicts() == [
        {"sg_ue": "88013", "nr_zona": 1, "nr_secao": 10, "cd_cargo": 1, "number": "13", "votes": 5}
    ]


def test_registered_module_reads_nothing_at_import():
    text = (REPO / "src" / "terrain" / "registered" / "r0018" / "analysis.py").read_text(
        encoding="utf-8"
    )
    top = [line for line in text.splitlines() if line and not line.startswith((" ", "#", '"', ")"))]
    assert not any("read_text(" in line or "read_bytes(" in line for line in top)
