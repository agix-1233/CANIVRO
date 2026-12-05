# Legacy reports, sections and categories

The archived local and network versions have the same named forms, reports and public saved queries within each module. Internal generated form and combo box queries differ. Keep each workstation’s working shortcut as its entry point. Object names establish the scope of the review. Use a Windows Access walkthrough to record the menu wording, buttons and order the operators see.

| Module | Forms | Report objects | Named saved queries | Linked table objects |
| --- | ---: | ---: | ---: | ---: |
| Stock | 22 | 24 | 28 | 36 |
| Accounts | 21 | 13 | 49 | 36 |

## Report checklist

Test each active report with the operator who uses it. Capture the menu entry, filters, defaults, grouping, column headings, summaries, language, export behavior, page breaks and printer. Several names also identify report components or legacy printer variants.

| Module and area | Access report objects |
| --- | --- |
| Stock barcode and labels | `RBarcodex1`, `RBarcodex4`, `RGroupLabel` |
| Stock designs and catalog | `RDesignGroup`, `RDesignReport`, `R_Table1` |
| Stock invoice and design invoice | `RInvoice`, `RInvoiceDesign`, `RSubreportInvoice`, `RSubreportInvoiceDesign` |
| Stock cheques and bonds | `RBonds`, `RCheque`, `RChequeHP840`, `RChequeHPLaserjet1300` |
| Stock query reports and summaries | `R_Q_Table3`, `R_Q_Table4`, `R_Q_Table4Sum`, `R_Query2`, `R_Query21`, `R_Query22`, `R_Query23`, `R_Query24`, `R_Query2C`, `R_T_RELATIONSHIPS` |
| Accounts daily, account and groups | `RAccount`, `RDaily`, `RGroupSum` |
| Accounts cheque inventory | `RChequeInventory`, `RChequeInventoryAccount` |
| Accounts remaining saved reports | `R_Q_Name`, `R_T_RELATIONSHIPS`, `R122`, `R123`, `R3`, `R4`, `R41`, `Report1` |

## Forms and sections

- **Stock forms.** `F_Q_Table6`, `F_Table1`, `F_Table44`, `F_Table55`, `FBarcod1`, `FBarcodex1`, `FBarcodSizeCount`, `FBarcodSizeData`, `FBonds`, `FBondsSub`, `FCheque`, `FDesignGroup`, `FDesignReport`, `Form11`, `Form22`, `Form3`, `Form4`, `Form6`, `FPleasWait`, `FStockType`, `FStockTypeCombo`, `StartUp`.
- **Accounts forms.** `ChequeNewYear`, `F_Address`, `FBank`, `FClosing`, `FDataComplex`, `FDataComplexSub`, `FGroupAB`, `Form1`, `Form10`, `Form5`, `Form6`, `Form7`, `Form8`, `Form91`, `FPleasWait`, `FReport`, `FTCurrency`, `FTGroup`, `FType`, `FTypeCombo`, `StartUp`.

## Categories and reference data

| Area | Archived structures to preserve |
| --- | --- |
| Designs | Design identifier, name, design group, textile type, place, currency and the two saved price fields. The back end has 27 design-group records and 26 group-label records. Keep the actual lookup values from the database. |
| Colors, sizes and stock | Design-to-color mapping, inbound and outbound quantities by M/L/XL/XXL, size label settings and label order. Inbound stock queries also filter by stock-in ID, reference number, design and color. |
| Accounts | Account codes, account groups, addresses, terms and due-date fields. The snapshot has 11 account group codes, 4 group records and 2 secondary group records. |
| Documents and posting | 25 document types plus 83 debit/credit combination rows. Keep each used type’s original code, dates, defaults and cheque rules. |
| Currency and banks | Three legacy currency labels, USD, LL and Eur, with rate fields, plus a bank lookup. Check how staff enter and round each currency before revising any forms or calculations. |

The launcher uses the current Access forms and reports directly. Before moving one of these objects to a new screen, compare a representative record and printout side by side and verify how the same action affects stock and accounts.
