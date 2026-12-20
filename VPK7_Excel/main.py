"""Основной API. Запуск на порту 8000, документация по адресу /docs."""
import os

import httpx
from fastapi import File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import TypeAdapter, ValidationError

import currency
from datetime import date
from fastapi import Query
from api_docs import (BAD_FILE, BAD_RANGE, BAD_REPLY, DATA_ERRORS, LIMIT, OFFLINE,
                      CBR_ERRORS, SERVER_ERRORS, create_api, responses)
from examples import (CALC_ANSWER, CALC_BODY, COMPARE_ANSWER, COMPARE_BODY,
                      FOREX_ANSWER, FOREX_BODY, RATES_ANSWER)
from excel_reader import read_offers
from models import (Document, DocumentResult, CurrencyDocument, CompareInput, CompareResult, CurrencyInput, CurrencyResult,
                    Message, OfferInput, OfferResult, Rates)
from quote_analysis import ANALYSIS_ANSWER, AnalysisInput, AnalysisResult
from quote_excel import read_quotes

DECISION_SERVICE_URL = os.getenv("DECISION_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")
ORIGINS = os.getenv("FRONTEND_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500")
HOME = {"message": "Сервис поддержки принятия решений работает!"}

app = create_api(
    "Сравнение коммерческих предложений",
    """KP Analytics принимает позиции из Excel и рассчитывает выручку,
себестоимость, прибыль, маржинальность и валютные сценарии.

Для нового шаблона используйте **POST /api/analyze-excel**. Все цены вводятся
за единицу без НДС. Иностранная валюта применяется к закупке каждой позиции.
Для совместимости прежние расчёты и загрузка поддерживают исходные форматы.
Расчёты сохраняются пользователем в его браузере.""",
    [("Состояние", "Проверка основного API"),
     ("Расчёты", "Ручной ввод в JSON"),
     ("Excel", "Загрузка файла .xlsx"),
     ("Валюты", "Курсы Банка России и сравнение в рублях")],
)
app.add_middleware(CORSMiddleware,
                   allow_origins=[url.strip().rstrip("/") for url in ORIGINS.split(",") if url.strip()],
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


def call_decision_service(endpoint, data, model):
    """Отправляем JSON второму сервису и проверяем, что ответ соответствует модели."""
    try:
        response = httpx.post(DECISION_SERVICE_URL + endpoint, json=data.model_dump(mode="json"),
                              timeout=10.0, trust_env=False)
    except httpx.RequestError:
        raise HTTPException(503, OFFLINE)
    try:
        result = response.json()
        if response.status_code in (400, 422) and isinstance(result, dict) and isinstance(result.get("detail"), str):
            raise HTTPException(response.status_code, result["detail"])
        if response.status_code != 200:
            raise HTTPException(502, BAD_REPLY)
        return TypeAdapter(model).validate_python(result)
    except (ValueError, ValidationError):
        raise HTTPException(502, BAD_REPLY)


@app.get("/", summary="Проверить работу основного API", tags=["Состояние"],
         description="Не вызывает микросервис расчётов и Банк России.",
         response_model=Message, responses=responses(HOME))
def home():
    return HOME


@app.post("/api/calculate", tags=["Расчёты"], summary="Рассчитать прибыль одного КП",
          description="""Передайте название КП и **items** — список из 1–100 позиций. В каждой позиции нужны название товара, три цены и количество. Для одного товара доступен также прежний плоский формат. Цены неотрицательны, до двух знаков после запятой.
Прибыль = (цена продажи − цена закупки) × количество. Рентабельность = прибыль / выручка × 100%.
При нулевой выручке значение рентабельности равно **null**. Рентабельность всего КП рассчитывается по суммарным значениям. Все цены в рублях.""",
          response_model=OfferResult | DocumentResult, responses=responses(CALC_ANSWER, DATA_ERRORS | SERVER_ERRORS))
def calculate(data: OfferInput | Document = CALC_BODY):
    return call_decision_service("/api/calculate", data, OfferResult | DocumentResult)


@app.post("/api/compare", tags=["Расчёты"], summary="Сравнить от 2 до 100 КП",
          description="""Каждое КП может содержать массив **items**. Рейтинг строится по суммам всех строк. Сначала сравнивается **минимальная прибыль**, при равенстве — рентабельность при нижней цене.
При совпадении обоих показателей возвращаются все лидеры. Если у каждого варианта возможен убыток,
список рекомендаций пуст. Все цены в рублях.""",
          response_model=CompareResult, responses=responses(COMPARE_ANSWER, DATA_ERRORS | {
              400: ("Проверьте диапазон цен и уникальность названий КП", BAD_RANGE)} | SERVER_ERRORS))
def compare(data: CompareInput = COMPARE_BODY):
    return call_decision_service("/api/compare", data, CompareResult)


@app.post("/api/upload", tags=["Excel"], summary="Загрузить КП из Excel",
          description="""Загрузите .xlsx до 2 МиБ. Заголовки для многострочного формата:

**Название КП** · **Наименование** · **Цена закупки** · **Мин. цена продажи** · **Макс. цена продажи** · **Количество**

Повторяйте название КП для каждой позиции. Одно КП даёт расчёт, несколько — рейтинг.
Лимит 100 КП по 100 позиций и до 1000 строк данных на листе. Пример — offers_items.xlsx.
Прежний шаблон test_offers.xlsx без столбца «Наименование» тоже поддерживается (2–100 отдельных КП). Параметр with_items=true показывает их со строкой «Позиция 1».""",
          response_model=CompareResult | DocumentResult, responses=responses(COMPARE_ANSWER, SERVER_ERRORS | {
              400: ("Ошибка формата, заголовков или данных файла", BAD_FILE),
              413: ("Превышены ограничения импорта", LIMIT),
              422: ("Не передано поле file", "Проверьте поле file")}))
def upload_offers(file: UploadFile = File(..., description="Книга Excel, поле file"),
                  with_items: bool = Query(False, description="Показывать состав и для прежнего шаблона")):
    data = read_offers(file)
    if isinstance(data, Document):
        return calculate(data)
    if with_items:
        # В старой книге каждая строка задаёт отдельное КП без названия товара.
        data = CompareInput(offers=[
            Document(name=o.name, items=[dict(o.model_dump(), name="Позиция 1")])
            if isinstance(o, OfferInput) else o for o in data.offers
        ])
    return compare(data)


@app.post(
    "/api/analyze-excel", tags=["Excel"], summary="Загрузить и проанализировать КП из Excel",
    description="""Загрузите kp_template.xlsx через multipart/form-data, поле **file**.
На листе **Позиции** товары группируются по названию КП. На необязательном листе
**Условия КП** задаются заказчик, скидка, дополнительные расходы и целевая
маржинальность. Закупка указана в валюте каждой позиции, продажа в рублях без НДС.
Если в закупке есть иностранная валюта, сервер получает курс через SOAP POST ЦБ
на дату on_date. Для прежних шаблонов берётся минимальная цена продажи.
Ответ содержит расчёт каждой позиции и сценарии роста курса на 5, 10 и 20%.""",
    response_model=AnalysisResult,
    responses=responses(ANALYSIS_ANSWER, CBR_ERRORS | {
        400: ("Ошибка формата, заголовков, данных файла или даты", BAD_FILE),
        413: ("Превышены ограничения импорта", LIMIT),
        422: ("Неправильно передано поле file или дата", "Проверьте поле file"),
    }),
)
def analyze_excel(
    file: UploadFile = File(..., description="Книга .xlsx, до 2 МиБ"),
    on_date: date | None = Query(None, description="Дата курса. По умолчанию сегодня по Москве"),
):
    quotes, basis = read_quotes(file)
    requested = on_date or currency.today()
    currency.check_date(requested)
    codes = {item.currency for quote in quotes for item in quote.items}
    actual, values = (None, {"RUB": 1}) if codes == {"RUB"} else currency.post_rates(requested)
    data = AnalysisInput(quotes=quotes, basis=basis, on_date=requested, rate_date=actual,
                         rates={code: values[code] for code in codes | {"RUB"}})
    return call_decision_service("/api/analyze", data, AnalysisResult)


@app.get("/api/rates", tags=["Валюты"], summary="Получить курсы Банка России на дату",
         description="GET XML_daily. Результат — рубли за одну единицу валюты. Без даты используется текущая дата Москвы. Пример ответа дан на 15.01.2025.",
         response_model=Rates, responses=responses(RATES_ANSWER, CBR_ERRORS))
def rates(on_date: date | None = Query(None, description="С 2020-01-01 до сегодня", examples=["2025-01-15"])):
    actual, values = currency.get_rates(on_date or currency.today())
    return {"rate_date": actual, "rates": values}


@app.post("/api/compare-currency", tags=["Валюты"], summary="Сравнить КП в разных валютах",
          description="""Укажите дату с 01.01.2020 по сегодняшний день, разные названия КП и валюту каждого КП.
Валюта задаётся для всего КП и применяется ко всем позициям items. Через SOAP POST в Банк России передаётся только дата.
Цены в рублях округляются до копеек перед расчётом. Если все КП в RUB, внешний запрос не нужен.""",
          response_model=CurrencyResult, responses=responses(FOREX_ANSWER, CBR_ERRORS))
def compare_currency(data: CurrencyInput = FOREX_BODY):
    currency.check_date(data.on_date)
    for offer in data.offers:
        lines = offer.items if isinstance(offer, CurrencyDocument) else [offer]
        for i, line in enumerate(lines, 1):
            if line.sale_min > line.sale_max:
                raise HTTPException(400, f"{offer.name}, позиция {i}. {BAD_RANGE}")
    codes = {item.name: item.currency for item in data.offers}
    if len(codes) != len(data.offers):
        raise HTTPException(400, "Для валютного сравнения нужны разные названия КП")

    if set(codes.values()) == {"RUB"}:
        actual, values = None, {"RUB": 1}
    else:
        actual, values = currency.post_rates(data.on_date)

    converted = {}
    for item in data.offers:
        rate = values[item.currency]
        if isinstance(item, CurrencyDocument):
            lines = [currency.to_rubles(line, rate).model_dump() for line in item.items]
            converted[item.name] = Document(name=item.name, items=lines)
        else:
            converted[item.name] = currency.to_rubles(item, rate)
    result = compare(CompareInput(offers=list(converted.values())))
    # После сортировки привязываем исходную валюту по уникальному названию КП.
    ranking = []
    for row in result.ranking:
        offer = converted[row.name]
        if isinstance(offer, Document):
            ranking.append(dict(row.model_dump(), currency=codes[row.name]))
            continue
        ranking.append(dict(row.model_dump(), currency=codes[row.name],
                            purchase_rub=offer.purchase_price, sale_min_rub=offer.sale_min,
                            sale_max_rub=offer.sale_max))
    return CurrencyResult(**result.model_dump(exclude={"ranking"}), ranking=ranking,
                          on_date=data.on_date, rate_date=actual,
                          rates={code: values[code] for code in codes.values()},
                          source="Банк России" if actual else "Только RUB")
