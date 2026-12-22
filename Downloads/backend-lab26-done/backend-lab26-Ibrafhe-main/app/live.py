from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import engine
from app.models import Bid, Lot
from app.schemas import BidIn, BidOut
from app.security import user_from_token

router = APIRouter()


class Manager:
    """Who is watching which lot. Lives in memory, so it works with one server process."""

    def __init__(self):
        self.rooms: dict[int, set[WebSocket]] = {}

    async def send(self, lot_id: int, event: dict):
        for socket in list(self.rooms.get(lot_id, ())):
            try:
                await socket.send_json(event)
            except (WebSocketDisconnect, RuntimeError):
                self.rooms[lot_id].discard(socket)

    async def send_bid(self, lot_id: int, bid: BidOut):
        await self.send(lot_id, {"type": "bid", **bid.model_dump()})


manager = Manager()


@router.websocket("/ws/lots/{lot_id}")
async def watch_lot(socket: WebSocket, lot_id: int, token: str = ""):
    with Session(engine) as session:
        user = user_from_token(session, token)
        if user is None or session.get(Lot, lot_id) is None:
            await socket.accept()
            await socket.close(code=1008)
            return
        user_id, name = user.id, user.name
        stmt = (select(Bid).options(selectinload(Bid.author))
                .where(Bid.lot_id == lot_id).order_by(Bid.id.desc()).limit(20))
        history = [{"type": "bid", **BidOut.model_validate(b).model_dump()}
                   for b in reversed(session.scalars(stmt).all())]

    await socket.accept()
    await socket.send_json({"type": "history", "bids": history})
    room = manager.rooms.setdefault(lot_id, set())
    room.add(socket)
    try:
        await manager.send(lot_id, {"type": "join", "user": name, "online": len(room)})
        while True:
            try:
                payload = BidIn.model_validate_json(await socket.receive_text())
            except ValidationError:
                await socket.send_json({"type": "error", "detail": "Send {\"amount\": positive integer}"})
                continue
            with Session(engine) as session:
                if session.get(Lot, lot_id) is None:
                    await socket.close(code=1008)
                    break
                bid = Bid(amount=payload.amount, lot_id=lot_id, author_id=user_id)
                session.add(bid)
                session.commit()
                saved = BidOut.model_validate(bid)
            await manager.send_bid(lot_id, saved)
    except WebSocketDisconnect:
        pass
    finally:
        room.discard(socket)
        await manager.send(lot_id, {"type": "leave", "user": name, "online": len(room)})
