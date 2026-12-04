import json

from core.config import settings

FEATURE_PROMPTS = {
    # Road Intelligence
    "pothole": "road/pothole.txt",
    "waterlogging": "road/waterlogging.txt",
    "zebra_crossing": "road/zebra_crossing.txt",
    "infrastructure": "road/infrastructure_condition.txt",
    # Traffic Intelligence
    "vehicle_detection_bike": "traffic/vehicle_detection_bike.txt",
    "vehicle_detection_car": "traffic/vehicle_detection_car.txt",
    "vehicle_detection_bus": "traffic/vehicle_detection_bus.txt",
    "vehicle_classification": "traffic/vehicle_classification.txt",
    "vehicle_counting": "traffic/vehicle_counting.txt",
    "traffic_density": "traffic/traffic_density.txt",
    "congestion": "traffic/congestion.txt",
    # Intelligent Search & Tracking
    "anpr": "search/anpr.txt",
    "vehicle_tracking": "search/vehicle_tracking.txt",
    "vehicle_number_search": "search/vehicle_number_search.txt",
    "missing_person": "search/missing_person.txt",
    "poi_search": "search/poi_search.txt",
    "live_face_recognition": "search/live_face_match.txt",
    # Command, Events & Alerts
    "fleet_tasking": "events/fleet_tasking.txt",
    "central_command": "events/central_command.txt",
    "event_detection": "events/event_detection.txt",
    "real_time_alerts": "events/real_time_alerts.txt",
    "evidence_capture": "events/evidence_capture.txt",
    "timestamp_gps": "events/timestamp_gps.txt",
}


def load_prompt(feature: str) -> str:
    if not feature:
        raise ValueError("Feature name is required.")

    feature = feature.strip().lower()

    if feature not in FEATURE_PROMPTS:
        raise ValueError(f"Unknown feature: {feature}")

    prompt_file = settings.PROMPTS_DIR / FEATURE_PROMPTS[feature]

    if not prompt_file.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_file}")

    prompt = prompt_file.read_text(encoding="utf-8").strip()

    if not prompt:
        raise ValueError(f"Prompt file is empty: {prompt_file}")

    return prompt


def get_available_features() -> list[str]:
    return list(FEATURE_PROMPTS.keys())


def is_valid_feature(feature: str) -> bool:
    if not feature:
        return False
    return feature.strip().lower() in FEATURE_PROMPTS


def get_feature_categories() -> list[dict]:
    """
    Aggregate the four features.json files into one structure the
    frontend can render as a nav without hardcoding categories in JS.
    """
    categories = []

    for category_id, path in settings.FEATURE_CATEGORY_DIRS.items():
        if not path.exists():
            continue

        data = json.loads(path.read_text(encoding="utf-8"))
        categories.append(
            {
                "id": category_id,
                "label": data.get("category", category_id),
                "features": data.get("features", []),
            }
        )

    return categories