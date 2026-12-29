# Modules 6 and 7 integration notes

New apps: `orders` and `kitchen`.

Order model references the existing `menu.MenuItem`, `tables.Table`, and `accounts.User` models. Kitchen is a workflow over the Order model and intentionally does not duplicate order data.

Run `python manage.py makemigrations` followed by `python manage.py migrate` from the project root. Back up an existing database first.

The root route uses `dashboard.root_views.site_entry`: authenticated sessions go to `dashboard:home`; unauthenticated requests receive the existing login page. Django Admin's “View site” link targets `/`, so it now returns to the dashboard for logged-in staff/admin.
