from core.prompt_manager import (
    FEATURE_PROMPTS,
    get_available_features,
    get_feature_categories,
    is_valid_feature,
    load_prompt,
)


def test_every_declared_feature_has_a_non_empty_prompt_file():
    for feature in get_available_features():
        prompt = load_prompt(feature)
        assert isinstance(prompt, str)
        assert len(prompt.strip()) > 0


def test_is_valid_feature():
    assert is_valid_feature("pothole") is True
    assert is_valid_feature("POTHOLE") is True
    assert is_valid_feature("not_a_real_feature") is False
    assert is_valid_feature("") is False


def test_get_feature_categories_covers_every_mapped_feature():
    categories = get_feature_categories()
    listed_ids = {feature["id"] for category in categories for feature in category["features"]}
    assert listed_ids == set(FEATURE_PROMPTS.keys())
