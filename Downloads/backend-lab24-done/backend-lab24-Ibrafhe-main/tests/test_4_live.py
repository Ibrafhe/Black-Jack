"""Lesson 4. Run: pytest tests/test_4_live.py
If a test stops with "Timeout", an event it waits for was never sent."""
import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import ITEMS, has_fields, sign_up
import service

ACTIONS, ACTION = service.ACTIONS, service.ACTION


@pytest.fixture
def user(client):
    person = sign_up(client)
    assert person.headers, "lesson 3 first: POST /users and POST /auth/token"
    return person


@pytest.fixture
def other(client):
    person = sign_up(client)
    assert person.headers, "lesson 3 first: POST /users and POST /auth/token"
    return person


def address(item_id, person=None) -> str:
    url = f"/ws/{service.ITEMS}/{item_id}"
    return f"{url}?token={person.token}" if person else url


def join(ws) -> dict:
    """The two events that open every connection: history, then our own join."""
    history = ws.receive_json()
    assert history["type"] == "history", history
    joined = ws.receive_json()
    assert joined["type"] == "join", joined
    return history


def test_no_token_is_closed_with_1008(client, make_item):
    item = make_item()
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(address(item["id"])) as ws:
            ws.receive_json()
    assert closed.value.code == 1008


def test_unknown_item_is_closed_with_1008(client, user):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(address(999999, user)) as ws:
            ws.receive_json()
    assert closed.value.code == 1008


def test_history_of_a_new_item_is_empty(client, make_item, user):
    item = make_item()
    with client.websocket_connect(address(item["id"], user)) as ws:
        assert join(ws) == {"type": "history", ACTIONS: []}


def test_join_tells_who_is_online(client, make_item, user, other):
    item = make_item()
    with client.websocket_connect(address(item["id"], user)) as first:
        join(first)
        with client.websocket_connect(address(item["id"], other)) as second:
            join(second)
            assert first.receive_json() == {"type": "join", "user": other.name, "online": 2}


def test_leave_is_sent_to_the_others(client, make_item, user, other):
    item = make_item()
    with client.websocket_connect(address(item["id"], user)) as first:
        join(first)
        with client.websocket_connect(address(item["id"], other)) as second:
            join(second)
            first.receive_json()
        assert first.receive_json() == {"type": "leave", "user": other.name, "online": 1}


def test_action_reaches_everyone_watching(client, make_item, user, other):
    item = make_item()
    with client.websocket_connect(address(item["id"], user)) as first:
        join(first)
        with client.websocket_connect(address(item["id"], other)) as second:
            join(second)
            first.receive_json()
            second.send_json(service.NEW_ACTION)
            event = first.receive_json()
            assert event["type"] == ACTION and event["author"] == other.name, event
            assert "id" in event and has_fields(event, service.NEW_ACTION), event
            assert second.receive_json() == event


def test_action_is_saved_first(client, make_item, user):
    item = make_item()
    with client.websocket_connect(address(item["id"], user)) as ws:
        join(ws)
        ws.send_json(service.NEW_ACTION)
        event = ws.receive_json()
    saved = client.get(f"{ITEMS}/{item['id']}/{ACTIONS}").json()
    assert [a["id"] for a in saved] == [event["id"]]


def test_other_items_do_not_hear_it(client, make_item, user, other):
    one, two = make_item(), make_item()
    with client.websocket_connect(address(two["id"], user)) as first:
        join(first)
        with client.websocket_connect(address(one["id"], other)) as second:
            join(second)
            second.send_json(service.NEW_ACTION)
            second.receive_json()
            first.send_json(service.NEW_ACTION)
            assert first.receive_json()["author"] == user.name, "an event from another item came in"


def test_bad_action_gets_an_error_only(client, make_item, user):
    item = make_item()
    with client.websocket_connect(address(item["id"], user)) as ws:
        join(ws)
        ws.send_json(service.BAD_ACTION)
        assert ws.receive_json()["type"] == "error"
    assert client.get(f"{ITEMS}/{item['id']}/{ACTIONS}").json() == []


def test_history_has_earlier_actions_oldest_first(client, make_item, user, other):
    item = make_item()
    url = f"{ITEMS}/{item['id']}/{ACTIONS}"
    ids = [client.post(url, json=service.NEW_ACTION, headers=user.headers).json()["id"] for _ in range(3)]
    with client.websocket_connect(address(item["id"], other)) as ws:
        history = join(ws)
    assert [a["id"] for a in history[ACTIONS]] == ids
    assert history[ACTIONS][0]["type"] == ACTION


def test_history_keeps_only_the_last_20(client, make_item, user):
    item = make_item()
    url = f"{ITEMS}/{item['id']}/{ACTIONS}"
    ids = [client.post(url, json=service.NEW_ACTION, headers=user.headers).json()["id"] for _ in range(25)]
    with client.websocket_connect(address(item["id"], user)) as ws:
        history = join(ws)
    assert [a["id"] for a in history[ACTIONS]] == ids[5:]
