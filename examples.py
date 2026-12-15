"""Контрольный набор из практической № 3 и примеры для Swagger UI."""
from fastapi import Body

OFFERS = [
    dict(name="КП №1", purchase_price=1000, sale_min=1200, sale_max=1500, quantity=2),
    dict(name="КП №2", purchase_price=900, sale_min=1150, sale_max=1300, quantity=2),
    dict(name="КП №3", purchase_price=1000, sale_min=900, sale_max=1700, quantity=2),
]
SINGLE = OFFERS[0]
COMPARE = {"offers": OFFERS}
FOREX = {"on_date": "2025-01-15", "offers": [
    dict(SINGLE, currency="RUB"),
    dict(name="КП №2", purchase_price=9, sale_min=10.5, sale_max=13, quantity=2, currency="USD"),
    dict(name="КП №3", purchase_price=5000, sale_min=4500, sale_max=8500, quantity=2, currency="KZT")
]}
CALC_BODY = Body(openapi_examples={
    "normal": {"summary": "КП №1 из практической №3", "value": SINGLE},
    "zero": {"summary": "Нулевая выручка → null", "value": dict(SINGLE, sale_min=0)},
    "range": {"summary": "Ошибка 400 — границы цены", "value": dict(SINGLE, sale_min=1600)},
    "amount": {"summary": "Ошибка 422 — количество", "value": dict(SINGLE, quantity=0)},
})
COMPARE_BODY = Body(openapi_examples={
    "normal": {"summary": "Три КП — лидер КП №2", "value": COMPARE},
    "tie": {"summary": "Два равных варианта", "value": {"offers": [SINGLE, dict(SINGLE, name="КП №4")]}},
    "loss": {"summary": "Нет рекомендации", "value": {"offers": [OFFERS[2], dict(SINGLE, purchase_price=1600)]}},
    "one": {"summary": "Ошибка 422 — одно КП", "value": {"offers": [SINGLE]}},
})
FOREX_BODY = Body(openapi_examples={
    "mixed": {"summary": "Рубли, доллары и тенге на 15.01.2025", "value": FOREX},
    "rub": {"summary": "Только рубли — без обращения к ЦБ", "value": {
        "on_date": "2025-01-15", "offers": [dict(o, currency="RUB") for o in OFFERS]}},
    "invalid": {"summary": "Ошибка 422 — неподдерживаемая валюта", "value": {
        "on_date": "2025-01-15", "offers": [dict(SINGLE, currency="XXX"), FOREX["offers"][1]]}}
})

CALC_ANSWER = dict(name="КП №1", purchase_total=2000, revenue_min=2400, revenue_max=3000,
                   profit_min=400, profit_max=1000, margin_min=16.67, margin_max=33.33,
                   sale_min_with_vat=1464, sale_max_with_vat=1830)
SAFE = "Убыток не прогнозируется"
REASON = "Наибольшая минимальная прибыль с учётом рентабельности продаж"
LOSS = "Все предложения допускают убыток"
RANKING = [
    dict(name="КП №2", purchase_total=1800, revenue_min=2300, revenue_max=2600,
         profit_min=500, profit_max=800, margin_min=21.74, margin_max=30.77,
         sale_min_with_vat=1403, sale_max_with_vat=1586, risk=SAFE),
    dict(CALC_ANSWER, risk=SAFE),
    dict(name="КП №3", purchase_total=2000, revenue_min=1800, revenue_max=3400,
         profit_min=-200, profit_max=1400, margin_min=-11.11, margin_max=41.18,
         sale_min_with_vat=1098, sale_max_with_vat=2074, risk="Возможен убыток"),
]
COMPARE_ANSWER = dict(offers_count=3, recommended_offers=["КП №2"], reason=REASON, ranking=RANKING)
RATES_ANSWER = dict(rate_date="2025-01-15", rates={"RUB": 1, "USD": 103.438,
                                                "EUR": 106.2493, "CNY": 13.9486, "KZT": 0.195713})
FOREX_ANSWER = dict(offers_count=3, recommended_offers=["КП №1"], reason=REASON,
                    on_date="2025-01-15", rate_date="2025-01-15", source="Банк России",
                    rates={"RUB": 1, "USD": 103.438, "KZT": 0.195713}, ranking=[
    dict(RANKING[1], currency="RUB", purchase_rub=1000, sale_min_rub=1200, sale_max_rub=1500),
    dict(name="КП №2", currency="USD", purchase_rub=930.94, sale_min_rub=1086.1, sale_max_rub=1344.69,
         purchase_total=1861.88, revenue_min=2172.2, revenue_max=2689.38, profit_min=310.32, profit_max=827.50,
         margin_min=14.29, margin_max=30.77, sale_min_with_vat=1325.04, sale_max_with_vat=1640.52, risk=SAFE),
    dict(name="КП №3", currency="KZT", purchase_rub=978.56, sale_min_rub=880.71, sale_max_rub=1663.56,
         purchase_total=1957.12, revenue_min=1761.42, revenue_max=3327.12, profit_min=-195.70, profit_max=1370,
         margin_min=-11.11, margin_max=41.18, sale_min_with_vat=1074.47, sale_max_with_vat=2029.54,
         risk="Возможен убыток")
])


# Для этих двух КП сравнивается стоимость одного и того же набора товаров.
METALS = {"name": "КП №1", "items": [
    dict(name="Баббит Б83", purchase_price=2500, sale_min=2800, sale_max=3000, quantity=100),
    dict(name="Пруток латунный", purchase_price=900, sale_min=1100, sale_max=1300, quantity=50),
    dict(name="Лист медный", purchase_price=1200, sale_min=1400, sale_max=1600, quantity=200)
]}
ALTERNATIVE = {"name": "КП №2", "items": [
    dict(line, purchase_price=p) for line, p in zip(METALS["items"], [2350, 1150, 1150])
]}
BASKET = {"offers": [METALS, ALTERNATIVE]}
CALC_BODY.openapi_examples["items"] = {"summary": "Три позиции одного КП", "value": METALS}
COMPARE_BODY.openapi_examples["items"] = {"summary": "Два КП по три позиции", "value": BASKET}
FOREX_BODY.openapi_examples["items"] = {"summary": "Несколько позиций и две валюты", "value": {
    "on_date": "2025-01-15", "offers": [dict(METALS, currency="RUB"), {
        "name": "КП №2", "currency": "USD", "items": [
            dict(item, purchase_price=p, sale_min=lo, sale_max=hi)
            for item, (p, lo, hi) in zip(METALS["items"], [(23, 27, 29), (10, 11, 13), (11, 14, 16)])
        ]}]}}
