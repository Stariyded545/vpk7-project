"""Проверка нового импорта, финансовых итогов и совместимости форматов."""
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import httpx
from openpyxl import Workbook

import decision_service
import main
from quote_excel import ITEM_COLUMNS, POSITIONS, TERMS, TERMS_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
HAS_DATE = "/api/analyze-excel?on_date=2025-01-15"
api = TestClient(main.app)
calc = TestClient(decision_service.app)


def workbook(rows, conditions=()):
    book = Workbook()
    sheet = book.active
    sheet.title = POSITIONS
    sheet.append(list(ITEM_COLUMNS.values()))
    for row in rows:
        sheet.append(row)
    if conditions:
        terms = book.create_sheet(TERMS)
        terms.append(list(TERMS_COLUMNS.values()))
        for row in conditions:
            terms.append(row)
    file = BytesIO()
    book.save(file)
    return file.getvalue()


class ExcelAnalysisTest(unittest.TestCase):
    def setUp(self):
        def forward(url, json, **_):
            return calc.post(url.removeprefix(main.DECISION_SERVICE_URL), json=json)
        relay = patch("main.httpx.post", side_effect=forward)
        relay.start()
        self.addCleanup(relay.stop)

    def analyze(self, content, filename="test.xlsx"):
        return api.post(HAS_DATE, files={"file": (filename, content)})

    def test_interleaved_positions_and_conditions(self):
        data = workbook([
            ["Первое", "Баббит", 2.5, 800, "rub", 1200],
            ["Второе", "Пруток", 3, 500, "RUB", 500],
            ["Первое", "Лист", 1, 200, "RUB", 400],
        ], [["Первое", "ООО Пример", 10, 100, 25]])
        with patch("currency.post_rates") as bank:
            result = self.analyze(data)
        bank.assert_not_called()
        self.assertEqual(result.status_code, 200)
        batch = result.json()
        self.assertEqual(batch["basis"], "fixed")
        self.assertEqual(batch["source"], "Только RUB")
        self.assertIsNone(batch["rate_date"])
        q, second = batch["quotes"]
        self.assertEqual(q["customer"], "ООО Пример")
        self.assertEqual(q["cost"], 2300)
        self.assertEqual(q["sale_total"], 3400)
        self.assertEqual(q["discount_amount"], 340)
        self.assertEqual(q["revenue"], 3060)
        self.assertEqual(q["profit"], 760)
        self.assertEqual(q["margin"], 24.84)
        self.assertFalse(q["target_met"])
        self.assertEqual(q["max_discount"], 9.8)
        self.assertEqual(q["items"][0]["purchase_total"], 2000)
        self.assertEqual(q["items"][0]["sale_total"], 3000)
        self.assertEqual(q["items"][0]["gross_profit"], 1000)
        self.assertEqual(q["scenarios"][-1]["profit"], 760)
        self.assertEqual(second["status"], "Безубыточное")

    def test_currency_scenarios(self):
        data = workbook([["Первое", "Оборудование", 10, 100, "USD", 10000]],
                        [["Первое", "", 5, 5000, 15]])
        with patch("currency.post_rates", return_value=(date(2025, 1, 15),
                   {"RUB": 1, "USD": Decimal("80")})) as bank:
            result = self.analyze(data)
        bank.assert_called_once_with(date(2025, 1, 15))
        self.assertEqual(result.status_code, 200)
        batch = result.json()
        self.assertEqual(batch["source"], "Банк России")
        q = batch["quotes"][0]
        self.assertEqual(q["cost"], 85000)
        self.assertEqual(q["revenue"], 95000)
        self.assertEqual(q["profit"], 10000)
        self.assertEqual(q["margin"], 10.53)
        self.assertEqual(q["currency_limit"], 12.5)
        self.assertEqual(q["currency_risk"], "Средний")
        self.assertEqual([s["profit"] for s in q["scenarios"]], [6000, 2000, -6000])

    def test_zero_revenue(self):
        q = self.analyze(workbook([["КП", "Товар", 1, 100, "RUB", 0]])).json()["quotes"][0]
        self.assertEqual(q["profit"], -100)
        self.assertIsNone(q["margin"])
        self.assertIsNone(q["max_discount"])

    def test_legacy_is_conservative(self):
        result = self.analyze((ROOT / "offers_items.xlsx").read_bytes())
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["basis"], "minimum")
        quote = result.json()["quotes"][0]
        self.assertEqual(quote["profit"], 80000)
        self.assertEqual(quote["items"][0]["sale_max"], 3000)
        self.assertEqual(quote["items"][0]["sale_price"], 2800)

    def test_template_works_and_currency_date_matches(self):
        template = ROOT / "kp_template.xlsx"
        self.assertEqual(template.read_bytes(), (ROOT / "frontend" / template.name).read_bytes())
        mocked = {"RUB": 1, "USD": Decimal("103.438"), "CNY": Decimal("13.9486")}
        with patch("currency.post_rates", return_value=(date(2025, 1, 15), mocked)):
            result = self.analyze(template.read_bytes())
        self.assertEqual(result.status_code, 200)
        quotes = result.json()["quotes"]
        self.assertEqual(len(quotes), 3)
        self.assertTrue(all(len(q["items"]) == 3 for q in quotes))
        self.assertGreater(quotes[0]["profit"], quotes[1]["profit"])
        self.assertLess(quotes[2]["profit"], 0)
        self.assertLess(quotes[1]["scenarios"][-1]["profit"], 0)

    def test_invalid_position_reports_sheet_and_column(self):
        invalid = workbook([["КП", "Товар", 0, 100, "RUB", 100]])
        result = self.analyze(invalid)
        self.assertEqual(result.status_code, 400)
        self.assertIn("строка 2", result.json()["detail"])
        self.assertIn("Количество", result.json()["detail"])

    def test_duplicate_conditions_rejected(self):
        row = ["КП", "", 10, 0, 15]
        result = self.analyze(workbook([["КП", "Товар", 1, 100, "RUB", 110]], [row, row]))
        self.assertEqual(result.status_code, 400)
        self.assertIn("уже заданы", result.json()["detail"])

    def test_cbr_unavailable(self):
        data = workbook([["КП", "Товар", 1, 100, "USD", 110]])
        with patch("currency.httpx.request", side_effect=httpx.ReadTimeout("test")):
            result = self.analyze(data)
        self.assertEqual(result.status_code, 503)
        self.assertIn("Банк России", result.json()["detail"])

    def test_wrong_extension(self):
        response = self.analyze(b"text", "data.txt")
        self.assertEqual(response.status_code, 400)
        self.assertIn(".xlsx", response.json()["detail"])
