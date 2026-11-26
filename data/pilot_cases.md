# Track A Pilot Cases — Draft Gold Labels

These ten synthetic complaints are for checking the annotation policy and API contract. They are not model test results. Review them before using them as gold labels.

All cases use `complaint_date: 2026-11-24`. Only explicit duration phrases are included in this pilot set so the first review focuses on symptom/attribute binding rather than date arithmetic.

## Case 1 — Severity and negation

**Complaint:** “Severe headache on the left side for 2 days. No fever.”

- Active: `Headache` — raw span `headache`; `SEVERE`; `2 DAYS`.
- Body: `HEAD`, `LEFT`, raw span `left side of my head` (body-region wording is implied; review whether to include or leave body part unspecified under the annotation policy).
- Negated: `Fever`.
- Check: Does “left side” clearly modify the head, or should a phrase explicitly naming the head be required?

## Case 2 — Colloquial body region

**Complaint:** “Slight tummy pain for 5 hours. No vomiting.”

- Active: `Abdominal pain` — raw span `tummy pain`; `MILD`; `5 HOURS`.
- Body: `ABDOMEN`, `UNSPECIFIED`, raw span `tummy`.
- Negated: `Vomiting`.
- Check: Normalize `tummy` to `ABDOMEN` and do not list vomiting as active.

## Case 3 — Attribute cue near symptom

**Complaint:** “My right lower back has a nagging ache for 3 weeks.”

- Active: `Lower back pain` — raw span `nagging ache`; `MILD`; `3 WEEKS`.
- Body: `LOWER_BACK`, `RIGHT`, raw span `right lower back`.
- Negated: none.
- Check: “Nagging” is a mild cue; duration belongs to the back pain.

## Case 4 — Two symptoms, two durations

**Complaint:** “Mild nausea for 2 hours and severe headache for 1 day.”

- Active: `Nausea` — raw span `nausea`; `MILD`; `2 HOURS`.
- Active: `Headache` — raw span `headache`; `SEVERE`; `1 DAYS`.
- Body: none explicitly named.
- Negated: none.
- Check: Do not attach either duration or severity to the other symptom.

## Case 5 — Affirmed and negated symptoms together

**Complaint:** “I have been coughing for 4 days. No dizziness.”

- Active: `Cough` — raw span `coughing`; `MODERATE` fallback; `4 DAYS`.
- Body: none explicitly named.
- Negated: `Dizziness`.
- Check: An absent severity cue uses the assignment fallback and should have lower confidence.

## Case 6 — Bilateral laterality

**Complaint:** “Both sides of my neck feel sore for 1 day.”

- Active: `Neck pain` — raw span `feel sore`; `MODERATE` fallback; `1 DAYS`.
- Body: `NECK`, `BILATERAL`, raw span `both sides of my neck`.
- Negated: none.
- Check: “Both sides” maps to bilateral.

## Case 7 — Body side and severity

**Complaint:** “My left leg hurts badly. I do not have a fever.”

- Active: `Leg pain` — raw span `hurts badly`; `SEVERE`; duration null.
- Body: `LEFT_LEG`, `LEFT`, raw span `left leg`.
- Negated: `Fever`.
- Check: No duration is stated, so both duration fields are null.

## Case 8 — Historical symptom excluded

**Complaint:** “My cough from last week is gone now. I have mild nausea for 30 minutes.”

- Active: `Nausea` — raw span `nausea`; `MILD`; `30 MINUTES`.
- Body: none explicitly named.
- Negated: none.
- Historical/resolved: `Cough` — do not put it in the active symptoms list.
- Check: Resolved history is neither an active nor explicitly negated symptom.

## Case 9 — Symptom normalization

**Complaint:** “I have been throwing up for 6 hours and my stomach hurts slightly.”

- Active: `Vomiting` — raw span `throwing up`; `MODERATE` fallback; `6 HOURS`.
- Active: `Abdominal pain` — raw span `stomach hurts`; `MILD`; duration null.
- Body: `ABDOMEN`, `UNSPECIFIED`, raw span `stomach`.
- Negated: none.
- Check: The duration belongs to vomiting only; “slightly” modifies stomach pain.

## Case 10 — Colloquial symptom and distinct durations

**Complaint:** “Loose motions for 2 days, slight body ache for 3 days, and no vomiting.”

- Active: `Diarrhea` — raw span `loose motions`; `MODERATE` fallback; `2 DAYS`.
- Active: `Myalgia` — raw span `body ache`; `MILD`; `3 DAYS`.
- Body: `GENERALIZED`, `UNSPECIFIED`, raw span `body` (review whether this should be emitted as an affected region).
- Negated: `Vomiting`.
- Check: Keep the two durations attached to their respective symptoms.

## Review status

These are draft labels. Cases 1 and 10 intentionally flag decisions about implied/generalized body regions. Resolve those rules before treating this file as gold data. Confidence values are omitted here; they should be produced and calibrated by the model, not invented for annotation examples.
