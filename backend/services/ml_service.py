"""
Loads the trained RandomForest model and turns raw check-in input
into a full prediction: risk level, confidence, human-readable reason,
and personalized recovery suggestions.
"""

import os
import joblib
import numpy as np

ML_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ml")

_model = joblib.load(os.path.join(ML_DIR, "model.pkl"))
_encoders = joblib.load(os.path.join(ML_DIR, "encoders.pkl"))
_feature_cols = joblib.load(os.path.join(ML_DIR, "feature_cols.pkl"))

label_encoder = _encoders["creative_block_label"]

SUGGESTION_POOL = {
    "sleep": "Sleep at least 7-8 hours tonight",
    "stress": "Practice 10 minutes of meditation",
    "workload": "Reduce today's workload if possible",
    "break": "Take a short 10-15 minute break",
    "music": "Listen to relaxing music",
    "walk": "Go for a short walk outside",
    "water": "Drink water and stay hydrated",
    "warmup": "Try a 5-minute creative warm-up exercise",
    "screen": "Take a break from screens for 30 minutes",
    "focus": "Try a single-task focus sprint (25 min, no distractions)",
}


def _encode_input(data: dict):
    row = []
    for col in _feature_cols:
        if col.endswith("_enc"):
            base_col = col.replace("_enc", "")
            le = _encoders[base_col]
            value = data[base_col]
            # handle unseen categories gracefully
            if value not in le.classes_:
                value = le.classes_[0]
            row.append(le.transform([value])[0])
        else:
            row.append(data[col])
    return np.array(row).reshape(1, -1)


def _build_reason(data: dict, risk_level: str) -> str:
    reasons = []
    if data["sleep_hours"] < 6:
        reasons.append("insufficient sleep")
    if data["stress_level"] in ("High", "Very High"):
        reasons.append("high stress")
    if data["inspiration_level"] in ("Very Low", "Low"):
        reasons.append("low inspiration")
    if data["work_hours"] > 9:
        reasons.append("long work hours")
    if data["energy_level"] <= 4:
        reasons.append("low energy")
    if data["focus_level"] <= 4:
        reasons.append("poor focus")
    if data["screen_time"] > 8:
        reasons.append("excessive screen time")
    if data["mood"] in ("Sad", "Frustrated", "Tired"):
        reasons.append(f"a {data['mood'].lower()} mood")
    if data["break_frequency"] == "Rarely":
        reasons.append("too few breaks")

    if not reasons:
        return "Your metrics look balanced today, keep up the good habits."

    reason_text = ", ".join(reasons[:-1])
    if len(reasons) > 1:
        reason_text += f", and {reasons[-1]}"
    else:
        reason_text = reasons[0]

    return f"{reason_text.capitalize()} detected."


def _build_suggestions(data: dict, risk_level: str) -> list:
    suggestions = []

    if data["sleep_hours"] < 7:
        suggestions.append(SUGGESTION_POOL["sleep"])
    if data["stress_level"] in ("High", "Very High"):
        suggestions.append(SUGGESTION_POOL["stress"])
    if data["work_hours"] > 9:
        suggestions.append(SUGGESTION_POOL["workload"])
    if data["break_frequency"] == "Rarely":
        suggestions.append(SUGGESTION_POOL["break"])
    if data["mood"] in ("Sad", "Frustrated", "Tired"):
        suggestions.append(SUGGESTION_POOL["music"])
    if data["energy_level"] <= 5:
        suggestions.append(SUGGESTION_POOL["walk"])
    if data["screen_time"] > 7:
        suggestions.append(SUGGESTION_POOL["screen"])
    if data["focus_level"] <= 5:
        suggestions.append(SUGGESTION_POOL["focus"])
    if data["inspiration_level"] in ("Very Low", "Low"):
        suggestions.append(SUGGESTION_POOL["warmup"])

    suggestions.append(SUGGESTION_POOL["water"])

    # de-duplicate while preserving order, cap at 6
    seen = set()
    unique = []
    for s in suggestions:
        if s not in seen:
            seen.add(s)
            unique.append(s)
    return unique[:6]


def predict_creative_block(data: dict) -> dict:
    """
    data must contain: sleep_hours, stress_level, work_hours, inspiration_level,
    mood, energy_level, focus_level, screen_time, break_frequency
    """
    X = _encode_input(data)

    pred_class_idx = _model.predict(X)[0]
    probabilities = _model.predict_proba(X)[0]
    confidence = float(np.max(probabilities) * 100)

    risk_level = label_encoder.inverse_transform([pred_class_idx])[0]
    reason = _build_reason(data, risk_level)
    suggestions = _build_suggestions(data, risk_level)

    return {
        "risk_level": risk_level,
        "confidence": round(confidence, 1),
        "reason": reason,
        "suggestions": suggestions,
    }
