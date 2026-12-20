# Budget functions and subfunctions (Portaria MOG 42/1999)

`budget_functions_portaria42.json` is the official list of the 28 budget functions and
their subfunctions, the classification every municipality uses in its accounts
(`function_spending_panel` has one column per function).

- **Source.** The annex of Portaria MOG no 42 of 14 April 1999, in the consolidated version
  the Ministry of Planning publishes ("atualizada", with the changes up to Portaria SOF
  no 67 of 20 July 2012). The file's address, its SHA-256 and the day it was read
  (2026-12-20) are in the JSON.
- **How it was made.** By code from the downloaded file: one entry per line of the annex's
  table, code and name. Nobody chose or edited a name. The four footnotes of the annex are
  kept; an entry the annex marks as included, altered or excluded carries a `note`.
  Subfunctions marked excluded (601 to 604) stay in the file with their note, and users
  leave them out.
- **Counts.** 28 functions, 113 subfunction lines (109 in force).
- **Limit.** Changes after July 2012 are not in this version and were not checked.
  Function names have not changed; `function_spending_panel` reads the same 28 codes.
- **Use.** Idea 0051 builds its word list from these names (no label by a person or a
  model, decision 0022).
