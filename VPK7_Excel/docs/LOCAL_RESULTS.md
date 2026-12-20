# Локальная проверка KP Analytics

## Анализ Excel в версии 2.2.0

Локальный прогон четырёх Postman-коллекций через Newman выполнил 26 запросов и 81 проверку без ошибок. Python выполнил 36 тестов через `python -m unittest -q`. Для D01 сервер получил курсы Банка России на 15.01.2025 через SOAP POST. Значения из Excel совпали с таблицей ожидаемых результатов. [План тестирования](TEST_PLAN.md#d01-три-кп-из-нового-шаблона).

| Сценарий | Файл | HTTP | Время, мс | Проверки |
|---|---|---:|---:|---:|
| D01 Три КП в новом формате | kp_template.xlsx | 200 | 2976 | 5 из 5 |
| D02 Два КП в прежнем формате | offers_items.xlsx | 200 | 30 | 4 из 4 |
| D03 Неверные заголовки | tests/bad_headers.xlsx | 400 | 17 | 3 из 3 |
| D04 Неверный формат | requirements.txt | 400 | 7 | 3 из 3 |

В Chromium проверены загрузка обоих форматов, получение курса, сообщение об ошибке, сохранение и удаление КП, сохранность архива после обновления, три диаграммы, просмотр позиций, печать в PDF и запрос из Swagger UI. В печатном документе «Альфы» итоговая сумма равна 245 088,00 руб. Это результаты локального запуска на портах 5500, 8000 и 8001.

## Ранее зафиксированные ответы A01–C04

Адрес — http://127.0.0.1:8000. Два локальных процесса FastAPI. В B01 и B02 получены реальные ответы Банка России. Проверены статус, полное содержимое JSON и время < 5000 мс для A и C, < 15000 мс для B. Это локальные замеры. Ожидаемые ответы и входные данные приведены в [плане](TEST_PLAN.md).

| № | Маршрут | HTTP | мс | Проверки |
|---|---|---:|---:|---:|
| A01 | GET / | 200 | 25 | 3 из 3 |
| A02 | POST /api/calculate | 200 | 29 | 3 из 3 |
| A03 | POST /api/calculate | 200 | 11 | 3 из 3 |
| A04 | POST /api/calculate | 400 | 10 | 3 из 3 |
| A05 | POST /api/calculate | 422 | 2 | 3 из 3 |
| A06 | POST /api/calculate | 422 | 3 | 3 из 3 |
| A07 | POST /api/compare | 200 | 11 | 3 из 3 |
| A08 | POST /api/compare | 200 | 12 | 3 из 3 |
| A09 | POST /api/compare | 200 | 15 | 3 из 3 |
| A10 | POST /api/compare | 422 | 2 | 3 из 3 |
| A11 | POST /api/upload | 200 | 18 | 3 из 3 |
| A12 | POST /api/upload | 400 | 6 | 3 из 3 |
| A13 | POST /api/upload | 400 | 2 | 3 из 3 |
| A14 | GET /api/missing | 404 | 1 | 3 из 3 |
| B01 | GET /api/rates | 200 | 7120 | 3 из 3 |
| B02 | POST /api/compare-currency | 200 | 3857 | 3 из 3 |
| B03 | GET /api/rates | 400 | 3 | 3 из 3 |
| B04 | POST /api/compare-currency | 422 | 3 | 3 из 3 |
| C01 | POST /api/calculate | 200 | 42 | 3 из 3 |
| C02 | POST /api/compare | 200 | 11 | 3 из 3 |
| C03 | POST /api/upload | 200 | 20 | 3 из 3 |
| C04 | POST /api/calculate | 422 | 2 | 3 из 3 |

## A01 Доступность

Фактический ответ HTTP 200 за 25 мс.

```json
{
  "message": "Сервис поддержки принятия решений работает!"
}
```

## A02 Расчёт КП №1

Фактический ответ HTTP 200 за 29 мс.

```json
{
  "name": "КП №1",
  "purchase_total": 2000.0,
  "revenue_min": 2400.0,
  "revenue_max": 3000.0,
  "profit_min": 400.0,
  "profit_max": 1000.0,
  "margin_min": 16.67,
  "margin_max": 33.33,
  "sale_min_with_vat": 1464.0,
  "sale_max_with_vat": 1830.0
}
```

## A03 Нулевая выручка

Фактический ответ HTTP 200 за 11 мс.

```json
{
  "name": "КП №1",
  "purchase_total": 2000.0,
  "revenue_min": 0.0,
  "revenue_max": 3000.0,
  "profit_min": -2000.0,
  "profit_max": 1000.0,
  "margin_min": null,
  "margin_max": 33.33,
  "sale_min_with_vat": 0.0,
  "sale_max_with_vat": 1830.0
}
```

## A04 Границы перепутаны

Фактический ответ HTTP 400 за 10 мс.

```json
{
  "detail": "Минимальная цена выше максимальной"
}
```

## A05 Ноль единиц

Фактический ответ HTTP 422 за 2 мс.

```json
{
  "detail": "Проверьте поле quantity"
}
```

## A06 Отрицательная закупка

Фактический ответ HTTP 422 за 3 мс.

```json
{
  "detail": "Проверьте поле purchase_price"
}
```

## A07 Рейтинг трёх КП

Фактический ответ HTTP 200 за 11 мс.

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
      "purchase_total": 1800.0,
      "revenue_min": 2300.0,
      "revenue_max": 2600.0,
      "profit_min": 500.0,
      "profit_max": 800.0,
      "margin_min": 21.74,
      "margin_max": 30.77,
      "sale_min_with_vat": 1403.0,
      "sale_max_with_vat": 1586.0,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №1",
      "purchase_total": 2000.0,
      "revenue_min": 2400.0,
      "revenue_max": 3000.0,
      "profit_min": 400.0,
      "profit_max": 1000.0,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464.0,
      "sale_max_with_vat": 1830.0,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №3",
      "purchase_total": 2000.0,
      "revenue_min": 1800.0,
      "revenue_max": 3400.0,
      "profit_min": -200.0,
      "profit_max": 1400.0,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1098.0,
      "sale_max_with_vat": 2074.0,
      "risk": "Возможен убыток"
    }
  ]
}
```

## A08 Два лидера

Фактический ответ HTTP 200 за 12 мс.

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
      "purchase_total": 2000.0,
      "revenue_min": 2400.0,
      "revenue_max": 3000.0,
      "profit_min": 400.0,
      "profit_max": 1000.0,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464.0,
      "sale_max_with_vat": 1830.0,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №4",
      "purchase_total": 2000.0,
      "revenue_min": 2400.0,
      "revenue_max": 3000.0,
      "profit_min": 400.0,
      "profit_max": 1000.0,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464.0,
      "sale_max_with_vat": 1830.0,
      "risk": "Убыток не прогнозируется"
    }
  ]
}
```

