from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_session
from app.live import manager
from app.models import Bid, Lot, User
from app.schemas import BidIn, BidOut, LotIn, LotOut, LotPatch
from app.security import current_user

router = APIRouter(prefix="/lots")


def find_lot(lot_id: int, session: Session = Depends(get_session)) -> Lot:
    lot = session.get(Lot, lot_id)
    if lot is None:
        raise HTTPException(404, "Lot not found")
    return lot


def own_lot(lot: Lot = Depends(find_lot), user: User = Depends(current_user)) -> Lot:
    if lot.owner_id != user.id:
        raise HTTPException(403, "Not your lot")
    return lot


@router.post("", response_model=LotOut, status_code=201)
def create_lot(payload: LotIn, user: User = Depends(current_user), session: Session = Depends(get_session)):
    lot = Lot(**payload.model_dump(), owner=user)
    session.add(lot)
    session.commit()
    return lot


@router.get("", response_model=list[LotOut])
def list_lots(
    limit: int = Query(20, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    q: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    after: Annotated[int | None, Query(ge=0)] = None,
    session: Session = Depends(get_session),
):
    stmt = select(Lot).options(selectinload(Lot.owner))
    if q is not None:
        stmt = stmt.where(Lot.title.icontains(q, autoescape=True))
    if after is not None:
        stmt = stmt.where(Lot.id > after)
    stmt = stmt.order_by(Lot.id).limit(limit).offset(offset)
    return session.scalars(stmt).all()


@router.get("/{lot_id}", response_model=LotOut)
def get_lot(lot: Lot = Depends(find_lot)):
    return lot


@router.patch("/{lot_id}", response_model=LotOut)
def change_lot(payload: LotPatch, lot: Lot = Depends(own_lot), session: Session = Depends(get_session)):
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(lot, key, value)
    session.commit()
    return lot


@router.delete("/{lot_id}", status_code=204)
def delete_lot(lot: Lot = Depends(find_lot), user: User = Depends(current_user),
               session: Session = Depends(get_session)):
    if lot.owner_id != user.id and user.role != "admin":
        raise HTTPException(403, "Not your lot")
    session.execute(delete(Bid).where(Bid.lot_id == lot.id))
    session.delete(lot)
    session.commit()


@router.post("/{lot_id}/bids", response_model=BidOut, status_code=201)
async def create_bid(
    payload: BidIn,
    lot: Lot = Depends(find_lot),
    user: User = Depends(current_user),
    session: Session = Depends(get_session),
):
    bid = Bid(amount=payload.amount, lot_id=lot.id, author=user)
    session.add(bid)
    session.commit()
    await manager.send_bid(bid.lot_id, BidOut.model_validate(bid))
    return bid


@router.get("/{lot_id}/bids", response_model=list[BidOut])
def list_bids(
    lot: Lot = Depends(find_lot),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    stmt = select(Bid).options(selectinload(Bid.author)).where(Bid.lot_id == lot.id).order_by(Bid.id).limit(limit).offset(offset)
    return session.scalars(stmt).all()
