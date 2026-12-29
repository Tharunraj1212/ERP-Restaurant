# Update notes — 24 December 2026

## Changes in this package
- Dine-in order creation now lists only Available tables.
- The selected table is locked and checked again at save time, preventing simultaneous staff members from creating orders against the same table.
- A table cannot be marked Available from the cleaning screen while it still has an unpaid/non-terminal order or a checked-in booking.
- Table release checks all orders for that table, not only orders created in the previous 24 hours.
- Kitchen staff are limited to the Kitchen KOT workflow; they no longer have access to the general order list/details or menu/table pages.
- Menu and table list views now enforce waiter/cashier/admin access at the server, not only by hiding sidebar links.
- Payroll navigation/page title is labelled Salary Management for Admin and HR roles.

## Important table lifecycle
Available -> Occupied (order created) -> Cleaning (all relevant bills paid and booking closed) -> Available (cleaning confirmed).

The table must not be marked Available while cleaning or while an order/booking is still open.

## Validation performed
- Python source files passed Python bytecode compilation (`compileall`).
- Full Django checks and automated database tests were not run in this environment because Django and project dependencies are not installed here. Run the commands in the README on your Windows machine before using this build.

## Run and verify on Windows
1. Extract the ZIP to a new folder (keep your old project as backup).
2. Copy your existing `.env` into the extracted project root. Do not share it.
3. Activate the virtual environment and install requirements if needed.
4. Run `python manage.py check`, then `python manage.py migrate`, then `python manage.py runserver`.
5. Test table flow with a test table: create a dine-in order, confirm the table shows Occupied, pay the bill, confirm it shows Needs Cleaning, then mark clean and confirm Available.
6. Test role accounts separately: Kitchen should see only Kitchen KOT; HR should see Employees, Attendance and Salary Management; Waiter should see Menu, Tables, Bookings and Orders; Cashier should see order/table/booking/billing workflow; Admin should see all modules.

## Follow-up review and fixes (uploaded ZIP review)
- Confirmed Salary Management already has a payroll URL, view, template, and Admin/HR sidebar links; added a dashboard shortcut for users allowed by the existing HR permission check and made superuser navigation robust if the role field is stale.
- Strengthened table cleaning completion to lock the table row inside a database transaction while checking for unpaid/non-terminal orders and checked-in bookings before marking it available.
- Preserved the existing database schema and data; no migrations were added.
- Validation performed in this environment: Python compileall passed. Django runtime checks and database integration tests could not be run here because Django is not installed in this execution environment.
