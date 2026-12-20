# План тестирования API

A01–A14 проверяют четыре исходных маршрута и неизвестный путь. B01–B04 проверяют интеграцию с Банком России и валидацию параметров. Учебные пределы времени отклика — менее 5 с для группы A и менее 15 с для группы B с учётом сетевого обращения к ЦБ. Требуются точное совпадение HTTP-кода и JSON с ожидаемыми, отсутствие непредусмотренных ошибок. C01–C04 проверяют многопозиционные КП. Предел времени для них — 5 секунд. Порядок ключей объекта и запись 400.0 вместо 400 не меняют результат.

Для GET тело не передаётся. Для JSON применяется Content-Type application/json, для файла — multipart/form-data с полем file. Сценарии D01–D04 проверяют анализ нового и прежнего форматов Excel и обработку ошибочных файлов.

## A01 Доступность

`GET /`

Без тела.

Ожидается HTTP 200.

```json
{
  "message": "Сервис поддержки принятия решений работает!"
}
```

## A02 Расчёт КП №1

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "purchase_price": 1000,
  "sale_min": 1200,
  "sale_max": 1500,
  "quantity": 2
}
```

Ожидается HTTP 200.

```json
{
  "name": "КП №1",
  "purchase_total": 2000,
  "revenue_min": 2400,
  "revenue_max": 3000,
  "profit_min": 400,
  "profit_max": 1000,
  "margin_min": 16.67,
  "margin_max": 33.33,
  "sale_min_with_vat": 1464,
  "sale_max_with_vat": 1830
}
```

## A03 Нулевая выручка

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "purchase_price": 1000,
  "sale_min": 0,
  "sale_max": 1500,
  "quantity": 2
}
```

Ожидается HTTP 200.

```json
{
  "name": "КП №1",
  "purchase_total": 2000,
  "revenue_min": 0,
  "revenue_max": 3000,
  "profit_min": -2000,
  "profit_max": 1000,
  "margin_min": null,
  "margin_max": 33.33,
  "sale_min_with_vat": 0,
  "sale_max_with_vat": 1830
}
```

## A04 Границы перепутаны

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "purchase_price": 1000,
  "sale_min": 1600,
  "sale_max": 1500,
  "quantity": 2
}
```

Ожидается HTTP 400.

```json
{
  "detail": "Минимальная цена выше максимальной"
}
```

## A05 Ноль единиц

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "purchase_price": 1000,
  "sale_min": 1200,
  "sale_max": 1500,
  "quantity": 0
}
```

Ожидается HTTP 422.

```json
{
  "detail": "Проверьте поле quantity"
}
```

