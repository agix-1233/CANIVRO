# Bring Taleb data into Canivro

1. Extract the original Taleb archive separately and keep its files intact.
2. Extract the Canivro Windows ZIP, open **Start Canivro.cmd**, and create your administrator.
3. Select **Import Access data** on the empty overview or go to **Administration → Import Access database**. Choose the actual linked data back end, usually `EstTaleb26T.mdb` in the Taleb archive. The ZIP includes the Access reader and its runtime.
4. Select **Review database**. Compare the variant count, contacts, categories and opening units to your own back end before posting. **Import opening data** loads those records into an empty Canivro database and also preserves the source. **Keep archive only** retains the source without creating opening postings.
5. Use **Administration → Browse archived tables** to search, export CSV or download the exact original MDB. The import stays in the Canivro data directory. It is disabled in the hosted demo.

## Reconciliation scope

The supplied Taleb data back end was read with Jackcess and reconciled to 36 user tables, 2,882 source rows, 599 contacts, 27 categories, 1,280 size and color variants, and 79,995 opening units. Canivro follows the archived stock rule of inbound less outbound quantities by color and size, uses the archived price-component sum, and retains barcode aliases. Opening quantities post to **Main warehouse** because the source stock total does not split that quantity by Canivro location. Legacy account roles are imported as Both and can be reviewed and narrowed.

The MDB and all its local tables are preserved together, including historical accounts, cheques, and document configuration. Historical entries do not become new Canivro journal postings. Reconcile opening receivables, payables and cheques separately. Review later database copies if the team has continued working since the supplied snapshot. The original report and form definitions live in the separately supplied Access front ends.

## Report and document preview

**Reports → Print preview** uses the selected date range, layout and contact where applicable. Open a posted document and choose **Print preview** for an A4 copy. Use the integrated PDF toolbar for zoom and print, or choose **Save PDF**. The standalone layouts cover Canivro stock, activity, journal, trial balance, contact activity and posted documents. They repeat column headers across pages and retain currencies on the report. Invoice PDFs use the archived Stock invoice outer margins of 360 left, 480 top, 279 right and 904 bottom twips. The document layout within that rectangle is new. Compare any legacy report needed for the business with the [Access object inventory](legacy-object-map.md).

Use the [barcode guide](barcode-printing.md) for the recovered print settings and sample-sheet comparison. Check the shared database from two Windows PCs before cutover. Enter a delivery, sale and partial return, then verify the stock balance and postings from both stations. Restore a backup to a separate test instance and compare those records.
