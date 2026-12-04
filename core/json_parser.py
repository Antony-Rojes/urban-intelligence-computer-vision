import json
import re

DETECTION_KEYS = ["detected", "detection", "is_detected", "event_detected", "match_found"]
CONFIDENCE_KEYS = ["confidence", "confidence_score", "match_confidence"]


def clean_json_text(text: str) -> str:
    if not text:
        raise ValueError("Empty response received.")

    text = text.strip()
    text = re.sub(r"^```json\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^```\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    text = text.strip()

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]

    return text


def parse_json_response(response):
    if isinstance(response, dict):
        return response
    if not isinstance(response, str):
        raise ValueError("Response must be a string or dictionary.")

    cleaned = clean_json_text(response)

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON response: {error}") from error


def get_detection_status(result) -> bool:
    if not isinstance(result, dict):
        return False

    for key in DETECTION_KEYS:
        if key in result:
            value = result[key]
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                return value.lower() in ("true", "yes", "detected", "found")

    return False


def get_confidence(result):
    if not isinstance(result, dict):
        return None

    for key in CONFIDENCE_KEYS:
        if key in result:
            try:
                return float(result[key])
            except (TypeError, ValueError):
                return None

    return None


def create_standard_result(feature: str, result, frame_count: int = 5) -> dict:
    return {
        "success": True,
        "feature": feature,
        "frames_analyzed": frame_count,
        "detected": get_detection_status(result),
        "confidence": get_confidence(result),
        "analysis": result,
    }
