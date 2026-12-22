from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app import live, lots, users

app = FastAPI(title="Auction API")
app.include_router(users.router)
app.include_router(lots.router)
app.include_router(live.router)


@app.exception_handler(IntegrityError)
def conflict(request: Request, error: IntegrityError):
    return JSONResponse({"detail": "Conflict with existing data"}, status_code=409)


@app.get("/health")
def health():
    return {"status": "ok"}
