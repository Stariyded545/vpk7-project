"""Общий словарь полей двух сервисов. Описания Field видны в Swagger."""
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
Currency = Literal["RUB", "USD", "EUR", "CNY", "KZT"]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class OfferInput(Input):
    name: str = Field(min_length=1, max_length=80, description="Название варианта КП", examples=["КП №1"])
    purchase_price: Price = Field(description="Закупка за единицу, руб. без НДС", examples=[1000])
    sale_min: Price = Field(description="Нижняя цена продажи за единицу без НДС", examples=[1200])
    sale_max: Price = Field(description="Верхняя цена продажи, не ниже sale_min", examples=[1500])
    quantity: int = Field(gt=0, le=1000000, description="Количество единиц в партии", examples=[2])

    @field_validator("quantity", "purchase_price", "sale_min", "sale_max", mode="before")
    @classmethod
    def check_number(cls, value):
        if isinstance(value, bool):
            raise ValueError("Ожидается число")
        return value


class Line(OfferInput):
    """Товарная позиция. Три цены заданы за единицу в валюте КП."""
    name: str = Field(min_length=1, max_length=120, description="Наименование товара", examples=["Баббит Б83"])
    purchase_price: Price = Field(description="Закупка за единицу без НДС")


class Document(Input):
    name: str = Field(min_length=1, max_length=80, description="Название КП или поставщика")
    items: list[Line] = Field(min_length=1, max_length=100, description="Позиции одного КП в порядке ввода")


class CurrencyDocument(Document):
    currency: Currency = Field(description="Общая валюта всех позиций предложения")


class CompareInput(Input):
    offers: list[OfferInput | Document] = Field(min_length=2, max_length=100, description="От 2 до 100 вариантов КП")


class CurrencyOffer(OfferInput):
    currency: Currency = Field(description="Общая валюта всех трёх цен этого КП", examples=["USD"])


class CurrencyInput(Input):
    on_date: date = Field(description="Дата сравнения в формате ГГГГ-ММ-ДД", examples=["2025-01-15"])
    offers: list[CurrencyOffer | CurrencyDocument] = Field(min_length=2, max_length=100, description="КП с разными названиями")

    @field_validator("on_date", mode="before")
    @classmethod
    def date_format(cls, value):
        if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
            raise ValueError("Ожидается дата ГГГГ-ММ-ДД")
        return value


class Rates(BaseModel):
    rate_date: date = Field(description="Фактическая дата котировок из ответа Банка России")
    rates: dict[str, float] = Field(description="Рубли за одну единицу валюты, включая RUB = 1")


class Message(BaseModel):
    message: str = Field(description="Сообщение о работе текущего API")


class Error(BaseModel):
    detail: str = Field(description="Причина ошибки на русском языке")


class Totals(BaseModel):
    name: str = Field(description="Наименование КП")
    purchase_total: float = Field(description="Закупка всей партии без доставки, руб.")
    revenue_min: float = Field(description="Выручка при нижней цене, руб.")
    revenue_max: float = Field(description="Выручка при верхней цене, руб.")
    profit_min: float = Field(description="Прибыль при нижней цене, руб.")
    profit_max: float = Field(description="Прибыль при верхней цене, руб.")
    margin_min: float | None = Field(description="Рентабельность при нижней цене, %. При нулевой выручке — null")
    margin_max: float | None = Field(description="Рентабельность при верхней цене, %. При нулевой выручке — null")


class OfferResult(Totals):
    sale_min_with_vat: float = Field(description="Нижняя цена за единицу с НДС 22%, руб.")
    sale_max_with_vat: float = Field(description="Верхняя цена за единицу с НДС 22%, руб.")


class RankedOffer(OfferResult):
    risk: Literal["Убыток во всех сценариях", "Возможен убыток", "Убыток не прогнозируется"] = Field(description="Оценка риска в заданном диапазоне")


class LineResult(RankedOffer):
    quantity: int = Field(description="Количество единиц этой позиции")
    purchase_price: float = Field(description="Закупка за единицу, руб.")
    sale_min: float = Field(description="Нижняя цена за единицу, руб.")
    sale_max: float = Field(description="Верхняя цена за единицу, руб.")


class DocumentResult(Totals):
    risk: str = Field(description="Риск по сумме всего КП")
    items: list[LineResult] = Field(min_length=1, description="Цены, суммы, прибыль, рентабельность и риск каждой позиции")


class CompareResult(BaseModel):
    offers_count: int = Field(description="Количество сравниваемых вариантов")
    recommended_offers: list[str] = Field(description="Названия лидеров. Если все допускают убыток, список пуст")
    reason: str = Field(description="Основание рекомендации или отказа")
    ranking: list[RankedOffer | DocumentResult] = Field(description="КП по убыванию минимальной прибыли, затем рентабельности")


class ConvertedOffer(RankedOffer):
    currency: Currency = Field(description="Исходная валюта КП")
    purchase_rub: float = Field(description="Закупка за единицу после пересчёта, руб.")
    sale_min_rub: float = Field(description="Нижняя цена за единицу после пересчёта, руб.")
    sale_max_rub: float = Field(description="Верхняя цена за единицу после пересчёта, руб.")


class ConvertedDocument(DocumentResult):
    currency: Currency = Field(description="Общая исходная валюта позиций. В расчёте все цены в рублях")


class CurrencyResult(CompareResult):
    ranking: list[ConvertedOffer | ConvertedDocument] = Field(description="Рейтинг после приведения цен к рублям")
    on_date: date = Field(description="Запрошенная дата")
    rate_date: date | None = Field(description="Дата курсов ЦБ. Для запроса только в RUB — null")
    rates: dict[str, float] = Field(description="Применённые курсы в рублях за единицу")
    source: Literal["Банк России", "Только RUB"] = Field(description="Источник конвертации")
