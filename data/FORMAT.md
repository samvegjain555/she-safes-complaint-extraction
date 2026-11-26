# Dataset Format — Pilot v1

The training corpus is JSON Lines: one JSON object per complaint. `text_span` values must match the complaint text exactly. Each symptom object contains its own status, severity evidence, and duration so those attributes remain linked to that symptom. Later, preprocessing will add character offsets for encoder token alignment.

## Record fields

- `id`: unique example identifier.
- `group_id`: seed complaint group; all paraphrases share this value and must stay in one split.
- `complaint_date`: ISO date used to resolve relative time expressions.
- `description`: original patient text; do not rewrite it.
- `body_parts`: exact source span, canonical region, and laterality.
- `symptoms`: exact symptom span, canonical label, status, severity plus its evidence span, and optional duration plus its evidence span.
- `negated_symptoms`: exact denied symptom span and canonical label.
- `historical_symptoms`: exact historical/resolved span and canonical label; these are excluded from active symptoms.
- `other_person_symptoms`: mentions about a family member or another person; these are excluded from the patient's active symptoms.
- `review_status`: `draft` until a human reviewer approves the record.

## Controlled values

`status`: `AFFIRMED`, `UNCERTAIN`, `NEGATED`, `HISTORICAL_RESOLVED`, `OTHER_PERSON`.

`severity`: `MILD`, `MODERATE`, `SEVERE`.

`region`: `HEAD`, `NECK`, `CHEST`, `ABDOMEN`, `UPPER_BACK`, `LOWER_BACK`, `LEFT_ARM`, `RIGHT_ARM`, `LEFT_LEG`, `RIGHT_LEG`, `PELVIS`, `GENERALIZED`, `OTHER`.

`laterality`: `LEFT`, `RIGHT`, `BILATERAL`, `MIDLINE`, `UNSPECIFIED`.

`duration.unit`: `MINUTES`, `HOURS`, `DAYS`, `WEEKS`, `MONTHS`. If duration is unstated, use JSON `null` for the complete duration object.

If a time phrase is present but cannot be safely converted to the supported integer/unit pair (for example, “over the weekend” without a reference timestamp or “for years”), preserve its `text_span` and use `resolution_status: "UNRESOLVED"` with null value/unit. Do not discard the evidence or invent a duration.

These pilot entries are synthetic drafts, not the assignment's manually verified gold test set.

## Normalization aliases

`symptom_aliases.json` lists candidate alternate phrases for selected canonical symptoms. Use it to suggest canonical names and create carefully labeled wording variants. Do not treat an alias match alone as proof that a symptom is affirmed: check negation, history, and sentence context. Alias coverage is partial and must not be presented as complete.
