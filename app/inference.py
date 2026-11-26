"""Model loading and complaint-to-JSON inference for the Track A prototype."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
import json
import re
import time
from pathlib import Path
from typing import Any

import torch
from gliner import GLiNER
from transformers import AutoModelForSequenceClassification, AutoTokenizer


NUMBER_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
UNIT_NAMES = {
    "minute": "MINUTES", "hour": "HOURS", "day": "DAYS",
    "week": "WEEKS", "month": "MONTHS",
}
BODY_PART_ALIASES = {
    "stomach": ("ABDOMEN", "UNSPECIFIED"),
    "abdomen": ("ABDOMEN", "UNSPECIFIED"),
    "belly": ("ABDOMEN", "UNSPECIFIED"),
    "tummy": ("ABDOMEN", "UNSPECIFIED"),
}
WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}
BODY_WORDS = {
    "arm", "leg", "hand", "foot", "head", "back", "chest", "neck",
}
RELATIONS = (
    r"mother|mom|mum|father|dad|parent|parents|sister|brother|sibling|"
    r"wife|husband|spouse|partner|grandmother|"
    r"grandfather|grandparent|aunt|uncle|cousin|friend|relative"
)
OTHER_PERSON_RE = re.compile(
    rf"\b(?:(?:my|our|his|her|their)\s+(?:own\s+)?(?:{RELATIONS})\b"
    rf"|(?:{RELATIONS})['’]s\b|family history(?: of)?|"
    r"runs in (?:my|our) family)\b",
    re.IGNORECASE,
)
PATIENT_RE = re.compile(r"\b(?:i|me|myself)\b", re.IGNORECASE)
NEGATION_RE = re.compile(
    r"\b(no|not|without|denies|denied|negative for)\s+(\w+\s+){0,3}$",
    re.IGNORECASE,
)


class ComplaintExtractor:
    """Loads the trained models once and exposes a prediction method."""

    def __init__(
        self,
        gliner_path: str | Path,
        severity_path: str | Path,
        training_data_path: str | Path,
        device: str | None = None,
    ) -> None:
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.phrase_labels: dict[str, Counter[str]] = defaultdict(Counter)
        symptom_labels: set[str] = set()
        body_part_labels: set[str] = set()

        with Path(training_data_path).open("r", encoding="utf-8") as source:
            for line in source:
                if not line.strip():
                    continue
                target = json.loads(line)["target"]
                for symptom in target.get("symptoms", []):
                    phrase = symptom["raw_span"].strip().lower()
                    name = symptom["symptom_name"]
                    self.phrase_labels[phrase][name] += 1
                    symptom_labels.add(f"SYMPTOM::{name}")
                for part in target.get("affected_body_parts", []):
                    body_part_labels.add(
                        f"BODY_PART::{part['region']}::{part['laterality']}"
                    )

        self.labels = sorted(symptom_labels | body_part_labels)
        if not self.labels:
            raise ValueError("No GLiNER labels found in the training JSONL file.")

        self.gliner = GLiNER.from_pretrained(str(gliner_path)).to(self.device)
        self.severity_tokenizer = AutoTokenizer.from_pretrained(str(severity_path))
        self.severity_model = AutoModelForSequenceClassification.from_pretrained(
            str(severity_path), torch_dtype=torch.float32
        ).to(self.device)
        self.severity_model.eval()

    def _severity(self, symptom_name: str, complaint: str, start: int, end: int) -> str:
        marked = (
            complaint[:start] + " [SYMPTOM] " + complaint[start:end]
            + " [/SYMPTOM] " + complaint[end:]
        )
        encoded = self.severity_tokenizer(
            f"Symptom: {symptom_name}. Complaint: {marked}",
            return_tensors="pt", truncation=True, max_length=256,
        ).to(self.device)
        with torch.no_grad():
            logits = self.severity_model(**encoded).logits.float()[0]
        return {0: "MILD", 1: "MODERATE", 2: "SEVERE"}[int(logits.argmax())]

    @staticmethod
    def _is_other_person(text: str, span: str) -> bool:
        start = text.casefold().find(span.casefold())
        if start < 0:
            return False
        lower = text.casefold()
        sentence_start = 0
        for match in re.finditer(r"[.!?;\n]", lower[:start]):
            sentence_start = match.end()
        prefix = lower[sentence_start:start]
        other_mentions = list(OTHER_PERSON_RE.finditer(prefix))
        patient_mentions = list(PATIENT_RE.finditer(prefix))
        if not other_mentions:
            return False
        last_other = other_mentions[-1].start()
        last_patient = patient_mentions[-1].start() if patient_mentions else -1
        return last_other > last_patient

    @staticmethod
    def _is_negated(text: str, start: int) -> bool:
        prefix = text[max(0, start - 40):start]
        return bool(NEGATION_RE.search(prefix))

    def _add_symptom(
        self, result: dict[str, Any], complaint: str, start: int, end: int,
        text: str, name: str, confidence: float, seen: set[tuple[int, int]],
    ) -> None:
        key = (start, end)
        if key in seen:
            return
        seen.add(key)
        if self._is_negated(complaint, start):
            result["negated_symptoms"].append(name)
            return
        result["symptoms"].append({
            "symptom_name": name,
            "raw_span": text,
            "severity": self._severity(name, complaint, start, end),
            "duration_value": None,
            "duration_unit": None,
            "confidence": round(float(confidence), 4),
        })

    def _add_durations(self, result: dict[str, Any], complaint: str, on_date: date) -> None:
        pattern = re.compile(
            r"\b(?:for|since)\s+(?P<number>\d+|one|two|three|four|five|six|seven|eight|nine|ten|a|an)"
            r"\s+(?P<unit>minutes?|hours?|days?|weeks?|months?)\b",
            re.IGNORECASE,
        )
        durations: list[tuple[int, int, str]] = []
        lower = complaint.casefold()
        for match in pattern.finditer(complaint):
            number = match.group("number").casefold()
            value = int(number) if number.isdigit() else NUMBER_WORDS[number]
            unit = UNIT_NAMES[match.group("unit").casefold().rstrip("s")]
            durations.append((match.start(), value, unit))

        for phrase in ("since yesterday", "since last night"):
            match = re.search(rf"\b{re.escape(phrase)}\b", lower)
            if match:
                durations.append((match.start(), 1, "DAYS"))
                break

        weekday = re.search(
            r"\bsince (monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
            lower,
        )
        if weekday:
            days_ago = (on_date.weekday() - WEEKDAYS[weekday.group(1)]) % 7
            durations.append((weekday.start(), days_ago, "DAYS"))

        for position, value, unit in durations:
            if result["symptoms"]:
                nearest = min(
                    result["symptoms"],
                    key=lambda item: abs(
                        lower.find(item["raw_span"].casefold()) - position
                    ),
                )
                nearest["duration_value"] = value
                nearest["duration_unit"] = unit

    def predict(self, complaint: str, complaint_date: date) -> dict[str, Any]:
        started = time.perf_counter()
        entities = self.gliner.predict_entities(
            complaint, self.labels, threshold=0.2
        )
        result: dict[str, Any] = {
            "affected_body_parts": [], "symptoms": [], "negated_symptoms": [],
        }
        seen: set[tuple[int, int]] = set()

        for entity in entities:
            label = entity["label"]
            if label.startswith("BODY_PART::"):
                pieces = label.split("::")
                if len(pieces) == 3:
                    result["affected_body_parts"].append({
                        "region": pieces[1], "laterality": pieces[2],
                        "raw_span": entity["text"],
                    })
            elif label.startswith("SYMPTOM::"):
                phrase = entity["text"].strip().casefold()
                if phrase in BODY_WORDS:
                    continue
                name = label.removeprefix("SYMPTOM::")
                if phrase in self.phrase_labels:
                    name = self.phrase_labels[phrase].most_common(1)[0][0]
                self._add_symptom(
                    result, complaint, entity["start"], entity["end"],
                    entity["text"], name, entity["score"], seen,
                )

        # Normalize explicit stomach/abdomen wording to ABDOMEN even when
        # GLiNER proposes an incorrect body region or misses the body span.
        lower = complaint.casefold()
        for alias, (region, laterality) in BODY_PART_ALIASES.items():
            for match in re.finditer(
                r"(?<!\w)" + re.escape(alias) + r"(?!\w)", lower
            ):
                span = complaint[match.start():match.end()]
                existing = next(
                    (part for part in result["affected_body_parts"]
                     if part["raw_span"].casefold() == alias),
                    None,
                )
                if existing:
                    existing["region"] = region
                    existing["laterality"] = laterality
                elif not self._is_other_person(complaint, span):
                    result["affected_body_parts"].append({
                        "region": region,
                        "laterality": laterality,
                        "raw_span": span,
                    })

        # Preserve explicit side for common paired limbs. GLiNER can find the
        # symptom span while missing or misclassifying the anatomical span.
        for match in re.finditer(r"\b(left|right)\s+(arm|leg)\b", complaint, re.IGNORECASE):
            side = match.group(1).upper()
            limb = match.group(2).upper()
            span = complaint[match.start():match.end()]
            existing = next(
                (part for part in result["affected_body_parts"]
                 if part["raw_span"].casefold() == span.casefold()),
                None,
            )
            if existing:
                existing["region"] = f"{side}_{limb}"
                existing["laterality"] = side
            elif not self._is_other_person(complaint, span):
                result["affected_body_parts"].append({
                    "region": f"{side}_{limb}",
                    "laterality": side,
                    "raw_span": span,
                })

        # Map common stomach-pain wording to the canonical training label.
        stomach_pain = re.compile(
            r"\b(?:stomach|abdominal|belly|tummy)\s+(?:pain|ache|aching)\b"
            r"|\b(?:pain|ache|aching)\s+(?:in\s+(?:my\s+)?)?"
            r"(?:stomach|abdomen|belly|tummy)\b",
            re.IGNORECASE,
        )
        for match in stomach_pain.finditer(complaint):
            self._add_symptom(
                result, complaint, match.start(), match.end(),
                complaint[match.start():match.end()], "Stomach Ache", 0.0, seen,
            )

        # Recover exact annotated phrases that the span model may have missed.
        for phrase in sorted(self.phrase_labels, key=len, reverse=True):
            if not phrase or phrase in BODY_WORDS:
                continue
            for match in re.finditer(
                r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", lower
            ):
                name = self.phrase_labels[phrase].most_common(1)[0][0]
                self._add_symptom(
                    result, complaint, match.start(), match.end(),
                    complaint[match.start():match.end()], name, 0.0, seen,
                )

        # Correct a lower/upper back body region and recover simple back pain.
        back = re.search(r"\b(lower|upper) back\b", lower)
        if back:
            region = f"{back.group(1).upper()}_BACK"
            existing = next(
                (part for part in result["affected_body_parts"]
                 if "back" in part["raw_span"].casefold()), None
            )
            if existing:
                existing["region"] = region
            else:
                result["affected_body_parts"].append({
                    "region": region, "laterality": "UNSPECIFIED",
                    "raw_span": back.group(0),
                })
            pain = re.search(r"\b(pain|ache|aching|hurts?|sore)\b", lower)
            has_back_symptom = any(
                "back" in item["symptom_name"].casefold()
                or "back" in item["raw_span"].casefold()
                for item in result["symptoms"]
            )
            if pain and not has_back_symptom and not self._is_negated(complaint, pain.start()):
                result["symptoms"].append({
                    "symptom_name": "Back Pain",
                    "raw_span": complaint[pain.start():pain.end()],
                    "severity": self._severity("Back Pain", complaint, *pain.span()),
                    "duration_value": None, "duration_unit": None,
                    "confidence": 0.0,
                })

        # Keep only symptoms/body parts attributed to the patient.
        result["symptoms"] = [
            item for item in result["symptoms"]
            if not self._is_other_person(complaint, item["raw_span"])
        ]
        result["affected_body_parts"] = [
            item for item in result["affected_body_parts"]
            if not self._is_other_person(complaint, item["raw_span"])
        ]
        result["negated_symptoms"] = sorted(set(result["negated_symptoms"]))
        self._add_durations(result, complaint, complaint_date)
        for symptom in result["symptoms"]:
            start = lower.find(symptom["raw_span"].casefold())
            if start >= 0 and re.search(
                r"\b(mild|mildly|slight|slightly)\b",
                lower[max(0, start - 40):start + 80],
            ):
                symptom["severity"] = "MILD"

        result["metadata"] = {
            "model_version": "gliner_tracka_span_v2 + tracka_severity_v3_weighted + speaker_filter_v1",
            "inference_time_ms": round((time.perf_counter() - started) * 1000, 2),
            "truncated": False,
        }
        return result
