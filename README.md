# Tharun Restaurant ERP — 10 Modules

Django 5.2, Django templates, HTML/CSS/JS, Supabase PostgreSQL (or local SQLite). Python 3.11+.

## Existing database: read this first
The Modules 1-7 ZIP had no migration files, so the `0001` files here were generated from its unchanged models.
1. Back up the database (see Backups).
2. If your own project folder already has migration files in `accounts/`, `menu/`, `tables/`, `bookings/` or `orders/`, keep yours and delete these copies, then run `python manage.py makemigrations`.
3. Run `python manage.py showmigrations`, then `python manage.py migrate --plan`. The plan should list only billing, inventory, suppliers, `accounts.0002` and Django's own pending items. If it wants to create existing tables, stop.
4. Run `python manage.py migrate`.

## Run locally (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env      # skip if you already have .env; make sure it has DJANGO_DEBUG=True
python manage.py migrate
python manage.py createsuperuser # new database only
python manage.py test            # with DATABASE_URL blank
python manage.py runserver
```
macOS/Linux: `source .venv/bin/activate` and `cp .env.example .env`. Open http://127.0.0.1:8000/.

**DEBUG now defaults to False.** Without `DJANGO_DEBUG=True` locally you will get a SECRET_KEY error or HTTPS redirects.

## Supabase
In Supabase choose **Connect → Session pooler**, copy the URI into `DATABASE_URL`, and keep `sslmode=require`. URL-encode special characters in the password.

**Secure the Data API:** Supabase can expose tables in the `public` schema through its REST API. Django does not use that API, so disable the Data API in project settings, or enable Row Level Security on every table. Check this before going live.

## Modules
| # | Module | What it does | Roles |
|---|---|---|---|
| 1 | Users & access | Custom user with roles, Django admin | Admin |
| 2 | Dashboard | Live cards per role, low-stock alerts | All |
| 3 | Menu | Categories and items, search | Staff view, Admin edit |
| 4 | Tables | Status board, Mark clean | Staff view, Admin edit |
| 5 | Bookings | Reservations, availability, public page | Admin, Cashier, Waiter manage |
| 6 | Orders | Dine-in and takeaway | Admin, Cashier, Waiter create |
| 7 | Kitchen KOT | Status workflow | Admin, Kitchen |
| 8 | Billing | Bills, discount, tax, part payments, invoice, receipt | Admin, Cashier |
| 9 | Inventory | Items, recipes, movements, history, low stock | Admin, Inventory |
| 10 | Suppliers | Suppliers, purchases, payments, report | Admin, Inventory (delete: Admin) |

Create staff in `/admin/` and set **Role** (new: Inventory Staff). The Django admin itself needs `is_staff`; a superuser has it.

## Workflow
1. Booking is checked in → table becomes Occupied.
2. Waiter creates an order for an available or occupied table.
3. Kitchen: Accept → Start Preparing (recipe stock is deducted once) → Ready → Complete (bill is created).
4. Cashier applies any discount and records payments. Ready orders can be billed early from the order page or Billing.
5. When every recent order at the table is paid, the table becomes Needs Cleaning and the booking Completed. Staff press **Mark clean**.

Inventory setup: add suppliers → add items → record purchases (adds stock and links supplier to item) → add recipes per menu item. Menu items without a recipe do not change stock.

Tax is `BILL_TAX_PERCENT` (default 5), stored on each bill when it is created. Confirm the correct rate and invoice requirements (for example GSTIN) with your accountant.

## Deploy (Render)
1. Push the folder to a private GitHub repository. Check `.env` is not included.
2. In Render: New → Blueprint, select the repository (`render.yaml`).
3. Set `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS=your-app.onrender.com`, `CSRF_TRUSTED_ORIGINS=https://your-app.onrender.com`.
4. Run migrations from your computer with `DATABASE_URL` pointing at Supabase (`python manage.py migrate`). Do this before first use and after each update.
5. New database only: `python manage.py createsuperuser` the same way.
6. Open the site, sign in, and run one test order through to payment.

