"""The global command palette index and shell markup."""

from app.languages.seed import seed_amharic
from app.learning.seed_data import seed_content


def _index(client, code):
    response = client.get(f"/api/command-index?lang={code}")
    assert response.status_code == 200
    return response.get_json()


def test_command_index_contains_navigation_actions_and_phrases(client, app):
    with app.app_context():
        seed_content()
    payload = _index(client, "ko")

    assert payload["language"]["code"] == "ko"
    ids = {command["id"] for command in payload["commands"]}
    assert {"nav:today", "nav:phrasebook", "action:review:10"} <= ids
    assert payload["phrases"]
    labels = {phrase["label"] for phrase in payload["phrases"]}
    assert "Hello" in labels
    hello = next(phrase for phrase in payload["phrases"] if phrase["label"] == "Hello")
    assert hello["url"].startswith("/ko/phrasebook?")
    assert "안녕하세요" in hello["description"]


def test_command_index_is_language_scoped(client, app):
    with app.app_context():
        seed_amharic()

    payload = _index(client, "am")

    assert payload["language"]["code"] == "am"
    ids = {command["id"] for command in payload["commands"]}
    assert "nav:fidel" in ids
    assert "nav:hangul" not in ids
    descriptions = {phrase["description"] for phrase in payload["phrases"]}
    assert any("ሰላም" in description for description in descriptions)
    assert all("안녕하세요" not in description for description in descriptions)


def test_command_palette_shell_is_on_every_page(client):
    body = client.get("/ko/learn").get_data(as_text=True)

    assert 'id="command-palette"' in body
    assert 'id="command-trigger"' in body
    assert "js/command_palette.js" in body


def test_command_index_rejects_a_malformed_language_code(client):
    response = client.get(f"/api/command-index?lang={'x' * 20}")

    assert response.status_code == 400
