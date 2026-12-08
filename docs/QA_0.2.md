# OSKOLKI 0.2 — QA / visual pass

- Python 3.13 environment: `python -m pytest -q`: 4 passed.
- `node --check static/app.js`: passed.
- Browser smoke: blocked by environment (ERR_BLOCKED_BY_ADMINISTRATOR). Not a successful UI test.
- Fixed contact counter including blocked/banned peers; added regression checks for case-insensitive nickname collisions, invalid age/photo, editor permissions, duplicate likes, contact authorization, closed posts and moderation.
- CSS refresh: graphite surfaces, restrained accents, hero typography, navigation, compact responsive layout. No new functional screens.
- Real Telegram, mobile keyboard/safe areas, load, Docker and visual screenshots remain unverified.
- Run tests only with temporary database; never use production data.
