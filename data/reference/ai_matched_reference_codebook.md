# Matched reference for idea 0050 (`ai_matched_reference.json`)

**Not made yet.** The file appears when Gabriel runs
`scripts/aitext_matched_reference.py` on his machine and opens a PR with the result.

- **What it is.** 300 mayoral platforms of 2020 (exploration half, seed 20261220, first
  1,200 words), each written again by three models of 2024 from three providers, in two
  ways: *polish* (rewrite the text) and *expand* (list the proposals, then write a
  platform from the list without seeing the original).
- **Why.** The first reference (`ai_platform_reference.jsonl`) came from one model family
  and from prompts. Its verdict said little about other models. Here every model text has
  a human twin with the same content, so the words that differ are words of style.
- **What the file holds.** Counts only: the marker words, how many 100-word chunks hold
  each one (fit half of the towns), and which marker words each held-out chunk holds.
  The prompts and the model names are in the file. No text, no town, no candidacy number.
- **Marker words.** A word is a marker for a model if it is in at least 2% of the model's
  chunks, at least twice as frequent there as in the human twins, in at least 10
  documents, and not a word of the prompts. At most 300 per model.
- **Who reads it.** `explore/0050_aitext_matched.py`, whose stop rule was fixed on
  2026-12-20, before this file existed.
- **Labels.** None. The models wrote text; they judged nothing (decision 0022).
