# platform_adaptation

What each mayoral platform of 2020 and 2024 promises about climate risk: every
segment gets one class, and each candidacy gets its counts and shares by class
(idea 0020; decision 0018). Built by `src/terrain/builds/platform_adaptation.py`
from the acquires `tse_platforms_2020` and `tse_platforms_2024`,
`tse_candidates` and `municipalities` (the inputs of `platform_segments`), with
`data/reference/platform_adaptation_labels.yaml` and
`data/reference/platform_adaptation_codebook.md`.

## How

1. Every mayoral platform of both halves is cut into segments with the code
   of `platform_segments`, so a segment's key is the one in that build.
2. The plain classifier of `terrain.pixtext.make_classifier` (TF-IDF of
   character and word n-grams, logistic regression with balanced class
   weights, `random_state` the label file's seed) is trained on the
   labelled keys' texts. Each text is the key's first exploration-half
   occurrence.
3. It gives every segment of both halves one class: `ADAPT_SPECIFIC`,
   `ADAPT_GENERIC`, `RELIEF`, `ENV_OTHER` or `NONE` (the codebook's).
4. Quality: Cohen's kappa between the two labelling passes, over the
   texts with a second pass; the classifier's 5-fold stratified
   cross-validated macro-F1, accuracy and F1 by class.

No model is called; texts are used in memory only.

## Folders

- `data/derived/platform_adaptation/<hash>/`: exploration-half rows (both
  exploration lists): `candidacies.parquet`, `segment_classes_2020.parquet`,
  `segment_classes_2024.parquet`, `quality.json`.
- `sealed/outcomes/platform_adaptation/<hash>/`: the other candidacies'
  `candidacies.parquet`, created and never read.

`<hash>` is `content_hash` of the input SHA-256s, the exploration lists'
SHA-256s, the label file's and the codebook's SHA-256s, and the code of the
build, `terrain.adaptlabels`, `terrain.pixtext` and the modules of
`platform_segments`.

## candidacies.parquet

One row per mayoral candidacy (as in `platform_segments`), sorted by `year`,
`cd_ibge`, `sq_candidato`.

| Column | Type | Meaning |
| --- | --- | --- |
| `year` | Int32 | 2020 or 2024 |
| `cd_ibge` | text | 7-digit IBGE code |
| `sg_uf` | text | state |
| `sq_candidato` | text | TSE candidacy number |
| `status` | text | as `platform_segments`: `text`, `no_text`, `unreadable`, `no_pdf` |
| `segments` | Int32 | segments of the platform (0 unless `status` is `text`) |
| `n_adapt_specific`, `n_adapt_generic`, `n_relief`, `n_env_other`, `n_none` | Int32 | segments of each class; they sum to `segments` |
| `share_adapt_specific`, ..., `share_none` | Float64 | the counts over `segments`; null when `segments` is 0 |
| `any_specific` | Boolean | `n_adapt_specific` > 0; null when `segments` is 0 |

## segment_classes_<year>.parquet (derived only)

One row per exploration-half segment: `year` (Int32), `cd_ibge`,
`sq_candidato`, `seg` (Int32), `key` (the segment's SHA-256 key) and
`class`. No text.

## quality.json (derived only)

`labels` (labelled texts used), `label_counts` (by class), `second_pass`,
`kappa`, `cv_folds`, `cv_accuracy`, `cv_macro_f1`, `cv_f1_by_class`, and the
label file's `model`, `date`, `codebook_sha256` and `seed`. The campaign's
gate reads `kappa` and `cv_macro_f1` (idea 0020, k2).

## Checks (the build stops and uploads nothing)

- The label file names the codebook's SHA-256; every key is a SHA-256 and
  every class is the codebook's.
- At least 99% of the labelled keys are among the exploration-half segments.
- Each candidacy's class counts sum to its segments.
- No output file holds a segment text (checked on up to 200 exploration
  texts of at least 40 characters).
- The checks of `platform_segments` (candidacies with no town, PDFs that
  match no candidacy).

## Notes

The labels, second-pass texts, kappa, cross-validated macro-F1 and accuracy,
F1 by class, label counts by class, and per year the exploration half's
candidacies, those with segments and their segments. No class counts of
unlabelled segments by town, exposure or anything else.
