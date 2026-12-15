"""Два официальных интерфейса Банка России. Внешнему API передаётся только дата."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, DecimalException
import os
from xml.etree.ElementTree import ParseError

import httpx
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException
from fastapi import HTTPException

from api_docs import BAD_CBR, NO_CBR
from models import Line, OfferInput

DAILY = "https://www.cbr.ru/scripts/XML_daily.asp"
SOAP = "https://www.cbr.ru/DailyInfoWebServ/DailyInfo.asmx"
CODES = ("USD", "EUR", "CNY", "KZT")


def today():
    return datetime.now(timezone(timedelta(hours=3))).date()


def check_date(day):
    if day > today():
        raise HTTPException(400, "Дата не должна быть в будущем")
    if day < date(2020, 1, 1):
        raise HTTPException(400, "Для сравнения выберите дату начиная с 01.01.2020")


def fetch_xml(method, url, **kwargs):
    if os.getenv("CBR_OFFLINE") == "1":
        raise HTTPException(503, NO_CBR)
    try:
        r = httpx.request(method, url, timeout=12.0, **kwargs)
    except httpx.RequestError:
        raise HTTPException(503, NO_CBR)
    if r.status_code != 200 or len(r.content) > 1024 * 1024:
        raise HTTPException(502, BAD_CBR)
    try:
        return fromstring(r.content)
    except (ParseError, DefusedXmlException, ValueError, LookupError):
        raise HTTPException(502, BAD_CBR)


def parse_rates(root, soap, requested):
    # В XML_daily курс за номинал называется Value, в SOAP — Vcurs.
    if soap:
        table = root.find(".//{*}ValuteData")
        row_tag, code_tag, value_tag, nominal_tag = "ValuteCursOnDate", "VchCode", "Vcurs", "Vnom"
        key, fmt = "OnDate", "%Y%m%d"
    else:
        table = root
        row_tag, code_tag, value_tag, nominal_tag = "Valute", "CharCode", "Value", "Nominal"
        key, fmt = "Date", "%d.%m.%Y"
    if table is None:
        raise HTTPException(502, BAD_CBR)

    rates = {"RUB": Decimal(1)}
    try:
        actual = datetime.strptime(table.attrib[key], fmt).date()
        if actual > requested or (requested - actual).days > 31:
            raise ValueError
        for row in table.findall("{*}" + row_tag):
            code = row.findtext("{*}" + code_tag, "").strip()
            if code not in CODES:
                continue
            value = Decimal(row.findtext("{*}" + value_tag, "").replace(",", "."))
            nominal = int(row.findtext("{*}" + nominal_tag, ""))
            if not value.is_finite() or not 0 < value <= 1000000 or nominal <= 0 or code in rates:
                raise ValueError
            rates[code] = value / nominal
        if not all(code in rates for code in CODES):
            raise ValueError
    except (KeyError, ValueError, DecimalException, OverflowError):
        raise HTTPException(502, BAD_CBR)
    return actual, rates


def get_rates(day):
    """GET с параметром date_req используется для просмотра курса."""
    check_date(day)
    root = fetch_xml("GET", DAILY + "?date_req=" + day.strftime("%d/%m/%Y"))
    return parse_rates(root, False, day)


def post_rates(day):
    """POST с датой для сравнения. SOAP 1.1 передаёт XML, а не JSON."""
    check_date(day)
    soap = f'''<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
  <soap:Body>
    <GetCursOnDateXML xmlns="http://web.cbr.ru/">
      <On_date>{day.isoformat()}T00:00:00</On_date>
    </GetCursOnDateXML>
  </soap:Body>
</soap:Envelope>'''
    headers = {"Content-Type": "text/xml; charset=utf-8",
               "SOAPAction": '"http://web.cbr.ru/GetCursOnDateXML"'}
    root = fetch_xml("POST", SOAP, content=soap.encode(), headers=headers)
    return parse_rates(root, True, day)


def to_rubles(item, rate):
    """Округляем каждую цену за единицу, только затем умножаем на количество."""
    def convert(amount):
        result = round(amount * rate, 2)
        if result > Decimal("9999999999.99"):
            raise HTTPException(400, "Цена после пересчёта превышает лимит")
        return result

    model = Line if isinstance(item, Line) else OfferInput
    return model(name=item.name, quantity=item.quantity,
                      purchase_price=convert(item.purchase_price),
                      sale_min=convert(item.sale_min), sale_max=convert(item.sale_max))
