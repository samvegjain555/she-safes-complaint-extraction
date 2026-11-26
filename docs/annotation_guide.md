# Annotation Guide — Draft v1

This guide defines the labels for Track A training and evaluation examples. A complaint is the input text plus its reference `complaint_date`. Keep the source text unchanged; annotate exact character spans where possible.

## Labels to record

- **Symptom span and normalized name:** annotate the exact phrase the patient used and its canonical symptom label (for example, “throwing up” → `Vomiting`).
- **Status/polarity:** `AFFIRMED`, `NEGATED`, `UNCERTAIN`, or `HISTORICAL_RESOLVED`.
- **Severity:** `MILD`, `MODERATE`, or `SEVERE`, linked to one symptom. Use explicit wording and documented cues. If no cue is present, use the assignment fallback `MODERATE` and mark confidence lower.
- **Time span and duration:** annotate the exact time expression and link it to the symptom it describes. If no duration is stated, duration is null.
- **Body-part span and region:** retain the source phrase and map to the allowed region enum.
- **Laterality:** `LEFT`, `RIGHT`, `BILATERAL`, `MIDLINE`, or `UNSPECIFIED`, linked to the body part/complaint when supported by the text.

## Core rules

1. Include only current, affirmed symptoms in the active symptom list.
2. Record explicitly denied symptoms separately; do not treat them as active.
3. Do not label family-history symptoms as the patient's symptoms.
4. Historical or resolved symptoms are not active symptoms.
5. Do not infer a duration, severity, body part, or side that the text does not support.
6. Link each attribute to the symptom it describes. For “headache for 3 days and nausea since this morning,” the two time expressions belong to different symptoms.
7. If the text is genuinely ambiguous, annotate the ambiguity rather than inventing a definite interpretation.

## Dataset split hygiene

Assign every seed complaint and all of its paraphrases to one group ID. Split by group, not by individual row, so paraphrases cannot cross train, validation, and test. The gold test set must be manually reviewed and kept out of training and model selection.

## Annotation example

Input: “My head has hurt for 3 days, and I have felt mildly nauseous since this morning. No fever.”

- `Headache`: affirmed; `3 days` linked to headache; severity defaults to `MODERATE` only if no severity cue is present.
- `Nausea`: affirmed; `mildly` linked as `MILD`; `since this morning` linked to nausea.
- `Fever`: negated; appears only in `negated_symptoms`.

This is a draft policy. Resolve any label ambiguity before bulk annotation, then version the policy so labels remain consistent.
