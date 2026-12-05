# Barcode printing baseline

The saved page setup was recovered from the embedded report records of both Stock front ends in the archive. Both front ends contained byte-identical saved report and report delta streams for these three reports. The margins below represent the archived report design. Access event code, the Windows printer driver and printer hardware can affect how the page prints on the current workstation.

| Report | Left | Top | Right | Bottom | Paper |
| --- | ---: | ---: | ---: | ---: | --- |
| `RBarcodex1` | 360 twips / 6.35 mm | 360 / 6.35 mm | 279 / 4.92 mm | 845 / 14.90 mm | A4 portrait |
| `RBarcodex4` | 360 twips / 6.35 mm | 360 / 6.35 mm | 240 / 4.23 mm | 845 / 14.90 mm | A4 portrait |
| `RGroupLabel` | 196 twips / 3.46 mm | 172 / 3.03 mm | 196 / 3.46 mm | 792 / 13.97 mm | A4 portrait |

Both barcode reports have one Access page-setup column. The four-label arrangement is defined in the report itself, which reads four sets of label fields in each source row. Multiplying the Access page-setup column count would change the print layout. The group-label report has two Access columns and an across-then-down layout.

The saved printer descriptors reference an HP LaserJet 1300 PCL 6 for both barcode reports and a Canon Bubble-Jet S400 for the group-label report. A stored descriptor identifies the archived configuration. Confirm the actual queue, driver and paper tray on the working station separately. Local queue names, ports and their identifiers are workstation details. [Access report margins](https://learn.microsoft.com/en-us/office/vba/api/access.report.prtmip) · [Access printer names](https://learn.microsoft.com/en-us/office/vba/api/access.report.prtdevnames) · [Access driver settings](https://learn.microsoft.com/en-us/office/vba/api/access.report.prtdevmode)

## Validate with the existing sheet stock

1. From the working Stock shortcut, record the label report in use and print one representative page on the current printer. Record the printer queue, driver version, paper and tray. Include rows with the shortest and longest visible design or textile text.
2. Launch Stock from Canivro Workspace and print the same batch through the same report and queue. Include a partial batch and a final row to catch pagination, drift and clipping at the page edges.
3. Overlay the two sheets. Compare the first label, every column and the last printed row. Measure the sheet edges, label gaps and positions in millimetres against the baseline.
4. Scan at least one label in each printed column and size using the shop’s scanner. Check the exact numeric string against the original and verify the size shown on the label separately.
5. Repeat on another workstation if that workstation prints labels. Use the existing production shortcuts while any driver or physical alignment difference is investigated.
