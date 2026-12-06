# munic_risk_panel

The disaster-risk instruments municipalities report in the four MUNIC
editions with a risk module (2013, 2017, 2020, 2025), and the extreme-rain
shock between consecutive editions (idea 0036). The rules are fixed in
`src/terrain/builds/munic_risk_panel.py`, set on 2026-12-06 before any answer
was read by shock.

Built from the acquire `munic_risk` (IBGE MUNIC base files),
`municipalities` (the 7-digit codes) and `rain_exposure`
(`rain_monthly.parquet`). Not split by half: explore scripts restrict to the
exploration half. Written to `data/derived/munic_risk_panel/<hash>/`, where
`<hash>` is `content_hash` of the input SHA-256s and the code of the build and
`terrain.ods`.

## The instruments

24 items asked in all four editions, in four groups.

| Group | Items | 2013 columns | 2017 | 2020 and 2025 |
| --- | --- | --- | --- | --- |
| planning | `pd_flood`, `luos_flood`, `law_flood`, `pd_slide`, `luos_slide`, `law_slide`, `pmrr`, `geotech_chart` | A183-A190 | MGRD171-178 | MGRD171-178 |
| flood | `flood_map`, `flood_relocation`, `flood_control`, `flood_contingency`, `flood_engineering`, `flood_warning`, `flood_register` | A196-A202 | MGRD181-187 | MGRD181-187 |
| slide | `slide_map`, `slide_relocation`, `slide_control`, `slide_contingency`, `slide_engineering`, `slide_warning`, `slide_register` | A206-A212 | MGRD191-197 | MGRD201-207 |
| structures | `compdec` (municipal civil-defence unit), `nudec` (community civil-defence groups) | A221, A225 | MGRD202, 203 | MGRD212, 213 |

Planning: master plan (`pd`), land-use law (`luos`) or a specific law that
provides for preventing floods or landslides; the Plano Municipal de Redução
de Riscos (`pmrr`); the geotechnical chart of fitness for urbanisation.
Flood and slide management: risk mapping, a housing programme to relocate
low-income people from risk areas, control of occupation of susceptible
areas, a contingency plan, engineering projects, an early-warning system, a
risk register.

## Coding

- "Sim" is held (`true`), "Não" not held (`false`); "Recusa", "Não
  informou", "Não sabe" and "Não sabe informar" are null (`how` =
  `unknown`).
- 2013 and 2017 ask a group's items only after a filter. A skipped item
  ("Não aplicável", "-" or empty) is coded by its filter:
  - 2013 planning: A182 "Nenhum instrumento", not held.
  - 2013 flood and slide: A195 and A205 "Não sabe informar", not held. Those
    filters offer only "Sim" and "Não sabe informar" (and a refusal), so the
    second is the only negative. They mark 3,728 and 4,393 towns, close to
    2017's "Nenhum" boxes (3,311 and 3,979).
  - 2013 structures: A219 "Não", not held.
  - 2017: the group's "Nenhum" box (MGRD179, MGRD188, MGRD198, MGRD204),
    not held; the structures' "Não sabe" box (MGRD205), null.
  - 2025 structures: "Nenhuma das citadas" (MGRD215), not held; "Não sabe
    informar" (MGRD216), null.
- 2013 codes have six digits (no check digit); each is matched to the one
  municipality whose code starts with them.

## munic_risk_items.parquet

One row per municipality, edition and item, sorted by `cd_ibge`, `edition`,
`item`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | 7-digit IBGE code |
| `edition` | Int32 | 2013, 2017, 2020 or 2025 |
| `item` | text | the item name above |
| `group` | text | planning, flood, slide or structures |
| `answer_raw` | text | the cell as published |
| `held` | Boolean | see Coding; null if unknown |
| `how` | text | `answer`, `filter_none`, `filter_unknown`, `unknown`, `unexplained_skip` or `unparseable` |

## munic_risk_changes.parquet

One row per municipality in both editions of a consecutive pair (2013 to
2017, 2017 to 2020, 2020 to 2025), keyed by the later edition, sorted by
`cd_ibge`, `edition`.

| Column | Type | Meaning |
| --- | --- | --- |
| `cd_ibge` | text | |
| `edition`, `prev_edition` | Int32 | the later and the earlier edition |
| `items_valid` | Int32 | items known (not null) at both editions, 0 to 24 |
| `held_prev`, `held_now` | Int32 | of those, held at the earlier and at the later edition |
| `n_new` | Int32 | of those, held at the later edition and not at the earlier one |
| `n_lost` | Int32 | of those, held at the earlier edition and not at the later one |
| `any_new` | Boolean | `n_new` > 0; null when `items_valid` is 0 |
| `window_start`, `window_end` | text | `YYYY-MM`: January of the year after the earlier edition to December of the year before the later one (2014-01 to 2016-12, 2018-01 to 2019-12, 2021-01 to 2024-12), so no month of a survey year is in a window |
| `window_months` | Int32 | 36, 24 or 48 |
| `p99_mm` | Float64 | the town's 99th percentile (linear interpolation) of its 360 monthly totals of 1981-2010, as in `rain_exposure` |
| `max_mm` | Float64 | the window's largest monthly total |
| `max_ratio` | Float64 | `max_mm` / `p99_mm`: the shock's intensity |
| `months_above_p99` | Int32 | window months strictly above `p99_mm` |
| `exposed` | Boolean | `months_above_p99` > 0 |

The rain columns are null for a town with a month without data in the
normal or the window.

## Checks (the build stops and uploads nothing)

- Each edition's sheet has the code column, all 24 item columns and the
  filter columns.
- Every code is one municipality of `municipalities`, once (row counts by
  category in the profile `munic_code`).
- For each edition and item, at most 1% of towns have a skip no filter
  explains or an answer outside the labels above (profile `munic_answer`).
- The rain months cover 1981-2010 and every window.

## Notes

Per edition: towns and answers by `how`. Per pair: towns in both, towns with
all 24 items known and with none, the window, towns exposed and towns
without rain data. No count of held instruments.

Dry run on the four national files (2026-12-06, both halves, codes against DTB
2024, counts only; a breach recorded in idea 0036, R-POSTHOC):
every code matched; no unexplained skip or unknown label. Answers by `how`:
2013 answer 51,117, filter_none 82,515, unknown 48; 2017 answer 53,068,
filter_none 80,312, filter_unknown 300; 2020 answer 131,064, unknown 2,616;
2025 answer 133,324, filter_unknown 356, unknown 24. Towns with all 24 items
known at both editions: 5,418 (2013-2017), 5,313 (2017-2020), 5,289
(2020-2025) of 5,570.
