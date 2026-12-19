# ai_platform_reference: model-written platforms (idea 0050)

`ai_platform_reference.jsonl` is the "truth one" corpus of idea 0050: text
that is known to be written by a language model. It holds no platform, no
data from the bucket and no label of any platform. Decision 0022 is kept:
nothing here was labelled by a person, and no model read a platform.

## What it is

240 documents in Brazilian Portuguese, one JSON object per line:

| Field | Meaning |
| --- | --- |
| `id` | `r000` to `r239` |
| `model` | the Claude model family that wrote it: `haiku`, `sonnet`, `opus`, `fable` (60 each) |
| `kind` | the request: `full` (a whole platform), `section`, `expand` (topics into text), `polish` (two rough sentences into a formal text), `short`, `intro` |
| `prompt` | the request, as a candidate or an aide might type it |
| `text` | the model's answer, unedited, except that the 16 made-up town names are replaced by `[MUNICIPIO]` |

## How it was made

On 2026-12-19, by the scout planner session (issue #1036), under Gabriel's
delegation. No platform had been scored when it was written.

- **Prompts.** 240, from a seeded grid (Python `random.Random(20261219)`):
  12 request templates in turn; for each, a draw of one of 16 made-up
  towns (name, region, population from 4 to 420 thousand), a candidate
  profile (8), an ideological lean (5) and three of 20 policy themes. The
  240 prompts were shuffled and cut into 24 batches of 10; batch b went to
  model b mod 4 (sonnet, haiku, opus, fable).
- **Writing.** Each model was told to answer every prompt as it would
  answer a real user in a fresh chat, in its default style and length, with
  `[CANDIDATO]` for any person's name. The models saw the prompts only.
- **Not edited.** Answers are stored as written (Markdown marks included;
  the measure reads only words of three letters or more).

## How it is used

`explore/0050_aitext_gate.py` sorts the lines by `id`. Even positions fit
the measure; odd positions test it (recall, known mixtures). Every word of
every prompt is barred from being a marker, so a theme or a made-up town
name cannot count as model style.

## Limits

- One model family. Candidates in 2024 most likely used other chat models.
  The gate reports recall on each model when fitted on the other three,
  which shows how far the markers carry inside the family only.
- Written in December 2026 by models newer than those of mid-2024.
- Written from prompts, not by rewriting real platforms.
- The haiku answers are short (median about 200 words of three letters or
  more, against about 550 to 850 for the others). They are kept as they
  came: a short answer is what that model gives.
