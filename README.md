# Polar Ops: Indian Antarctic station management (Django + SQLite)
    pip install -r requirements.txt
    python manage.py migrate && python manage.py seed
    python manage.py runserver
## Three parts (logins)
| Part | Username | Password | Sees |
|---|---|---|---|
| Head Office | admin | admin123 | all stations + /admin/ panel |
| Maitri | maitri | Maitri@2026 | only Maitri |
| Bharati | bharati | Bharati@2026 | only Bharati |
Change these passwords before any real use. Set DEMO_HINTS=0 to hide the demo buttons on the login page.
Link new users to a station in /admin/ -> Profiles (empty station = Head Office).
## Vercel
Push to GitHub, import in Vercel, set SECRET_KEY. SQLite lives in /tmp there and resets when idle (demo only).

## Who can do what
| | Head Office (admin) | Station (maitri / bharati) |
|---|---|---|
| Incidents | view all, **resolve** | **log** and view own |
| Supplies | view all, **set minimum levels**, **dispatch / reject** resupply requests | **add items**, **update stock**, **request resupply** (own station only) |
| Commands | send to any station | send to own station |
