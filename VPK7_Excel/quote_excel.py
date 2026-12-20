"""Подготовка КП из книги Excel для расчётного микросервиса."""
from fastapi import HTTPException
from pydantic import ValidationError

from api_docs import LIMIT
from excel_reader import open_book, read_table
from models import CompareInput, Document
from quote_analysis import Quote, QuoteItem, QuoteTerms

POSITIONS = "Позиции"
TERMS = "Условия КП"
ITEM_COLUMNS = {
    "name": "Название КП",
    "product": "Наименование",
    "quantity": "Количество",
    "purchase_price": "Цена закупки",
    "currency": "Валюта",
    "sale_price": "Цена продажи, руб.",
}
TERMS_COLUMNS = {
    "name": "Название КП",
    "customer": "Заказчик",
    "discount": "Скидка, %",
    "overhead": "Доп. расходы, руб.",
    "target_margin": "Целевая маржинальность, %",
}


def header(sheet, columns):
    return next(sheet.iter_rows(max_row=1, max_col=len(columns), values_only=True), ())


def data_rows(sheet, columns):
    for row_number, values in enumerate(
        sheet.iter_rows(min_row=2, max_col=len(columns), values_only=True), start=2
    ):
        if row_number > 1001:
            raise HTTPException(413, LIMIT)
        if any(value is not None for value in values):
            yield row_number, dict(zip(columns, values))


def error(sheet, number, problem):
    return HTTPException(400, f"Лист «{sheet.title}», строка {number}. {problem}")


def offer_name(name, sheet, number):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise error(sheet, number, "Укажите название КП длиной от 1 до 80 символов.")
    return name.strip()


def checked(model, fields, columns, sheet, number):
    try:
        return model(**fields)
    except ValidationError as exc:
        field = exc.errors()[0]["loc"][0]
        raise error(sheet, number, f"Проверьте столбец «{columns[field]}».") from None


def read_terms(workbook, names):
    if TERMS not in workbook.sheetnames:
        return {}
    sheet = workbook[TERMS]
    if header(sheet, TERMS_COLUMNS) != tuple(TERMS_COLUMNS.values()):
        raise error(sheet, 1, "Неверные заголовки таблицы условий КП.")
    terms = {}
    for number, row in data_rows(sheet, TERMS_COLUMNS):
        name = offer_name(row.pop("name"), sheet, number)
        if name not in names:
            raise error(sheet, number, f"У КП «{name}» нет товаров на листе «Позиции».")
        if name in terms:
            raise error(sheet, number, f"Условия для КП «{name}» уже заданы.")
        values = {key: value for key, value in row.items() if value is not None}
        terms[name] = checked(QuoteTerms, values, TERMS_COLUMNS, sheet, number)
    return terms


def read_positions(workbook, sheet):
    groups = {}
    for number, row in data_rows(sheet, ITEM_COLUMNS):
        name = offer_name(row.pop("name"), sheet, number)
        if isinstance(row["currency"], str):
            row["currency"] = row["currency"].strip().upper()
        item = checked(QuoteItem, row, ITEM_COLUMNS, sheet, number)
        groups.setdefault(name, []).append(item)
        if len(groups) > 100 or len(groups[name]) > 100:
            raise HTTPException(413, LIMIT)
    if not groups:
        raise HTTPException(400, "На листе «Позиции» нет товаров.")

    terms = read_terms(workbook, groups)
    return [
        Quote(name=name, items=items, **terms.get(name, QuoteTerms()).model_dump())
        for name, items in groups.items()
    ]


def from_legacy(data):
    offers = data.offers if isinstance(data, CompareInput) else [data]
    quotes = []
    for offer in offers:
        lines = offer.items if isinstance(offer, Document) else [offer]
        positions = [
            QuoteItem(
                product=line.name if isinstance(offer, Document) else "Позиция 1",
                quantity=line.quantity,
                purchase_price=line.purchase_price,
                currency="RUB",
                sale_price=line.sale_min,
                sale_max=line.sale_max,
            )
            for line in lines
        ]
        quotes.append(Quote(name=offer.name, items=positions))
    return quotes


def read_quotes(file):
    with open_book(file) as workbook:
        sheet = workbook[POSITIONS] if POSITIONS in workbook.sheetnames else workbook.active
        if header(sheet, ITEM_COLUMNS) == tuple(ITEM_COLUMNS.values()):
            return read_positions(workbook, sheet), "fixed"
        return from_legacy(read_table(sheet, allow_single=True)), "minimum"
