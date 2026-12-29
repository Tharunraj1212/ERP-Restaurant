# Online Booking + Six-Month Demo Data Update

## Added
- Separate public customer portal at `/bookings/online/`, linked from the staff login page.
- Table-only booking payment and optional food pre-order payment. The total is booking charge + food subtotal + configured food tax.
- A paid booking is assigned an available table and marked confirmed.
- Online food pre-orders create a linked Order, Bill and Payment record.
- Kitchen tickets display the serving time and calculated preparation start time. Early preparation is blocked until the configured preparation window begins; the KOT board refreshes every 30 seconds.
- Admin, cashier and waiter can monitor online bookings and payment state; kitchen can monitor food orders. Booking list refreshes every 30 seconds.
- `seed_demo_data` command creates six months of sample records across the ERP modules, plus a future paid online food order for kitchen testing. It preserves existing records and refuses to run twice.
- Added automated tests for table-only and food pre-order flows.

## Important payment limitation
The payment action is a **DEMO TEST MODE** simulation only. It does not charge real UPI, card or bank accounts. The simulation endpoint returns 404 when `DEBUG=False`. A real gateway such as Razorpay must be configured with server-side signature verification and verified webhooks before accepting real customer payments.

## Apply update to the existing local project
1. Keep a backup of the existing project folder.
2. Extract this ZIP into the same project folder and choose **Replace files** when Windows asks. This archive intentionally does not include `.env`, `db.sqlite3`, or `.venv`, so those local files should remain untouched.
3. Open PowerShell in the project folder and activate the existing virtual environment.
4. Run `python manage.py migrate`.
5. Run `python manage.py test`.
6. Run `python manage.py seed_demo_data` once.
7. Run `python manage.py runserver`, then visit `/` for staff login or `/bookings/online/` for the customer portal.

Do not point the new migrations at the existing Supabase database until its schema is backed up and checked for compatibility.