## A09 Все допускают убыток

Фактический ответ HTTP 200 за 15 мс.

```json
{
  "offers_count": 2,
  "recommended_offers": [],
  "reason": "Все предложения допускают убыток",
  "ranking": [
    {
      "name": "КП №3",
      "purchase_total": 2000.0,
      "revenue_min": 1800.0,
      "revenue_max": 3400.0,
      "profit_min": -200.0,
      "profit_max": 1400.0,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1098.0,
      "sale_max_with_vat": 2074.0,
      "risk": "Возможен убыток"
    },
    {
      "name": "КП №1",
      "purchase_total": 3200.0,
      "revenue_min": 2400.0,
      "revenue_max": 3000.0,
      "profit_min": -800.0,
      "profit_max": -200.0,
      "margin_min": -33.33,
      "margin_max": -6.67,
      "sale_min_with_vat": 1464.0,
      "sale_max_with_vat": 1830.0,
      "risk": "Убыток во всех сценариях"
    }
  ]
}
```

## A10 Мало вариантов

Фактический ответ HTTP 422 за 2 мс.

```json
{
  "detail": "Для сравнения нужно от 2 до 100 КП"
}
```

## A11 Импорт Excel

Фактический ответ HTTP 200 за 18 мс.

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
      "purchase_total": 1800.0,
      "revenue_min": 2300.0,
      "revenue_max": 2600.0,
      "profit_min": 500.0,
      "profit_max": 800.0,
      "margin_min": 21.74,
      "margin_max": 30.77,
      "sale_min_with_vat": 1403.0,
      "sale_max_with_vat": 1586.0,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №1",
      "purchase_total": 2000.0,
      "revenue_min": 2400.0,
      "revenue_max": 3000.0,
      "profit_min": 400.0,
      "profit_max": 1000.0,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464.0,
      "sale_max_with_vat": 1830.0,
      "risk": "Убыток не прогнозируется"
    },
    {
      "name": "КП №3",
      "purchase_total": 2000.0,
      "revenue_min": 1800.0,
      "revenue_max": 3400.0,
      "profit_min": -200.0,
      "profit_max": 1400.0,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1098.0,
      "sale_max_with_vat": 2074.0,
      "risk": "Возможен убыток"
    }
  ]
}
```

## A12 Неверные заголовки

Фактический ответ HTTP 400 за 6 мс.

```json
{
  "detail": "Неверные заголовки таблицы"
}
```

## A13 Неверный формат

Фактический ответ HTTP 400 за 2 мс.

```json
{
  "detail": "Необходимо загрузить файл формата .xlsx"
}
```

## A14 Нет маршрута

Фактический ответ HTTP 404 за 1 мс.

```json
{
  "detail": "Not Found"
}
```

## B01 Курсы на дату

Фактический ответ HTTP 200 за 7120 мс.

```json
{
  "rate_date": "2025-01-15",
  "rates": {
    "RUB": 1.0,
    "USD": 103.438,
    "EUR": 106.2493,
    "KZT": 0.195713,
    "CNY": 13.9486
  }
}
```

## B02 Сравнение трёх валют

Фактический ответ HTTP 200 за 3857 мс.

```json
{
  "offers_count": 3,
  "recommended_offers": [
    "КП №1"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "ranking": [
    {
      "name": "КП №1",
      "purchase_total": 2000.0,
      "revenue_min": 2400.0,
      "revenue_max": 3000.0,
      "profit_min": 400.0,
      "profit_max": 1000.0,
      "margin_min": 16.67,
      "margin_max": 33.33,
      "sale_min_with_vat": 1464.0,
      "sale_max_with_vat": 1830.0,
      "risk": "Убыток не прогнозируется",
      "currency": "RUB",
      "purchase_rub": 1000.0,
      "sale_min_rub": 1200.0,
      "sale_max_rub": 1500.0
    },
    {
      "name": "КП №2",
      "purchase_total": 1861.88,
      "revenue_min": 2172.2,
      "revenue_max": 2689.38,
      "profit_min": 310.32,
      "profit_max": 827.5,
      "margin_min": 14.29,
      "margin_max": 30.77,
      "sale_min_with_vat": 1325.04,
      "sale_max_with_vat": 1640.52,
      "risk": "Убыток не прогнозируется",
      "currency": "USD",
      "purchase_rub": 930.94,
      "sale_min_rub": 1086.1,
      "sale_max_rub": 1344.69
    },
    {
      "name": "КП №3",
      "purchase_total": 1957.12,
      "revenue_min": 1761.42,
      "revenue_max": 3327.12,
      "profit_min": -195.7,
      "profit_max": 1370.0,
      "margin_min": -11.11,
      "margin_max": 41.18,
      "sale_min_with_vat": 1074.47,
      "sale_max_with_vat": 2029.54,
      "risk": "Возможен убыток",
      "currency": "KZT",
      "purchase_rub": 978.56,
      "sale_min_rub": 880.71,
      "sale_max_rub": 1663.56
    }
  ],
  "on_date": "2025-01-15",
  "rate_date": "2025-01-15",
  "rates": {
    "RUB": 1.0,
    "USD": 103.438,
    "KZT": 0.195713
  },
  "source": "Банк России"
}
```

## B03 Слишком ранняя дата

Фактический ответ HTTP 400 за 3 мс.

```json
{
  "detail": "Для сравнения выберите дату начиная с 01.01.2020"
}
```

## B04 Неподдерживаемая валюта

Фактический ответ HTTP 422 за 3 мс.

```json
{
  "detail": "Проверьте поле offers.0.currency"
}
```

## C01 Три позиции

Фактический ответ HTTP 200 за 42 мс.

```json
{
  "name": "КП №1",
  "purchase_total": 535000.0,
  "revenue_min": 615000.0,
  "revenue_max": 685000.0,
  "profit_min": 80000.0,
  "profit_max": 150000.0,
  "margin_min": 13.01,
  "margin_max": 21.9,
  "risk": "Убыток не прогнозируется",
  "items": [
    {
      "name": "Баббит Б83",
      "purchase_total": 250000.0,
      "revenue_min": 280000.0,
      "revenue_max": 300000.0,
      "profit_min": 30000.0,
      "profit_max": 50000.0,
      "margin_min": 10.71,
      "margin_max": 16.67,
      "sale_min_with_vat": 3416.0,
      "sale_max_with_vat": 3660.0,
      "risk": "Убыток не прогнозируется",
      "quantity": 100,
      "purchase_price": 2500.0,
      "sale_min": 2800.0,
      "sale_max": 3000.0
    },
    {
      "name": "Пруток латунный",
      "purchase_total": 45000.0,
      "revenue_min": 55000.0,
      "revenue_max": 65000.0,
      "profit_min": 10000.0,
      "profit_max": 20000.0,
      "margin_min": 18.18,
      "margin_max": 30.77,
      "sale_min_with_vat": 1342.0,
      "sale_max_with_vat": 1586.0,
      "risk": "Убыток не прогнозируется",
      "quantity": 50,
      "purchase_price": 900.0,
      "sale_min": 1100.0,
      "sale_max": 1300.0
    },
    {
      "name": "Лист медный",
      "purchase_total": 240000.0,
      "revenue_min": 280000.0,
      "revenue_max": 320000.0,
      "profit_min": 40000.0,
      "profit_max": 80000.0,
      "margin_min": 14.29,
      "margin_max": 25.0,
      "sale_min_with_vat": 1708.0,
      "sale_max_with_vat": 1952.0,
      "risk": "Убыток не прогнозируется",
      "quantity": 200,
      "purchase_price": 1200.0,
      "sale_min": 1400.0,
      "sale_max": 1600.0
    }
  ]
}
```

## C02 Два КП по три позиции

Фактический ответ HTTP 200 за 11 мс.

```json
{
  "offers_count": 2,
  "recommended_offers": [
    "КП №2"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "ranking": [
    {
      "name": "КП №2",
      "purchase_total": 522500.0,
      "revenue_min": 615000.0,
      "revenue_max": 685000.0,
      "profit_min": 92500.0,
      "profit_max": 162500.0,
      "margin_min": 15.04,
      "margin_max": 23.72,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_total": 235000.0,
          "revenue_min": 280000.0,
          "revenue_max": 300000.0,
          "profit_min": 45000.0,
          "profit_max": 65000.0,
          "margin_min": 16.07,
          "margin_max": 21.67,
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 100,
          "purchase_price": 2350.0,
          "sale_min": 2800.0,
          "sale_max": 3000.0
        },
        {
          "name": "Пруток латунный",
          "purchase_total": 57500.0,
          "revenue_min": 55000.0,
          "revenue_max": 65000.0,
          "profit_min": -2500.0,
          "profit_max": 7500.0,
          "margin_min": -4.55,
          "margin_max": 11.54,
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0,
          "risk": "Возможен убыток",
          "quantity": 50,
          "purchase_price": 1150.0,
          "sale_min": 1100.0,
          "sale_max": 1300.0
        },
        {
          "name": "Лист медный",
          "purchase_total": 230000.0,
          "revenue_min": 280000.0,
          "revenue_max": 320000.0,
          "profit_min": 50000.0,
          "profit_max": 90000.0,
          "margin_min": 17.86,
          "margin_max": 28.12,
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 200,
          "purchase_price": 1150.0,
          "sale_min": 1400.0,
          "sale_max": 1600.0
        }
      ]
    },
    {
      "name": "КП №1",
      "purchase_total": 535000.0,
      "revenue_min": 615000.0,
      "revenue_max": 685000.0,
      "profit_min": 80000.0,
      "profit_max": 150000.0,
      "margin_min": 13.01,
      "margin_max": 21.9,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_total": 250000.0,
          "revenue_min": 280000.0,
          "revenue_max": 300000.0,
          "profit_min": 30000.0,
          "profit_max": 50000.0,
          "margin_min": 10.71,
          "margin_max": 16.67,
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 100,
          "purchase_price": 2500.0,
          "sale_min": 2800.0,
          "sale_max": 3000.0
        },
        {
          "name": "Пруток латунный",
          "purchase_total": 45000.0,
          "revenue_min": 55000.0,
          "revenue_max": 65000.0,
          "profit_min": 10000.0,
          "profit_max": 20000.0,
          "margin_min": 18.18,
          "margin_max": 30.77,
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 50,
          "purchase_price": 900.0,
          "sale_min": 1100.0,
          "sale_max": 1300.0
        },
        {
          "name": "Лист медный",
          "purchase_total": 240000.0,
          "revenue_min": 280000.0,
          "revenue_max": 320000.0,
          "profit_min": 40000.0,
          "profit_max": 80000.0,
          "margin_min": 14.29,
          "margin_max": 25.0,
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 200,
          "purchase_price": 1200.0,
          "sale_min": 1400.0,
          "sale_max": 1600.0
        }
      ]
    }
  ]
}
```

## C03 Шесть строк в Excel

Фактический ответ HTTP 200 за 20 мс.

```json
{
  "offers_count": 2,
  "recommended_offers": [
    "КП №2"
  ],
  "reason": "Наибольшая минимальная прибыль с учётом рентабельности продаж",
  "ranking": [
    {
      "name": "КП №2",
      "purchase_total": 522500.0,
      "revenue_min": 615000.0,
      "revenue_max": 685000.0,
      "profit_min": 92500.0,
      "profit_max": 162500.0,
      "margin_min": 15.04,
      "margin_max": 23.72,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_total": 235000.0,
          "revenue_min": 280000.0,
          "revenue_max": 300000.0,
          "profit_min": 45000.0,
          "profit_max": 65000.0,
          "margin_min": 16.07,
          "margin_max": 21.67,
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 100,
          "purchase_price": 2350.0,
          "sale_min": 2800.0,
          "sale_max": 3000.0
        },
        {
          "name": "Пруток латунный",
          "purchase_total": 57500.0,
          "revenue_min": 55000.0,
          "revenue_max": 65000.0,
          "profit_min": -2500.0,
          "profit_max": 7500.0,
          "margin_min": -4.55,
          "margin_max": 11.54,
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0,
          "risk": "Возможен убыток",
          "quantity": 50,
          "purchase_price": 1150.0,
          "sale_min": 1100.0,
          "sale_max": 1300.0
        },
        {
          "name": "Лист медный",
          "purchase_total": 230000.0,
          "revenue_min": 280000.0,
          "revenue_max": 320000.0,
          "profit_min": 50000.0,
          "profit_max": 90000.0,
          "margin_min": 17.86,
          "margin_max": 28.12,
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 200,
          "purchase_price": 1150.0,
          "sale_min": 1400.0,
          "sale_max": 1600.0
        }
      ]
    },
    {
      "name": "КП №1",
      "purchase_total": 535000.0,
      "revenue_min": 615000.0,
      "revenue_max": 685000.0,
      "profit_min": 80000.0,
      "profit_max": 150000.0,
      "margin_min": 13.01,
      "margin_max": 21.9,
      "risk": "Убыток не прогнозируется",
      "items": [
        {
          "name": "Баббит Б83",
          "purchase_total": 250000.0,
          "revenue_min": 280000.0,
          "revenue_max": 300000.0,
          "profit_min": 30000.0,
          "profit_max": 50000.0,
          "margin_min": 10.71,
          "margin_max": 16.67,
          "sale_min_with_vat": 3416.0,
          "sale_max_with_vat": 3660.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 100,
          "purchase_price": 2500.0,
          "sale_min": 2800.0,
          "sale_max": 3000.0
        },
        {
          "name": "Пруток латунный",
          "purchase_total": 45000.0,
          "revenue_min": 55000.0,
          "revenue_max": 65000.0,
          "profit_min": 10000.0,
          "profit_max": 20000.0,
          "margin_min": 18.18,
          "margin_max": 30.77,
          "sale_min_with_vat": 1342.0,
          "sale_max_with_vat": 1586.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 50,
          "purchase_price": 900.0,
          "sale_min": 1100.0,
          "sale_max": 1300.0
        },
        {
          "name": "Лист медный",
          "purchase_total": 240000.0,
          "revenue_min": 280000.0,
          "revenue_max": 320000.0,
          "profit_min": 40000.0,
          "profit_max": 80000.0,
          "margin_min": 14.29,
          "margin_max": 25.0,
          "sale_min_with_vat": 1708.0,
          "sale_max_with_vat": 1952.0,
          "risk": "Убыток не прогнозируется",
          "quantity": 200,
          "purchase_price": 1200.0,
          "sale_min": 1400.0,
          "sale_max": 1600.0
        }
      ]
    }
  ]
}
```

## C04 Нулевое количество во второй позиции

Фактический ответ HTTP 422 за 2 мс.

```json
{
  "detail": "Проверьте поле items.1.quantity"
}
```
