"""Расчётный микросервис. Локально слушает порт 8001."""
from decimal import Decimal

from fastapi import HTTPException

from api_docs import BAD_RANGE, DATA_ERRORS, create_api, responses
from examples import CALC_ANSWER, CALC_BODY, COMPARE_BODY, COMPARE_ANSWER
from models import Document, DocumentResult, Message, OfferInput, OfferResult, CompareInput, CompareResult
from quote_analysis import ANALYSIS_ANSWER, AnalysisInput, AnalysisResult, analyze

app = create_api("Микросервис принятия решений",
                 "Внутренние расчёты в рублях. Основной API передаёт сюда проверенные КП.",
                 [("Состояние", "Проверка процесса"), ("Расчёты", "Расчёт и ранжирование КП")])
HOME = {"message": "Микросервис принятия решений работает!"}
VAT = Decimal("0.22")
REASON = "Наибольшая минимальная прибыль с учётом рентабельности продаж"


@app.get("/", summary="Проверить микросервис", tags=["Состояние"],
         response_model=Message, responses=responses(HOME))
def home():
    return HOME


def indicators(data):
    if data.sale_min > data.sale_max:
        raise HTTPException(400, BAD_RANGE)

    purchase = data.purchase_price * data.quantity
    result = {"name": data.name, "purchase_total": round(purchase, 2)}
    # Один и тот же расчёт для нижней и верхней границ цены.
    for suffix, price in (("min", data.sale_min), ("max", data.sale_max)):
        revenue = price * data.quantity
        profit = revenue - purchase
        result["revenue_" + suffix] = round(revenue, 2)
        result["profit_" + suffix] = round(profit, 2)
        result["margin_" + suffix] = round(profit / revenue * 100, 2) if revenue else None
        result[f"sale_{suffix}_with_vat"] = round(price * (1 + VAT), 2)
    return result


def risk(row):
    if row["profit_max"] < 0:
        return "Убыток во всех сценариях"
    if row["profit_min"] < 0:
        return "Возможен убыток"
    return "Убыток не прогнозируется"


def summarize(offer):
    """В старом формате КП содержит одну цену закупки, в новом — список товаров."""
    if not isinstance(offer, Document):
        return indicators(offer)

    rows = []
    for number, item in enumerate(offer.items, 1):
        if item.sale_min > item.sale_max:
            raise HTTPException(400, f"{offer.name}, позиция {number} ({item.name}). {BAD_RANGE}")
        row = indicators(item)
        row.update(item.model_dump(), risk=risk(row))
        rows.append(row)

    total = {"name": offer.name, "items": rows}
    for key in ("purchase_total", "revenue_min", "revenue_max", "profit_min", "profit_max"):
        total[key] = sum(row[key] for row in rows)
    # Рентабельность всего КП зависит от доли каждой позиции в общей выручке.
    for suffix in ("min", "max"):
        revenue = total["revenue_" + suffix]
        profit = total["profit_" + suffix]
        total["margin_" + suffix] = round(profit / revenue * 100, 2) if revenue else None
    total["risk"] = risk(total)
    return total


@app.post("/api/calculate", tags=["Расчёты"], summary="Рассчитать одно КП",
          description="Расчёт без доставки. При нулевой выручке рентабельность не определена.",
          response_model=OfferResult | DocumentResult, responses=responses(CALC_ANSWER, DATA_ERRORS))
def calculate(data: OfferInput | Document = CALC_BODY):
    return summarize(data)


@app.post(
    "/api/analyze", tags=["Расчёты"], summary="Рассчитать финансовые показатели и валютный риск",
    description="Получает состав КП и курсы от основного API. Возвращает позиции, итоги и сценарии изменения курсов.",
    response_model=AnalysisResult, responses=responses(ANALYSIS_ANSWER, DATA_ERRORS),
)
def analyze_quotes(data: AnalysisInput):
    return analyze(data)


def rank_key(row):
    # При равной прибыли определённая рентабельность предпочтительнее null.
    return row["profit_min"], row["margin_min"] is not None, row["margin_min"] or 0


@app.post("/api/compare", tags=["Расчёты"], summary="Составить рейтинг КП",
          description="При равенстве критериев возвращаются все лидеры.",
          response_model=CompareResult, responses=responses(COMPARE_ANSWER, DATA_ERRORS | {
              400: ("Проверьте диапазон цен и уникальность названий КП", BAD_RANGE)}))
def compare(data: CompareInput = COMPARE_BODY):
    if len({offer.name for offer in data.offers}) != len(data.offers):
        raise HTTPException(400, "Для каждого КП укажите отдельное название")
    ranking = []
    for offer in data.offers:
        row = summarize(offer)
        row["risk"] = risk(row)
        ranking.append(row)

    ranking.sort(key=rank_key, reverse=True)
    best = ranking[0]
    if best["profit_min"] < 0:
        recommended = []
        reason = "Все предложения допускают убыток"
    else:
        recommended = [row["name"] for row in ranking if rank_key(row) == rank_key(best)]
        reason = REASON
    return {"offers_count": len(ranking), "recommended_offers": recommended,
            "reason": reason, "ranking": ranking}