## A06 Отрицательная закупка

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "purchase_price": -1,
  "sale_min": 1200,
  "sale_max": 1500,
  "quantity": 2
}
```

Ожидается HTTP 422.

```json
{
  "detail": "Проверьте поле purchase_price"
}
```

## A07 Рейтинг трёх КП

`POST /api/compare`


```json
{
  "offers": [
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2
    },
    {
      "name": "КП №2",
      "purchase_price": 900,
      "sale_min": 1150,
      "sale_max": 1300,
      "quantity": 2
    },
    {
      "name": "КП №3",
      "purchase_price": 1000,
      "sale_min": 900,
      "sale_max": 1700,
      "quantity": 2
    }
  ]
}
```

Ожидается HTTP 200.

```json
{
  "offers_count": 3,
  "recommended_offers": [
    "КП №2"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "ranking": [
    {
      "name": "КП №2",
      "purchase_total": 1800,
      "revenue_min": 2300,
      "revenue_max": 2600,
      "profit_min": 500,
      "profit_max": 800,
      "margin_min": 21.74,
      "margin_max": 30.77,
      "sale_min_with_vat": 1403,
      "sale_max_with_vat": 1586,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №1",
      "purchase_total": 2000,
      "revenue_min": 2400,
      "revenue_max": 3000,
      "profit_min": 400,
      "profit_max": 1000,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464,
      "sale_max_with_vat": 1830,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №3",
      "purchase_total": 2000,
      "revenue_min": 1800,
      "revenue_max": 3400,
      "profit_min": -200,
      "profit_max": 1400,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1098,
      "sale_max_with_vat": 2074,
      "risk": "Возможен убыток"
    }
  ]
}
```

## A08 Два лидера

`POST /api/compare`


```json
{
  "offers": [
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2
    },
    {
      "name": "КП №4",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2
    }
  ]
}
```

Ожидается HTTP 200.

```json
{
  "offers_count": 2,
  "recommended_offers": [
    "КП №1",
    "КП №4"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "ranking": [
    {
      "name": "КП №1",
      "purchase_total": 2000,
      "revenue_min": 2400,
      "revenue_max": 3000,
      "profit_min": 400,
      "profit_max": 1000,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464,
      "sale_max_with_vat": 1830,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №4",
      "purchase_total": 2000,
      "revenue_min": 2400,
      "revenue_max": 3000,
      "profit_min": 400,
      "profit_max": 1000,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464,
      "sale_max_with_vat": 1830,
      "risk": "Убыток не прогнозируется"
    }
  ]
}
```

## A09 Все допускают убыток

`POST /api/compare`


```json
{
  "offers": [
    {
      "name": "КП №3",
      "purchase_price": 1000,
      "sale_min": 900,
      "sale_max": 1700,
      "quantity": 2
    },
    {
      "name": "КП №1",
      "purchase_price": 1600,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2
    }
  ]
}
```

Ожидается HTTP 200.

```json
{
  "offers_count": 2,
  "recommended_offers": [],
  "reason": "Все предложения допускают убыток",
  "ranking": [
    {
      "name": "КП №3",
      "purchase_total": 2000,
      "revenue_min": 1800,
      "revenue_max": 3400,
      "profit_min": -200,
      "profit_max": 1400,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1098,
      "sale_max_with_vat": 2074,
      "risk": "Возможен убыток"
    },
    {
      "name": "КП №1",
      "purchase_total": 3200,
      "revenue_min": 2400,
      "revenue_max": 3000,
      "profit_min": -800,
      "profit_max": -200,
      "margin_min": -33.33,
      "margin_max": -6.67,
      "sale_min_with_vat": 1464,
      "sale_max_with_vat": 1830,
      "risk": "Убыток во всех сценариях"
    }
  ]
}
```

## A10 Мало вариантов

`POST /api/compare`


```json
{
  "offers": [
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2
    }
  ]
}
```

Ожидается HTTP 422.

```json
{
  "detail": "Для сравнения нужно от 2 до 100 КП"
}
```

## A11 Импорт Excel

`POST /api/upload`

Поле `file` — `test_offers.xlsx`.

Ожидается HTTP 200.

```json
{
  "offers_count": 3,
  "recommended_offers": [
    "КП №2"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "ranking": [
    {
      "name": "КП №2",
      "purchase_total": 1800,
      "revenue_min": 2300,
      "revenue_max": 2600,
      "profit_min": 500,
      "profit_max": 800,
      "margin_min": 21.74,
      "margin_max": 30.77,
      "sale_min_with_vat": 1403,
      "sale_max_with_vat": 1586,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №1",
      "purchase_total": 2000,
      "revenue_min": 2400,
      "revenue_max": 3000,
      "profit_min": 400,
      "profit_max": 1000,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464,
      "sale_max_with_vat": 1830,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №3",
      "purchase_total": 2000,
      "revenue_min": 1800,
      "revenue_max": 3400,
      "profit_min": -200,
      "profit_max": 1400,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1098,
      "sale_max_with_vat": 2074,
      "risk": "Возможен убыток"
    }
  ]
}
```

## A12 Неверные заголовки

`POST /api/upload`

Поле `file` — `tests/bad_headers.xlsx`.

Ожидается HTTP 400.

```json
{
  "detail": "Неверные заголовки таблицы"
}
```

## A13 Неверный формат

`POST /api/upload`

Поле `file` — `requirements.txt`.

Ожидается HTTP 400.

```json
{
  "detail": "Необходимо загрузить файл формата .xlsx"
}
```

## A14 Нет маршрута

`GET /api/missing`

Без тела.

Ожидается HTTP 404.

```json
{
  "detail": "Not Found"
}
```

## B01 Курсы на дату

`GET /api/rates?on_date=2025-01-15`

Без тела.

Ожидается HTTP 200.

```json
{
  "rate_date": "2025-01-15",
  "rates": {
    "RUB": 1,
    "USD": 103.438,
    "EUR": 106.2493,
    "CNY": 13.9486,
    "KZT": 0.195713
  }
}
```

## B02 Сравнение трёх валют

`POST /api/compare-currency`


```json
{
  "on_date": "2025-01-15",
  "offers": [
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2,
      "currency": "RUB"
    },
    {
      "name": "КП №2",
      "purchase_price": 9,
      "sale_min": 10.5,
      "sale_max": 13,
      "quantity": 2,
      "currency": "USD"
    },
    {
      "name": "КП №3",
      "purchase_price": 5000,
      "sale_min": 4500,
      "sale_max": 8500,
      "quantity": 2,
      "currency": "KZT"
    }
  ]
}
```

Ожидается HTTP 200.

```json
{
  "offers_count": 3,
  "recommended_offers": [
    "КП №1"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "on_date": "2025-01-15",
  "rate_date": "2025-01-15",
  "source": "Банк России",
  "rates": {
    "RUB": 1,
    "USD": 103.438,
    "KZT": 0.195713
  },
  "ranking": [
    {
      "name": "КП №1",
      "purchase_total": 2000,
      "revenue_min": 2400,
      "revenue_max": 3000,
      "profit_min": 400,
      "profit_max": 1000,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464,
      "sale_max_with_vat": 1830,
      "risk": "Убыток не прогнозируется",
      "currency": "RUB",
      "purchase_rub": 1000,
      "sale_min_rub": 1200,
      "sale_max_rub": 1500
    },
    {
      "name": "КП №2",
      "currency": "USD",
      "purchase_rub": 930.94,
      "sale_min_rub": 1086.1,
      "sale_max_rub": 1344.69,
      "purchase_total": 1861.88,
      "revenue_min": 2172.2,
      "revenue_max": 2689.38,
      "profit_min": 310.32,
      "profit_max": 827.5,
      "margin_min": 14.29,
      "margin_max": 30.77,
      "sale_min_with_vat": 1325.04,
      "sale_max_with_vat": 1640.52,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №3",
      "currency": "KZT",
      "purchase_rub": 978.56,
      "sale_min_rub": 880.71,
      "sale_max_rub": 1663.56,
      "purchase_total": 1957.12,
      "revenue_min": 1761.42,
      "revenue_max": 3327.12,
      "profit_min": -195.7,
      "profit_max": 1370,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1074.47,
      "sale_max_with_vat": 2029.54,
      "risk": "Возможен убыток"
    }
  ]
}
```

## B03 Слишком ранняя дата

`GET /api/rates?on_date=2010-01-01`

Без тела.

Ожидается HTTP 400.

```json
{
  "detail": "Для сравнения выберите дату начиная с 01.01.2020"
}
```

## B04 Неподдерживаемая валюта

`POST /api/compare-currency`


```json
{
  "on_date": "2025-01-15",
  "offers": [
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2,
      "currency": "XXX"
    },
    {
      "name": "КП №2",
      "purchase_price": 9,
      "sale_min": 10.5,
      "sale_max": 13,
      "quantity": 2,
      "currency": "USD"
    }
  ]
}
```

Ожидается HTTP 422.

```json
{
  "detail": "Проверьте поле offers.0.currency"
}
```

## C01 Три позиции

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "items": [
    {
      "name": "Баббит Б83",
      "purchase_price": 2500,
      "sale_min": 2800,
      "sale_max": 3000,
      "quantity": 100
    },
    {
      "name": "Пруток латунный",
      "purchase_price": 900,
      "sale_min": 1100,
      "sale_max": 1300,
      "quantity": 50
    },
    {
      "name": "Лист медный",
      "purchase_price": 1200,
      "sale_min": 1400,
      "sale_max": 1600,
      "quantity": 200
    }
  ]
}
```

