# Report, lab 25

**Name:**
**Group:**

## PR

- My `search` PR:

## Numbers from `python bench.py`

| Request | Before: first id | After: rows | After: first id | After: ms |
|---|---|---|---|---|
| `?limit=20&offset=99000` | 99001 | 20 | 99001 | 4.6 |
| `?limit=20&after=99000` | 1 | 20 | 99001 | 2.8 |
| `?q=green&limit=20` | 1 | 20 | 11 | 2.8 |
| `?q=nothing&limit=20` | 1 | 0 | - | 16.0 |

`SQL only` lines after your changes:

| SQL only | ms | SQLite plan |
|---|---|---|
| `offset=99000` | 1.27 | SCAN lots |
| `after=99000` | 0.05 | SEARCH lots USING INTEGER PRIMARY KEY (rowid>?) |
| `q=nothing` | 15.65 | SCAN lots |

## Check

I searched for a Russian word in small letters. What I typed, what was in the item, and what I got:

I typed `велосипед`, the item title was `Велосипед`, I got `[]`.

Why? One sentence.

SQLite changes the case of Latin letters only, so for it `В` and `в` are different letters.

Page 1 was `?limit=3`. Then someone deleted one of those 3 items. Which item does `?limit=3&offset=3` never show? (Hint: `pages.html`.)

The item that was 4th before the delete: it moves to the 3rd place and `offset=3` skips it.

`q=green` and `q=nothing` both have the plan `SCAN`, but `q=nothing` is much slower. Why? One sentence.

`q=green` stops after it finds 20 rows, but `q=nothing` has no matches and reads all 100 000 rows.

SQLite changes the case of Latin letters only, so for it `В` and `в` are different letters.
