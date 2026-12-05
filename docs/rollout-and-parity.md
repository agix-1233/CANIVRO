# Canivro rollout and workflow acceptance

Canivro Workspace can be trialled independently of a stock or accounting migration. Use the existing Stock and Accounts shortcuts as the comparison point. The person who operates each workflow should run the trial with their usual Windows account, printer and scanner.

## Workstation and data

| Check | Pass condition |
| --- | --- |
| Windows and Access | Record the Windows edition and architecture, Access version and bitness, and the working legacy shortcut for each workstation. Both modules open from the workspace with their normal startup screen and permissions. |
| Shared database | A designated main computer hosts the shared Access back end. Each workstation opens its own front end through its existing network-ready shortcut. Confirm every linked table used by both modules resolves to the intended database. |
| Two workstations | On an isolated test copy, record a stock entry on one workstation and verify the expected quantity on the other after the normal refresh. Have two staff members try a concurrent edit and record the existing lock or conflict behavior. |
| Backup and restore | Record who manages the backup, when the last successful backup ran and how much work could be reconstructed if the main machine fails. Restore a copy to an isolated location and reconcile representative stock totals, account totals and the most recent documents. |
| Labels and invoices | Both original and workspace-launched reports print the same pages. Test the active barcode layouts, every label position, a partial page and the scanner, plus the invoice and cheque formats the business actually uses. |
| Operational fallback | Operators can return to their usual Stock and Accounts shortcuts during a workspace issue. The main computer and one backup copy have identified owners. |

Run test postings on a copy with no access to the production share. Verify the final link destinations after startup to catch any startup code that refreshes table links. Keep recovery copies outside the active data folder. Use a maintenance window for the Access back-end backup method if it requires exclusive access. [Microsoft Access backups](https://support.microsoft.com/en-us/access/protect-your-data-with-backup-and-restore-processes)

## Before replacing a screen or buying infrastructure

- **Stock.** Record how the team identifies each design, color, size and stock location. Compare opening quantities, receipts, deductions, returns and on-hand quantities. Capture the role of the factory and wholesale shop where the legacy screens distinguish them.
- **Accounts.** Record each document type the team uses, its number series, date and value-date handling, expected debit and credit accounts, currency and exchange-rate behavior, and approval or correction steps. Compare entries and totals using the team’s accounting periods and currencies. Cover discounts, returns, cheques and closed periods with the accounts operator.
- **Commercial documents.** Keep a scrubbed example of every active invoice, statement, daily report, stock report and barcode sheet. Compare values, sorting, pagination and print alignment. Preserve the operator’s usual sequence, lookups and keyboard interactions during a screen change.
- **Data migration.** Use the legacy keys in a repeatable trial import. Reconcile record counts and exceptions, linked balances by account and currency, stock by design, color and size, and the values scanners read. Pick a single authoritative writer for the transition with a plan for documenting transactions during rollback.
- **Remote locations.** Confirm which stores and factories share a LAN, their expected number of concurrent users, and what they need to do during an outage. Keep those requirements separate from the local workstation launch. Use them to evaluate a server-backed database with the owner if the business later needs cross-site operation. [Microsoft Access sharing options](https://support.microsoft.com/en-us/access/ways-to-share-an-access-desktop-database)

Keep a short acceptance record for each change with the version, workstation, operator, test document, expected result and outcome. Use sanitized examples in GitHub. Keep customer records, credentials and printer queues with internal names in the business's own storage.