Ожидается HTTP 200.

```json
{
  "name": "КП №1",
  "purchase_total": 535000,
  "revenue_min": 615000,
  "revenue_max": 685000,
  "profit_min": 80000,
  "profit_max": 150000,
  "margin_min": 13.01,
  "margin_max": 21.9,
  "risk": "Убыток не прогнозируется",
  "items": [
    {
      "name": "Баббит Б83",
      "purchase_price": 2500,
      "sale_min": 2800,
      "sale_max": 3000,
      "quantity": 100,
      "purchase_total": 250000,
      "revenue_min": 280000,
      "revenue_max": 300000,
      "profit_min": 30000,
      "profit_max": 50000,
      "margin_min": 10.71,
      "margin_max": 16.67,
      "risk": "Убыток не прогнозируется",
      "sale_min_with_vat": 3416.0,
      "sale_max_with_vat": 3660.0
    },
    {
      "name": "Пруток латунный",
      "purchase_price": 900,
      "sale_min": 1100,
      "sale_max": 1300,
      "quantity": 50,
      "purchase_total": 45000,
      "revenue_min": 55000,
      "revenue_max": 65000,
      "profit_min": 10000,
      "profit_max": 20000,
      "margin_min": 18.18,
      "margin_max": 30.77,
      "risk": "Убыток не прогнозируется",
      "sale_min_with_vat": 1342.0,
      "sale_max_with_vat": 1586.0
    },
    {
      "name": "Лист медный",
      "purchase_price": 1200,
      "sale_min": 1400,
      "sale_max": 1600,
      "quantity": 200,
      "purchase_total": 240000,
      "revenue_min": 280000,
      "revenue_max": 320000,
      "profit_min": 40000,
      "profit_max": 80000,
      "margin_min": 14.29,
      "margin_max": 25.0,
      "risk": "Убыток не прогнозируется",
      "sale_min_with_vat": 1708.0,
      "sale_max_with_vat": 1952.0
    }
  ]
}
```

