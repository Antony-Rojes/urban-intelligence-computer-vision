from core.json_parser import (
    clean_json_text,
    create_standard_result,
    get_confidence,
    get_detection_status,
    parse_json_response,
)


def test_clean_json_text_strips_markdown_fences():
    raw = '```json\n{"detected": true}\n```'
    assert clean_json_text(raw) == '{"detected": true}'


def test_parse_json_response_handles_dict_passthrough():
    assert parse_json_response({"a": 1}) == {"a": 1}


def test_parse_json_response_raises_on_garbage():
    try:
        parse_json_response("not json at all")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_get_detection_status_recognizes_common_keys():
    assert get_detection_status({"detected": True}) is True
    assert get_detection_status({"is_detected": "yes"}) is True
    assert get_detection_status({"event_detected": "no"}) is False
    assert get_detection_status({}) is False
    assert get_detection_status("not a dict") is False


def test_get_confidence_coerces_numeric_strings():
    assert get_confidence({"confidence": "0.91"}) == 0.91
    assert get_confidence({"confidence": "not a number"}) is None
    assert get_confidence({}) is None


def test_create_standard_result_shape():
    result = create_standard_result("pothole", {"detected": True, "confidence": 0.8}, frame_count=5)
    assert result["feature"] == "pothole"
    assert result["detected"] is True
    assert result["confidence"] == 0.8
    assert result["frames_analyzed"] == 5
