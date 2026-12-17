# Report, lab 24

**Name:**
**Group:**

## PR

- My `speed` PR:

## Numbers from `python bench.py`

| Request | Before: queries | Before: ms | After selectinload: queries | After selectinload: ms | After index: ms |
|---|---|---|---|---|---|
| `GET /items?limit=50` | 49 | 10.0 | 2 | 5.0 | 5.4 |
| `GET /items/1/actions` | 431 | 79.2 | 3 | 19.7 | 15.9 |
| `GET /items/2/actions` | 90 | 25.6 | 3 | 13.6 | 5.7 |

SQLite plan before the index: `SCAN bids`

SQLite plan after the index: `SEARCH bids USING INDEX ix_bids_lot_id (lot_id=?)`

## Check

Your item list showed 50 items but made fewer than 51 queries even before the fix. Why? (Hint: step 4 of `n-plus-1.html`.)

Several lots have the same owner. Once a user is loaded, SQLAlchemy takes it from the session's identity map without a new query.

Why not put `index=True` on every column? One sentence.

Each index takes space and must be updated on writes, so it is worth it only for columns we often search, filter or join by.