## C02 Два КП по три позиции

`POST /api/compare`


```json
{
  "offers": [
    {
      "name": "КП №1",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_price": 2500,
          "sale_min": 2800,
          "sale_max": 3000,
          "quantity": 100
        },
        {
          "name": "Пруток латунный",
          "purchase_price": 900,
          "sale_min": 1100,
          "sale_max": 1300,
          "quantity": 50
        },
        {
          "name": "Лист медный",
          "purchase_price": 1200,
          "sale_min": 1400,
          "sale_max": 1600,
          "quantity": 200
        }
      ]
    },
    {
      "name": "КП №2",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_price": 2350,
          "sale_min": 2800,
          "sale_max": 3000,
          "quantity": 100
        },
        {
          "name": "Пруток латунный",
          "purchase_price": 1150,
          "sale_min": 1100,
          "sale_max": 1300,
          "quantity": 50
        },
        {
          "name": "Лист медный",
          "purchase_price": 1150,
          "sale_min": 1400,
          "sale_max": 1600,
          "quantity": 200
        }
      ]
    }
  ]
}
```

Ожидается HTTP 200.

```json
{
  "offers_count": 2,
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "recommended_offers": [
    "КП №2"
  ],
  "ranking": [
    {
      "name": "КП №2",
      "purchase_total": 522500,
      "revenue_min": 615000,
      "revenue_max": 685000,
      "profit_min": 92500,
      "profit_max": 162500,
      "margin_min": 15.04,
      "margin_max": 23.72,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_price": 2350,
          "sale_min": 2800,
          "sale_max": 3000,
          "quantity": 100,
          "purchase_total": 235000,
          "revenue_min": 280000,
          "revenue_max": 300000,
          "profit_min": 45000,
          "profit_max": 65000,
          "margin_min": 16.07,
          "margin_max": 21.67,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0
        },
        {
          "name": "Пруток латунный",
          "purchase_price": 1150,
          "sale_min": 1100,
          "sale_max": 1300,
          "quantity": 50,
          "purchase_total": 57500,
          "revenue_min": 55000,
          "revenue_max": 65000,
          "profit_min": -2500,
          "profit_max": 7500,
          "margin_min": -4.55,
          "margin_max": 11.54,
          "risk": "Возможен убыток",
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0
        },
        {
          "name": "Лист медный",
          "purchase_price": 1150,
          "sale_min": 1400,
          "sale_max": 1600,
          "quantity": 200,
          "purchase_total": 230000,
          "revenue_min": 280000,
          "revenue_max": 320000,
          "profit_min": 50000,
          "profit_max": 90000,
          "margin_min": 17.86,
          "margin_max": 28.12,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0
        }
      ]
    },
    {
      "name": "КП №1",
      "purchase_total": 535000,
      "revenue_min": 615000,
      "revenue_max": 685000,
      "profit_min": 80000,
      "profit_max": 150000,
      "margin_min": 13.01,
      "margin_max": 21.9,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_price": 2500,
          "sale_min": 2800,
          "sale_max": 3000,
          "quantity": 100,
          "purchase_total": 250000,
          "revenue_min": 280000,
          "revenue_max": 300000,
          "profit_min": 30000,
          "profit_max": 50000,
          "margin_min": 10.71,
          "margin_max": 16.67,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0
        },
        {
          "name": "Пруток латунный",
          "purchase_price": 900,
          "sale_min": 1100,
          "sale_max": 1300,
          "quantity": 50,
          "purchase_total": 45000,
          "revenue_min": 55000,
          "revenue_max": 65000,
          "profit_min": 10000,
          "profit_max": 20000,
          "margin_min": 18.18,
          "margin_max": 30.77,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0
        },
        {
          "name": "Лист медный",
          "purchase_price": 1200,
          "sale_min": 1400,
          "sale_max": 1600,
          "quantity": 200,
          "purchase_total": 240000,
          "revenue_min": 280000,
          "revenue_max": 320000,
          "profit_min": 40000,
          "profit_max": 80000,
          "margin_min": 14.29,
          "margin_max": 25.0,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0
        }
      ]
    }
  ]
}
```

