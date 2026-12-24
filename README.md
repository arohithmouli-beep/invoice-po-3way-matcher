# Invoice & PO 3-Way Matcher

Automated PO, GRN & Invoice 3-Way Matcher with exact rupee variance, HTML audit dashboard, CSV export, and vendor dispute drafts.

## Run
python3 match3way.py --po po.csv --grn grn.csv --inv invoice.csv --price-tol 2.0 --qty-tol 0
Start-Process match_report.html
