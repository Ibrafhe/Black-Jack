# Architecture

Diagram: [open in Mermaid Live](https://mermaid.live/edit#base64:eyJjb2RlIjogImZsb3djaGFydCBMUlxuICAgIENbQ2xpZW50XSA8LS0-fEhUVFB8IEFbRmFzdEFQSSBhcHBdXG4gICAgQyA8LS0-fFdlYlNvY2tldHwgQVxuICAgIEEgPC0tPnxTUUxBbGNoZW15fCBEWyhTUUxpdGU6IHVzZXJzLCBsb3RzLCBiaWRzKV0iLCAibWVybWFpZCI6IHsidGhlbWUiOiAiZGVmYXVsdCJ9fQ==), picture: `docs/diagram.png`.

- `app/main.py`: the app, routers, the 409 handler, `/health`.
- `app/users.py`, `app/security.py`: sign up, login, JWT.
- `app/lots.py`: lots and bids over HTTP.
- `app/live.py`: WebSocket per lot: last 20 bids, join/leave, new bids.
- `app/models.py`: `users`, `lots` (owner), `bids` (lot, author). Schema changes go through `migrations/`.
