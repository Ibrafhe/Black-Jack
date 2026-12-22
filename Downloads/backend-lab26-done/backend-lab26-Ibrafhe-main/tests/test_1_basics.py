"""Lesson 1. Run: pytest tests/test_1_basics.py"""
from tests.conftest import ITEMS, ROOT, has_fields
import service


def test_architecture_is_filled():
    text = (ROOT / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "TODO" not in text, "ARCHITECTURE.md still has TODO in it"
    assert "http" in text, "put the link to your diagram in ARCHITECTURE.md"


def test_diagram_picture_is_there():
    picture = ROOT / "docs" / "diagram.png"
    assert picture.exists(), "export your diagram as docs/diagram.png"
    assert picture.stat().st_size > 1000, "docs/diagram.png looks empty"


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_create_item(make_item):
    item = make_item()
    assert has_fields(item, service.NEW_ITEM), item


def test_create_without_body_is_422(client, user):
    r = client.post(ITEMS, json={}, headers=user.headers)
    assert r.status_code == 422, r.text


def test_list_has_the_new_item(client, make_item):
    item = make_item()
    r = client.get(f"{ITEMS}?limit=100")
    assert r.status_code == 200, r.text
    assert item["id"] in [i["id"] for i in r.json()]


def test_get_one_item(client, make_item):
    item = make_item()
    r = client.get(f"{ITEMS}/{item['id']}")
    assert r.status_code == 200, r.text
    assert r.json() == item


def test_get_unknown_item_is_404(client):
    assert client.get(f"{ITEMS}/999999").status_code == 404


def test_patch_changes_only_what_was_sent(client, make_item, user):
    item = make_item()
    r = client.patch(f"{ITEMS}/{item['id']}", json=service.CHANGE_ITEM, headers=user.headers)
    assert r.status_code == 200, r.text
    expected = {**item, **service.CHANGE_ITEM}
    assert r.json() == expected
    assert client.get(f"{ITEMS}/{item['id']}").json() == expected


def test_patch_unknown_item_is_404(client, user):
    r = client.patch(f"{ITEMS}/999999", json=service.CHANGE_ITEM, headers=user.headers)
    assert r.status_code == 404


def test_delete_item(client, user):
    item_id = client.post(ITEMS, json=service.NEW_ITEM, headers=user.headers).json()["id"]
    r = client.delete(f"{ITEMS}/{item_id}", headers=user.headers)
    assert r.status_code == 204, r.text
    assert client.get(f"{ITEMS}/{item_id}").status_code == 404


def test_delete_unknown_item_is_404(client, user):
    assert client.delete(f"{ITEMS}/999999", headers=user.headers).status_code == 404
