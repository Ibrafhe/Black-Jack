"""Lab 25: search with ?q= and pages with ?after=.

Run: pytest tests/test_9_search_pages.py
"""
import uuid

import pytest

import service

ITEMS = f"/{service.ITEMS}"
# The text column of your item: title, dish, doctor or question.
TEXT = next((key for key, value in service.NEW_ITEM.items() if isinstance(value, str)), None)


def marker() -> str:
    """A word that no other item in test.db has."""
    return "zq" + uuid.uuid4().hex[:6]


@pytest.fixture
def make_text(make_item):
    """make_text("Blue lamp") creates an item whose text column is "Blue lamp"."""
    if TEXT is None:
        pytest.fail("NEW_ITEM in service.py has no text field")

    def make(text: str) -> dict:
        return make_item({**service.NEW_ITEM, TEXT: text})

    return make


def ids(r) -> list[int]:
    assert r.status_code == 200, f"GET {r.request.url} gave {r.status_code}: {r.text}"
    return [row["id"] for row in r.json()]


def test_search_finds_a_word_inside_the_text(client, make_text):
    word = marker()
    found = make_text(f"Blue {word} lamp")
    make_text("Blue lamp")
    r = client.get(ITEMS, params={"q": word})
    assert ids(r) == [found["id"]], (
        f"GET {ITEMS}?q={word} must give only the item with {word!r} in {TEXT}: "
        f"add .where(<Item>.{TEXT}.icontains(q, autoescape=True))"
    )


def test_search_ignores_case(client, make_text):
    word = marker()
    found = make_text(f"Blue {word} lamp")
    make_text("Blue lamp")
    r = client.get(ITEMS, params={"q": f"BLUE {word.upper()}"})
    assert ids(r) == [found["id"]], "?q= must not care about big and small Latin letters: use icontains"


def test_search_with_no_match_gives_empty_list(client, make_text):
    make_text(f"Blue {marker()} lamp")
    r = client.get(ITEMS, params={"q": marker()})
    assert ids(r) == [], "no item has this word, so the answer is []"


@pytest.mark.parametrize("sign", ["%", "_"])
def test_search_sign_is_just_a_letter(client, make_text, sign):
    found = make_text(f"Sale 50{sign} {marker()}")
    make_text(f"Plain {marker()}")
    r = client.get(ITEMS, params={"q": sign, "limit": 1000})
    rows = r.json() if r.status_code == 200 else []
    assert found["id"] in ids(r), f"?q={sign} must find the item with {sign!r} in {TEXT}"
    others = [row[TEXT] for row in rows if sign not in str(row[TEXT])]
    assert not others, (
        f"?q={sign} also gave items without {sign!r}: {others[:3]}. In LIKE, {sign!r} means "
        f"{'any text' if sign == '%' else 'any one letter'}. Use icontains(q, autoescape=True)"
    )


def test_search_works_with_limit(client, make_text):
    word = marker()
    make_text("Lamp without the word")
    for n in range(3):
        make_text(f"Lamp {n} {word}")
    r = client.get(ITEMS, params={"q": word, "limit": 2})
    assert len(ids(r)) == 2, f"?q={word}&limit=2 must give 2 of the 3 found items"
    assert all(word in row[TEXT] for row in r.json()), f"?q={word} gave items without {word!r}"


def test_search_too_long_is_422(client):
    r = client.get(ITEMS, params={"q": "x" * 51})
    assert r.status_code == 422, (
        f"?q= with 51 letters must give 422, got {r.status_code}: "
        "q: Annotated[str | None, Query(min_length=1, max_length=50)] = None"
    )


def test_after_gives_the_next_rows(client, make_item):
    made = [make_item()["id"] for _ in range(5)]
    r = client.get(ITEMS, params={"after": made[1], "limit": 2})
    assert ids(r) == made[2:4], (
        f"?after={made[1]}&limit=2 must give the 2 items with the next ids {made[2:4]}: "
        "add .where(<Item>.id > after) before order_by"
    )


def test_after_does_not_skip_a_row_when_one_is_deleted(client, make_item, user):
    made = [make_item()["id"] for _ in range(4)]
    page1 = ids(client.get(ITEMS, params={"after": made[0] - 1, "limit": 2}))
    assert page1 == made[:2], f"page 1 (?after={made[0] - 1}&limit=2) must be {made[:2]}"
    # Someone deletes a row from page 1 while we read it. With offset=2 the next
    # page would start one row too far and item made[2] would never be shown.
    client.delete(f"{ITEMS}/{made[0]}", headers=user.headers)
    page2 = ids(client.get(ITEMS, params={"after": page1[-1], "limit": 2}))
    assert page2 == made[2:4], f"page 2 (?after={page1[-1]}&limit=2) must be {made[2:4]}, nothing skipped"


def test_after_with_q(client, make_text):
    word = marker()
    first = make_text(f"Lamp {word}")["id"]
    make_text("Lamp without the word")
    rest = [make_text(f"Chair {word}")["id"], make_text(f"Table {word}")["id"]]
    r = client.get(ITEMS, params={"q": word, "after": first})
    assert ids(r) == rest, f"?q={word}&after={first} must give the found items after id {first}: {rest}"


def test_after_below_zero_is_422(client):
    r = client.get(ITEMS, params={"after": -1})
    assert r.status_code == 422, (
        f"?after=-1 must give 422, got {r.status_code}: "
        "after: Annotated[int | None, Query(ge=0)] = None"
    )
