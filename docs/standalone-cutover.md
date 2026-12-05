# Opening data and barcode verification

## Reconcile an opening export

Use a test data directory and create its administrator first. Export and review these UTF-8 CSVs from a copy of the Access data.

| File | Headers |
| --- | --- |
| Variants | `sku,design,color,size,category,barcode,price,currency`, with optional `textile` |
| Contacts | `code,name,kind`, with optional `phone,address` |
| Opening stock | `sku,location,qty` |

Create one variant per design, color and size. Preserve existing barcode strings including leading zeroes. Shared design barcodes are allowed. The posting screen asks the operator to choose when several variants match a scan. Preserve account codes in the contact export. Contact types are Customer, Supplier and Both. Agree on the scale and source currency of opening prices and quantities before import. Treat old invoices, cheques and account balances as separate reconciliation work. The opening import handles variants, contacts and stock quantities.

```powershell
.\Canivro.exe import-opening --data "C:\Canivro\TestData" --variants variants.csv --contacts contacts.csv --opening opening.csv --date 2026-12-05
```

This runs a dry run. Compare the counts with the reviewed exports. Run again with `--commit` to load into the empty transaction database. Confirm stock by location and variant and sample old barcodes on the scanner.

## Print on the shop printer

Canivro's PDF profiles use A4 portrait and the archived page margins. See [the original settings](barcode-printing.md). Use Actual size on the same printer and tray. Start with the adjustable row height, print samples, and overlay them against the Access sheets. Check labels at both edges and the final row and scan the whole printed code. The replacement uses Code 128. Verify that its symbology and label pitch work with the shop's scanners and stock before changing printed labels in production.

## Check the shared database

On an isolated trial, sign in from two Windows PCs using separate Canivro accounts. Enter a delivery on one, verify the balance from the second, post a sale and a partial return, then compare the movement and journal totals. Take a backup while the app is running and verify that the separate restore gives the expected documents and balances.
