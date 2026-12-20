"""Расчёт показателей КП и сценариев изменения валютных курсов."""
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

from models import Currency, Input, Price

CENT = Decimal("0.01")
MAX_TOTAL = Decimal("9999999999999.99")
PERCENT = Annotated[Decimal, Field(ge=0, lt=100, decimal_places=2, allow_inf_nan=False)]
QUANTITY = Annotated[Decimal, Field(gt=0, le=1000000, decimal_places=3, allow_inf_nan=False)]
RATE = Annotated[Decimal, Field(gt=0, max_digits=18, allow_inf_nan=False)]
PriceBasis = Literal["fixed", "minimum"]


class QuoteItem(Input):
    product: str = Field(min_length=1, max_length=120, description="Наименование товара")
    quantity: QUANTITY = Field(description="Количество единиц")
    purchase_price: Price = Field(description="Закупка за единицу в исходной валюте")
    currency: Currency = Field(description="Валюта закупки позиции")
    sale_price: Price = Field(description="Цена продажи за единицу в рублях")
    sale_max: Price | None = Field(default=None, description="Верхняя цена из прежнего шаблона")


class QuoteTerms(Input):
    customer: str = Field(default="", max_length=120, description="Заказчик")
    discount: PERCENT = Field(default=Decimal("0"), description="Скидка на всю продажу, %")
    overhead: Price = Field(default=Decimal("0"), description="Дополнительные расходы по КП, руб.")
    target_margin: PERCENT = Field(default=Decimal("15"), description="Целевая маржинальность, %")


class Quote(QuoteTerms):
    name: str = Field(min_length=1, max_length=80, description="Название КП")
    items: list[QuoteItem] = Field(min_length=1, max_length=100)


class AnalysisInput(Input):
    quotes: list[Quote] = Field(min_length=1, max_length=100)
    basis: PriceBasis
    on_date: date
    rate_date: date | None
    rates: dict[Currency, RATE]

    @model_validator(mode="after")
    def check_rates(self):
        required = {item.currency for quote in self.quotes for item in quote.items}
        if required - self.rates.keys() or self.rates.get("RUB") != 1:
            raise ValueError("Нужны курсы всех валют закупки и RUB = 1")
        return self


class ItemResult(BaseModel):
    product: str
    quantity: float
    purchase_price: float
    currency: Currency
    rate: float = Field(description="Рублей за единицу валюты")
    purchase_total: float = Field(description="Сумма закупки позиции в рублях")
    sale_price: float
    sale_max: float | None
    sale_total: float = Field(description="Сумма продажи позиции до общей скидки, руб.")
    gross_profit: float = Field(description="Прибыль позиции до общей скидки и расходов, руб.")


class Scenario(BaseModel):
    growth: int
    cost: float
    profit: float
    margin: float | None


class QuoteResult(BaseModel):
    name: str
    customer: str
    discount: float
    overhead: float
    target_margin: float
    target_met: bool
    purchase_total: float
    sale_total: float
    discount_amount: float
    cost: float
    revenue: float
    profit: float
    margin: float | None
    status: str
    currency_risk: str
    required_revenue: float
    max_discount: float | None
    required_increase: float
    currency_limit: float | None
    scenarios: list[Scenario]
    items: list[ItemResult]


class AnalysisResult(BaseModel):
    basis: PriceBasis
    on_date: date
    rate_date: date | None
    source: Literal["Банк России", "Только RUB"]
    rates: dict[Currency, float]
    quotes: list[QuoteResult]


def money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def ratio(profit, revenue):
    return profit / revenue * 100 if revenue else None


def quote_status(profit, margin, target_met):
    if profit < 0:
        return "Убыточное"
    if margin is None:
        return "Нулевая выручка"
    if profit == 0:
        return "Безубыточное"
    return "Прибыльное" if target_met else "Низкомаржинальное"


