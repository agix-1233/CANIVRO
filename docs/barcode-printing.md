# Archived label layouts and print preview

The layout below comes from the embedded Access report bodies in both Stock front ends. Each report was matched to its saved query, record source and controls. This corrects the earlier page-setup mapping, which matched directory entries to unrelated report bodies.

| Access report | Data source | Left | Top | Right | Bottom | Slots across | Saved detail pitch |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `RBarcodex1` | `TBarcod` | 2,155 twips | 255 | 567 | 9,639 | 3 | 1,290 twips |
| `RBarcodex4` | `TBarcod4` | 1,701 twips | 1,134 | 314 | 4,536 | 4 | 1,175 twips |
| `RGroupLabel` | `TDesignGrouplabel` | 1,985 twips | 240 | 240 | 792 | 3 | 1,318 twips |

All three archived profiles use A4 portrait. The first two reports have one Access page-setup column with multiple barcode controls across each detail row. The design-group report uses three Access columns. The archived batch preview retains each source row, barcode string, size, and empty slot. Design-group pages can be filtered by the saved page number.

The new PDF uses the recovered page margins and detail pitch. Its barcode renderer uses Code 128 and places labels in the report's recovered printable width. Exact control placement, symbology settings inside the legacy ActiveX control, and physical printer calibration require testing. Report events and printer preferences on the original workstation may also affect output. [Access report margins](https://learn.microsoft.com/en-us/office/vba/api/access.report.prtmip) · [Access driver settings](https://learn.microsoft.com/en-us/office/vba/api/access.report.prtdevmode)

## Compare on the shop printer

1. In the original Stock program, print one representative batch from each report you use. Record the queue, paper and tray.
2. Import the Taleb database and use **Barcode labels → Archived label batches → Preview saved batch**. Keep the pitch field blank to use the saved default. Print with **Actual size** on the same printer and stock.
3. Overlay both pages. Compare the sheet edges, each column, and the final printed row, including partial batches. Measure differences in millimetres.
4. Scan at least one label from each column and size. Check the exact encoded string and the selected item variant. Repeat on each workstation that prints labels.
