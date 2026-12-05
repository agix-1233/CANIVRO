# Release readiness and legacy parity

The downloaded ZIP is an installable offline desktop preview. It is not yet certified as a drop-in replacement for the Taleb Access system.

## Evidence available

- The supplied archive identifies 22 Stock forms, 21 Accounts forms, 24 Stock reports, 13 Accounts reports, named queries, linked tables and saved barcode report geometry. See `access-baseline.md`, `legacy-object-map.md` and `barcode-printing.md`.
- The desktop app supports sign-in, role-limited Stock and Accounts work areas, contacts, variants, transactions, basic reports, PDFs, barcode labels, archive import, backups and administration. Automated tests cover selected posting, import, permissions and PDF cases.

## Not verified or implemented to full parity

- Each legacy form's exact visible button text, navigation, keyboard sequence, validations and side effects. Object names in the archive do not reveal the complete employee workflow.
- Every saved report's filters, grouping, totals and printed output. In particular, a dedicated Design Report workflow and all legacy cheque and account report variants remain outstanding.
- Full historical financial migration, exchange rates, statutory reports, year-end behavior, pricing and valuation rules.
- Physical barcode positioning and scanner output on the production printer, including driver-specific unprintable edges. Saved Access margins have been recovered, but physical equivalence has not been demonstrated.
- A central hub with multiple native workstation clients. The current desktop database is local; SQLite must not be shared by opening the same file over a network folder.
- Windows XP. The packaged Python 3.12 runtime targets Windows 10 and 11; XP requires a separate legacy architecture and security decision.

## Required acceptance evidence

On a copy of the production system, record one operator walkthrough for each active menu and form, representative sale/purchase/return/payment/cheque transactions, original printed invoices and reports, every active label sheet and its printer settings, and a two-workstation concurrency trial. Compare outputs and balances before moving real operations to Canivro.
