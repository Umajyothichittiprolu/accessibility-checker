import pytest

from app.colors import parse_hex


def test_rules_are_explained(client):
    rules = client.get("/api/rules").json()
    assert len(rules) == len({rule["ruleId"] for rule in rules}) == 13
    for rule in rules:
        texts = ("title", "description", "whoIsAffected", "howToFix", "exampleBefore")
        assert all(rule[text] for text in texts)
        assert rule["wcag"][0]["url"].startswith("https://www.w3.org/WAI/WCAG22/Understanding/")
    assert rules[0]["ruleId"] == "image-alt"
    assert rules[0]["wcag"][0]["criterion"] == "1.1.1"


def contrast(client, foreground, background):
    colors = {"foreground": foreground, "background": background}
    return client.get("/api/contrast", params=colors)


def test_contrast_that_passes(client):
    assert contrast(client, "#000", "ffffff").json() == {
        "ratio": 21,
        "passes": {"aaNormal": True, "aaLarge": True, "aaaNormal": True, "aaaLarge": True},
        "suggestedForeground": None,
    }


def test_contrast_that_fails_comes_with_a_suggestion(client):
    result = contrast(client, "#888888", "#ffffff").json()
    assert result["ratio"] == 3.54
    assert result["passes"] == {
        "aaNormal": False,
        "aaLarge": True,
        "aaaNormal": False,
        "aaaLarge": False,
    }
    assert parse_hex(result["suggestedForeground"])


@pytest.mark.parametrize(
    ("foreground", "background", "word"), [("red", "#fff", "text"), ("#fff", "#12", "background")]
)
def test_unreadable_color(client, foreground, background, word):
    response = contrast(client, foreground, background)
    assert response.status_code == 422
    assert f"The {word} colour is not valid" in response.json()["detail"]


def test_missing_color(client):
    response = client.get("/api/contrast?foreground=%23fff")
    assert response.status_code == 422
    assert "background" in response.json()["detail"]
