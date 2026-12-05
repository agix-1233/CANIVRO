# Taleb 2026 Access baseline

`Taleb26.rar` was inspected read-only. The Access files were opened with Jackcess for catalog and table inspection. Embedded report storage was read as a compound document. Access code, the backup executable and the barcode ActiveX control were kept out of the inspection process and Git history.

| Archive item | Observed purpose |
| --- | --- |
| Stock and Accounts `FNET` databases | Access front ends with network table links. Each had links using two distinct historical UNC destinations for `EstTaleb26T.mdb`. Confirm the current production destination before rollout. |
| The other Stock and Accounts front ends | Local-link counterparts. The local Accounts file also contains two 38-row year-end cheque work tables. |
| `EstTaleb26T.mdb` | Shared data and lookup tables. The snapshot has 599 account records, 320 design records and 210 stock-detail records. |
| Two backup ZIP files | The April 1 backup database matches the bundled back end byte for byte. The March 31 backup holds a different snapshot. |
| Barcode control | A 32-bit Windows ActiveX component. The workstation must provide the existing compatible Access environment and printer. |

The database contains 25 document types and separate structures for detailed entries, cheques, opening and closing entries, currencies and stock postings. It includes sales and purchase returns, debit and credit notes, cash entries and invoice report variants. Some posting tables in this snapshot are empty, including stock document headers and sales detail tables. Use actual operator walkthroughs and anonymized documents to validate how each workflow is used today.

The 340 saved rows in `TBarcod1` contain seven distinct six-digit barcode values. Every value occurs for more than one size. The sizes observed there are M, L, XL and XXL. The label source also provides design, textile and size text. Keep existing barcode values and the distinction between the value encoded in the symbol and the size printed alongside it.

| Workflow | Evidence to check with an operator before replacing screens |
| --- | --- |
| Design setup and size/color stock | A design and color lookup, one existing inbound stock document, and quantities before and after at least one stock entry by size. |
| Invoices, sales and returns | One sale, purchase, sales return and purchase return. Compare numbering, stock impact, account postings, currencies, discounts and printed documents. |
| Accounts and cheques | Compare account balances, daily and grouped reports, cheques in/out and opening/closing entries. Include a transaction with an exchange rate and a cheque with a value date. |
| Labels | Use each active label format and compare its printed position, spacing and scanner output. See the [printing baseline](barcode-printing.md). |
| Shared LAN use | Verify on a separate test back end that a change entered from one workstation appears on the second after the normal refresh. Check that both shortcuts point to the intended shared back end. |

## Workstation trial

Start with a Windows workstation where the current shortcuts already work. Open the old shortcuts directly and through Canivro Workspace. Check that the same Access startup screen appears, and verify the Access version and the linked back-end path in both modules. Perform any test postings, deletions or end-of-year operations with a copy of the data whose links are confirmed to point to the test back end. Keep the working shortcuts available during the trial.

A replacement for the individual Access screens or database should carry the same fields, document types, reports, calculations and user-facing behavior. Use a side-by-side replay against the legacy workflows before proposing a cutover. For multiple sites, first confirm whether the workstations are on one LAN and what they must do during a connection loss. [Microsoft's guidance on sharing Access databases](https://support.microsoft.com/en-us/access/ways-to-share-an-access-desktop-database)