## C03 Шесть строк в Excel

`POST /api/upload`

Поле `file` — `offers_items.xlsx`.

Ожидается HTTP 200.

```json
{
  "offers_count": 2,
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "recommended_offers": [
    "КП №2"
  ],
  "ranking": [
    {
      "name": "КП №2",
      "purchase_total": 522500,
      "revenue_min": 615000,
      "revenue_max": 685000,
      "profit_min": 92500,
      "profit_max": 162500,
      "margin_min": 15.04,
      "margin_max": 23.72,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_price": 2350,
          "sale_min": 2800,
          "sale_max": 3000,
          "quantity": 100,
          "purchase_total": 235000,
          "revenue_min": 280000,
          "revenue_max": 300000,
          "profit_min": 45000,
          "profit_max": 65000,
          "margin_min": 16.07,
          "margin_max": 21.67,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0
        },
        {
          "name": "Пруток латунный",
          "purchase_price": 1150,
          "sale_min": 1100,
          "sale_max": 1300,
          "quantity": 50,
          "purchase_total": 57500,
          "revenue_min": 55000,
          "revenue_max": 65000,
          "profit_min": -2500,
          "profit_max": 7500,
          "margin_min": -4.55,
          "margin_max": 11.54,
          "risk": "Возможен убыток",
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0
        },
        {
          "name": "Лист медный",
          "purchase_price": 1150,
          "sale_min": 1400,
          "sale_max": 1600,
          "quantity": 200,
          "purchase_total": 230000,
          "revenue_min": 280000,
          "revenue_max": 320000,
          "profit_min": 50000,
          "profit_max": 90000,
          "margin_min": 17.86,
          "margin_max": 28.12,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0
        }
      ]
    },
    {
      "name": "КП №1",
      "purchase_total": 535000,
      "revenue_min": 615000,
      "revenue_max": 685000,
      "profit_min": 80000,
      "profit_max": 150000,
      "margin_min": 13.01,
      "margin_max": 21.9,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_price": 2500,
          "sale_min": 2800,
          "sale_max": 3000,
          "quantity": 100,
          "purchase_total": 250000,
          "revenue_min": 280000,
          "revenue_max": 300000,
          "profit_min": 30000,
          "profit_max": 50000,
          "margin_min": 10.71,
          "margin_max": 16.67,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0
        },
        {
          "name": "Пруток латунный",
          "purchase_price": 900,
          "sale_min": 1100,
          "sale_max": 1300,
          "quantity": 50,
          "purchase_total": 45000,
          "revenue_min": 55000,
          "revenue_max": 65000,
          "profit_min": 10000,
          "profit_max": 20000,
          "margin_min": 18.18,
          "margin_max": 30.77,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0
        },
        {
          "name": "Лист медный",
          "purchase_price": 1200,
          "sale_min": 1400,
          "sale_max": 1600,
          "quantity": 200,
          "purchase_total": 240000,
          "revenue_min": 280000,
          "revenue_max": 320000,
          "profit_min": 40000,
          "profit_max": 80000,
          "margin_min": 14.29,
          "margin_max": 25.0,
          "risk": "Убыток не прогнозируется",
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0
        }
      ]
    }
  ]
}
```

