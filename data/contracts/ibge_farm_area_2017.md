# ibge_farm_area_2017

Farm area per municipality from the Censo Agropecuário 2017 (IBGE, SIDRA table 6754). Idea 0017
uses it as the fixed denominator of ITR per hectare (planner's decision C, 2026-12-03, decided
by the planner under Gabriel's delegation of 2026-12-03). Generic acquirer
(`pipeline/acquire/ibge_farm_area_2017.py`, logic in `src/terrain/acquire.py`).

## Source

One request to the SIDRA API (the URL is in the catalog entry):

- variables 183 (number of agricultural establishments, "Unidades") and 184 (area of the
  establishments, "Hectares");
- period 2017, level N6 (every municipality);
- classifications 829 (tipologia), 221 (condição legal das terras), 12517 (grupos de atividade
  econômica) and 220 (grupos de área total), each at its Total.

The API answers HEAD with a 246-byte page, not the table, so the file is declared
`complete_by: get_length`: no HEAD is sent; the expected size is the GET's Content-Length, and
the file must have exactly that many bytes. With no HEAD there is no version to compare, so
every run downloads it again into a new dated folder.

## Files

Under `data/raw/ibge/farm_area_2017/<YYYY-MM-DD>/`: `censo_agro_2017_area.json`, the API's
answer as served.

## Format (checked 2026-12-03; counts only)

- A JSON array of 11,127 objects, 5,059,699 bytes. The first object is a header that names each
  key (for example `D1C` "Município (Código)", `D2C` "Variável (Código)", `V` "Valor", `MN`
  "Unidade de Medida"). The other 11,126 are one per municipality and variable.
- 5,563 municipalities (7-digit IBGE codes in `D1C`), each with both variables.
- `V` is a string. For the area it is a number in 5,557 municipalities and `"X"` (suppressed by
  IBGE for disclosure) in 6.

## Checks (the acquire stops and uploads nothing)

- The GET sends a Content-Length, and the file has exactly that many bytes.
- The file is a JSON array with at least 11,000 items.

The build that reads it (idea 0017's panel, a later pull request) treats `"X"` and anything
else that is not a number as missing and counts it.

## Personal identifiers

None: municipal totals.
