"""Чтение .xlsx с ограничениями размера и два прежних шаблона КП."""
from contextlib import contextmanager
from io import BytesIO
from zipfile import ZipFile

from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import ValidationError

from api_docs import BAD_FILE, LIMIT
from models import CompareInput, Document, Line, OfferInput

HEADERS = ("Название КП", "Цена закупки", "Мин. цена продажи", "Макс. цена продажи", "Количество")
ITEM_HEADERS = ("Название КП", "Наименование", *HEADERS[1:])
SIZE = 2 * 1024 * 1024


def read_table(sheet, *, allow_single=False):
    rows = sheet.iter_rows(max_col=6, values_only=True)
    titles = next(rows, ())
    detailed = titles == ITEM_HEADERS
    if not detailed and titles != (*HEADERS, None):
        raise HTTPException(400, "Неверные заголовки таблицы")

    old_offers = []
    groups = {}
    for number, row in enumerate(rows, start=2):
        if number > 1001:
            raise HTTPException(413, LIMIT)
        if all(value is None for value in row):
            continue
        if not detailed and row[5] is not None:
            raise HTTPException(400, f"Проверьте шестой столбец в строке {number}")
        if detailed:
            group, product, cost, low, high, amount = row
            if not isinstance(group, str) or not 1 <= len(group.strip()) <= 80:
                raise HTTPException(400, f"Проверьте название КП в строке {number}")
            group = group.strip()
        else:
            product, cost, low, high, amount = row[:5]
        try:
            model = Line if detailed else OfferInput
            line = model(name=product, purchase_price=cost, sale_min=low, sale_max=high, quantity=amount)
        except ValidationError:
            raise HTTPException(400, f"Некорректные данные в строке {number}")
        if line.sale_min > line.sale_max:
            raise HTTPException(400, f"Неверный диапазон цен в строке {number}")
        if detailed:
            groups.setdefault(group, []).append(line)
            if len(groups) > 100 or len(groups[group]) > 100:
                raise HTTPException(413, LIMIT)
        else:
            old_offers.append(line)
            if len(old_offers) > 100:
                raise HTTPException(413, LIMIT)

    if detailed:
        offers = [Document(name=name, items=items) for name, items in groups.items()]
        if not offers:
            raise HTTPException(400, "В таблице нет позиций")
        if len(offers) == 1:
            return offers[0]
        return CompareInput(offers=offers)
    if allow_single and len(old_offers) == 1:
        return old_offers[0]
    if len(old_offers) < 2:
        raise HTTPException(400, "Для сравнения необходимо минимум два КП")
    return CompareInput(offers=old_offers)


@contextmanager
def open_book(file):
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(400, BAD_FILE)
    raw = file.file.read(SIZE + 1)
    if len(raw) > SIZE:
        raise HTTPException(413, LIMIT)

    workbook = None
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if len(archive.infolist()) > 300 or sum(i.file_size for i in archive.infolist()) > SIZE * 10:
                raise HTTPException(413, LIMIT)
        workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
        yield workbook
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Не удалось прочитать Excel-файл")
    finally:
        if workbook is not None:
            workbook.close()


def read_offers(file):
    with open_book(file) as workbook:
        return read_table(workbook.active)