## C04 Нулевое количество во второй позиции

`POST /api/calculate`


```json
{
  "name": "КП №1",
  "items": [
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 2
    },
    {
      "name": "КП №1",
      "purchase_price": 1000,
      "sale_min": 1200,
      "sale_max": 1500,
      "quantity": 0
    }
  ]
}
```

Ожидается HTTP 422.

```json
{
  "detail": "Проверьте поле items.1.quantity"
}
```

## D01 Три КП из нового шаблона

Отправьте `POST /api/analyze-excel?on_date=2025-01-15` с файлом `kp_template.xlsx` в поле `file`. Ожидается HTTP 200 и три элемента `quotes` по три позиции. Поле `basis` равно `fixed`. Источник — «Банк России», фактическая дата курса — 15.01.2025. Курс за единицу составляет 103,438 руб. для USD и 13,9486 руб. для CNY.

| КП | Выручка, руб. | Себестоимость, руб. | Прибыль, руб. | Маржинальность | Прибыль при росте курса на 20%, руб. | Риск |
|---|---:|---:|---:|---:|---:|---|
| «Альфа» | 245 088,00 | 175 254,17 | 69 833,83 | 28,49% | 37 783,00 | Низкий |
| «Вектор» | 230 300,00 | 207 150,77 | 23 149,23 | 10,05% | −14 700,92 | Средний |
| «Спектр» | 207 855,00 | 225 315,68 | −17 460,68 | −8,40% | −58 523,81 | Критический |

У «Альфы» первая позиция — 10 приводов по 108 USD. Сумма закупки 111 713,04 руб., сумма продажи 165 000,00 руб. и прибыль позиции 53 286,96 руб. Скидка и расходы применяются к КП в целом.

## D02 Прежний рублёвый шаблон

Отправьте тот же запрос с `offers_items.xlsx`. Ожидается HTTP 200, `basis: "minimum"`, `rate_date: null`, два КП по три позиции и прибыль 80 000,00 и 92 500,00 руб. По первой позиции КП №1 нижняя цена продажи 2 800 руб., верхняя 3 000 руб.

## D03 Неверные заголовки Excel

Выберите `tests/bad_headers.xlsx`. Ожидается HTTP 400 и сообщение «Неверные заголовки таблицы».

## D04 Файл другого формата

Выберите `requirements.txt` в Postman. Ожидается HTTP 400 и сообщение о формате `.xlsx`. В интерфейсе ограничение отображается до отправки файла.

## Проверка интерфейса

1. Выберите `kp_template.xlsx`, дату 15.01.2025 и нажмите «Рассчитать и проанализировать». Проверьте таблицу D01 и откройте «Просмотр» у «Альфы». Зафиксируйте скриншот позиции с суммами и применённых курсов.
2. Сохраните все три КП, откройте архив и обновите страницу. Все три КП присутствуют. Сравнение становится доступно при выборе двух или более КП. При выборе всех трёх в заключении «Альфа» лидирует по прибыли и сохраняет прибыль при росте курса.
3. Нажмите «Печать» у «Альфы». В документе для заказчика три позиции, стоимость товаров 255 300,00 руб., скидка 10 212,00 руб. и итог 245 088,00 руб. Сохраните через «Печать / Сохранить PDF».
4. Для проверки внешнего API нажмите «Показать курсы ЦБ» на той же дате и раскройте «Запрос и ответ». Повторите D01 в Swagger, чтобы зафиксировать метод, HTTP-код и курсы. При запуске с `--offline` валютный расчёт возвращает HTTP 503. В этом режиме D02 продолжает работать.
