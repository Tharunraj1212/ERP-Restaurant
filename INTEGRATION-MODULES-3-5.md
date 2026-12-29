# Modules 3–5 integration notes

Modules 3–5 have already been copied into this combined project and connected to the Module 1–2 Django configuration. You do not need to copy folders manually when using this ZIP.

## Changes already applied

- Registered `menu`, `tables` and `bookings` in `INSTALLED_APPS`.
- Added `/menu/`, `/tables/` and `/bookings/` URL routes.
- Added Menu, Table and Booking links to the existing dashboard sidebar.
- Updated the Module 3–5 templates to extend the real `dashboard/base.html` layout.
- Matched the Module 3–5 role checks to Module 1 roles: `admin`, `cashier`, `waiter`, and `kitchen`.
- Allowed Admin, Cashier and Waiter to manage bookings; menu and table changes remain Admin-only.

## First database setup

Run these commands from the folder containing `manage.py`:

```powershell
python -m pip install -r requirements.txt
python manage.py makemigrations accounts menu tables bookings
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

`accounts` is included because Module 1 defines a custom `accounts.User` model.

## Quick tests

1. Sign in as Admin and open `/menu/`, `/tables/` and `/bookings/`.
2. Add one category and menu item, then add a table.
3. Create a booking for a future date, assign a table and confirm it.
4. Open `/bookings/online/` while logged out and submit a request; it should be created as Pending.
5. Sign in as Waiter and verify the list pages are viewable but admin-only add/edit/delete actions are unavailable.

The public booking page is a development/demo feature. Add rate limiting or CAPTCHA and production security settings before public deployment.