Other hosts: use the same build command, the `Procfile`, and the same variables.

**HTTPS:** Render provides certificates, including for custom domains (add the domain to both host variables). Behind your own proxy it must send `X-Forwarded-Proto`. Raise `DJANGO_HSTS_SECONDS` to 31536000 once HTTPS is stable.

**Backups:** check what your Supabase plan includes, and also take your own dumps, then test restoring one:
```bash
pg_dump "$DATABASE_URL" --schema=public -Fc -f erp-$(date +%F).dump
pg_restore --no-owner -d "$TARGET_DATABASE_URL" erp-YYYY-MM-DD.dump
```
Store dumps privately; they contain customer data.

## Known limitations
- No refunds, payment voids, or bill cancellation. No online payment gateway: UPI/card references are typed in by the cashier.
- One bill per order; orders at the same table are not merged and bills cannot be split (part payments work).
- Orders cannot be edited after creation.
- Purchases and supplier payments cannot be edited or reversed. Correct stock with a "Used / wasted" or "Added" entry.
- Automatic usage may push stock below zero, so the kitchen is never blocked.
- Table release looks at orders from the last 24 hours.
- No login rate limiting, and the public booking page has no CAPTCHA or rate limit.
- Kitchen staff can still view menu, tables and bookings (including phone numbers), as before.
- Kitchen screen does not auto-refresh.

---

# Modules 11–15

| Module | Address | Who | Notes |
|---|---|---|---|
| 11 Purchases | /purchasing/ | Admin, Inventory | Request → admin approves → order → receive (adds stock, creates supplier purchase for payments). One item per request. |
| 12 Waste | /waste/ | Admin, Inventory | Reduces stock; cost from last purchase price unless entered. |
| 13 Employees | /employees/ | Admin, HR | ID EMP0001, search, profile. |
| 14 Attendance and payroll | /attendance/, /leave/, /payroll/ | Admin, HR | Absent days and days before joining reduce basic pay. Leave is paid. Unmarked days are not deducted. |
| 15 Reports | /reports/ | By role | Date range, Excel export, PDF through browser print. Profit and loss is cash-basis. |

## Setup (Windows, VS Code)

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env

In `.env` set `DJANGO_SECRET_KEY` and `DATABASE_URL` (Supabase → Connect → Session pooler). Then:

    python manage.py test          (run with DATABASE_URL blank: uses a temporary SQLite database)
    python manage.py makemigrations --check --dry-run
    (back up Supabase first)
    python manage.py migrate
    python manage.py createsuperuser   (skip if you already have an admin)
    python manage.py runserver

Set the HR role for a user in /admin/.

## Deploy on Render
Use `render.yaml`. Set `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS` (your-app.onrender.com) and
`CSRF_TRUSTED_ORIGINS` (https://your-app.onrender.com). The build step runs migrations.

## Verification status
Modules 11–15 were written without a Django runtime. Only Python syntax was checked.
Run the tests above before using real data.


## Online reservations and six-month demo data

- The public customer portal is available at `/bookings/online/` and is linked from the staff login page.
- Customers can reserve a table only, or add a food pre-order. A booking is confirmed only after the payment record succeeds.
- Food pre-orders are connected to the booking, table, billing record and Kitchen KOT. Kitchen tickets show the requested serving time and preparation start time; online tickets refresh every 30 seconds.
- The current payment button is **DEMO TEST MODE ONLY**. It simulates payment and does not collect money. Before public launch, integrate a payment provider (for example Razorpay) with server-side signature verification and verified webhooks. Never trust a browser redirect as proof of payment.
- Set `ONLINE_BOOKING_CHARGE` in `.env` to configure the table booking charge (default ₹200).
- After migrations, create sample records using `python manage.py seed_demo_data`. It generates six months of linked demo records across bookings, orders, kitchen, billing, inventory, suppliers, purchasing, waste, employees, attendance, payroll and reports. It does not delete existing records and can be run only once per database.
- Demo staff accounts are inactive and cannot sign in; use your existing admin account to review the records and create real staff users.
