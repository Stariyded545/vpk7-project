"""Создание минимальных файлов-фикстур для проверки POST /api/upload."""
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from excel_reader import HEADERS
from examples import OFFERS

base = Path(__file__).resolve().parents[1]
workbook = Workbook()
sheet = workbook.active
sheet.title = "Предложения"
sheet.append(HEADERS)
for i, cell in enumerate(sheet[1], start=1):
    cell.font = Font(name="Arial", bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="185C56")
    sheet.column_dimensions[get_column_letter(i)].width = 25
sheet.row_dimensions[1].height = 23
for offer in OFFERS:
    sheet.append([offer[k] for k in ("name", "purchase_price", "sale_min", "sale_max", "quantity")])
sheet.freeze_panes = "A2"
workbook.save(base / "test_offers.xlsx")
sheet["A1"] = "КП"
workbook.save(base / "tests" / "bad_headers.xlsx")

# Два предложения с одним и тем же составом, но разными закупочными ценами.
from excel_reader import ITEM_HEADERS
from examples import BASKET

book = Workbook()
sheet = book.active
sheet.title = "Позиции КП"
sheet.append(ITEM_HEADERS)
for i, cell in enumerate(sheet[1], 1):
    cell.font = Font(name="Arial", bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="185C56")
    sheet.column_dimensions[get_column_letter(i)].width = 28 if i == 2 else 24
sheet.row_dimensions[1].height = 25
sheet.freeze_panes = "C2"
for index, offer in enumerate(BASKET["offers"]):
    for line in offer["items"]:
        sheet.append([offer["name"], line["name"], line["purchase_price"],
                      line["sale_min"], line["sale_max"], line["quantity"]])
        for col, cell in enumerate(sheet[sheet.max_row], 1):
            cell.font = Font(name="Arial", color="154874")
            if index % 2:
                cell.fill = PatternFill("solid", fgColor="EAF4F0")
            if 3 <= col <= 5:
                cell.number_format = '#,##0.00'
sheet.auto_filter.ref = sheet.dimensions
book.save(base / "offers_items.xlsx")
book.save(base / "frontend" / "offers_items.xlsx")
