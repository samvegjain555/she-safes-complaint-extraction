# Model training pairs

Each JSONL line has an `input_text` (patient complaint) and a `target` (the structured fields the model should learn to produce). These pairs are derived from the prepared `train.jsonl` and `validation.jsonl` files.

The target includes body parts, active symptoms, and negated symptoms. Other-person symptoms and resolved historical symptoms are not emitted by the current API response schema. Unresolved durations are represented with null duration value and unit. Runtime confidence and model metadata are added by the API after prediction, so they are not training targets.