def currency_risk(foreign_cost, scenario_profits):
    if foreign_cost == 0:
        return "Валютный риск отсутствует"
    for profit, level in zip(scenario_profits, ("Критический", "Высокий", "Средний")):
        if profit <= 0:
            return level
    return "Низкий"


def calculate_quote(quote, rates):
    rows = []
    exact_foreign_costs = []
    for item in quote.items:
        rate = rates[item.currency]
        exact_cost = item.quantity * item.purchase_price * rate
        if item.currency != "RUB":
            exact_foreign_costs.append(exact_cost)
        purchase_total = money(exact_cost)
        sale_total = money(item.quantity * item.sale_price)
        rows.append(dict(item.model_dump(), rate=rate, purchase_total=purchase_total,
                         sale_total=sale_total, gross_profit=sale_total - purchase_total))

    purchase = sum(row["purchase_total"] for row in rows)
    gross = sum(row["sale_total"] for row in rows)
    cost = purchase + quote.overhead
    revenue = money(gross * (1 - quote.discount / 100))
    profit = revenue - cost
    margin = ratio(profit, revenue)
    target_met = margin is not None and margin >= quote.target_margin
    target_revenue = cost / (1 - quote.target_margin / 100)
    required_revenue = max(CENT, target_revenue.quantize(CENT, rounding=ROUND_CEILING))
    max_discount = (1 - required_revenue / gross) * 100 if gross else None
    if max_discount is not None:
        max_discount = (min(Decimal("99.99"), max_discount.quantize(CENT, rounding=ROUND_FLOOR))
                        if max_discount >= 0 else None)

    foreign_cost = sum(money(value) for value in exact_foreign_costs)
    fixed_cost = cost - foreign_cost
    scenarios = []
    for growth in (5, 10, 20):
        factor = 1 + Decimal(growth) / 100
        scenario_cost = fixed_cost + sum(money(value * factor) for value in exact_foreign_costs)
        scenario_profit = revenue - scenario_cost
        scenario_margin = ratio(scenario_profit, revenue)
        scenarios.append(dict(growth=growth, cost=scenario_cost, profit=scenario_profit,
                              margin=money(scenario_margin) if scenario_margin is not None else None))
    if max(gross, cost, required_revenue, scenarios[-1]["cost"]) > MAX_TOTAL:
        raise HTTPException(400, f"Сумма по КП «{quote.name}» превышает допустимый диапазон.")

    return QuoteResult(
        **quote.model_dump(exclude={"items"}),
        target_met=target_met, purchase_total=purchase, sale_total=gross,
        discount_amount=gross - revenue, cost=cost, revenue=revenue, profit=profit,
        margin=money(margin) if margin is not None else None,
        status=quote_status(profit, margin, target_met),
        currency_risk=currency_risk(sum(exact_foreign_costs), [s["profit"] for s in scenarios]),
        required_revenue=required_revenue, max_discount=max_discount,
        required_increase=max(0, required_revenue - revenue),
        currency_limit=money(profit / foreign_cost * 100) if foreign_cost else None,
        scenarios=scenarios, items=rows,
    )


def analyze(data):
    return AnalysisResult(
        basis=data.basis, on_date=data.on_date, rate_date=data.rate_date, rates=data.rates,
        source="Банк России" if data.rate_date else "Только RUB",
        quotes=[calculate_quote(quote, data.rates) for quote in data.quotes],
    )


ANALYSIS_ANSWER = analyze(AnalysisInput(
    quotes=[Quote(name="Поставка оборудования", customer="ООО «Пример»",
                  discount=Decimal("5"), overhead=Decimal("5000"),
                  items=[QuoteItem(product="Оборудование", quantity=10, purchase_price=100,
                                   currency="USD", sale_price=10000)])],
    basis="fixed", on_date=date(2025, 1, 15), rate_date=date(2025, 1, 15),
    rates={"RUB": 1, "USD": Decimal("103.438")},
)).model_dump(mode="json")
