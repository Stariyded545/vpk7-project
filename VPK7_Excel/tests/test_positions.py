"""Проверка состава, финансовых итогов и совместимости с прежними запросами."""
from decimal import Decimal
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from openpyxl import Workbook

import decision_service
import main
from examples import BASKET, METALS, SINGLE, CALC_ANSWER, COMPARE_ANSWER
from excel_reader import ITEM_HEADERS

ROOT = Path(__file__).resolve().parents[1]
api = TestClient(main.app)
calc = TestClient(decision_service.app)


def make_excel(rows):
    book = Workbook()
    book.active.append(ITEM_HEADERS)
    for row in rows:
        book.active.append(row)
    data = BytesIO()
    book.save(data)
    return data.getvalue()


class PositionTest(unittest.TestCase):
    def setUp(self):
        # Оба настоящих приложения исполняются в тестовом процессе без сетевого порта.
        def forward(url, json, **_):
            return calc.post(url.removeprefix(main.DECISION_SERVICE_URL), json=json)
        relay = patch("main.httpx.post", side_effect=forward)
        relay.start()
        self.addCleanup(relay.stop)

    def upload(self, content, suffix=""):
        return api.post("/api/upload" + suffix, files={"file": ("sample.xlsx", content)})

    def test_unique_proposal_names(self):
        same = dict(METALS, name=" КП №1 ")
        result = api.post("/api/compare", json={"offers": [METALS, same]})
        self.assertEqual(result.status_code, 400)
        self.assertIn("название", result.json()["detail"])

    def test_sums_and_margin(self):
        doc = api.post("/api/calculate", json=METALS).json()
        self.assertEqual(len(doc["items"]), 3)
        self.assertEqual(doc["purchase_total"], 535000)
        self.assertEqual((doc["profit_min"], doc["profit_max"]), (80000, 150000))
        for key in ["purchase_total", "revenue_min", "revenue_max", "profit_min", "profit_max"]:
            self.assertEqual(doc[key], sum(line[key] for line in doc["items"]))
        self.assertEqual(doc["margin_min"], 13.01)
        self.assertEqual(doc["margin_max"], 21.90)

    def test_negative_line_inside_profitable_offer(self):
        result = api.post("/api/compare", json=BASKET).json()
        best = result["ranking"][0]
        self.assertEqual(result["recommended_offers"], ["КП №2"])
        self.assertEqual(best["profit_min"], 92500)
        self.assertEqual(best["items"][1]["profit_min"], -2500)
        self.assertEqual(best["items"][1]["risk"], "Возможен убыток")
        self.assertEqual(best["risk"], "Убыток не прогнозируется")

    def test_unprofitable_and_tie(self):
        for price, names in [(5000, []), (0, ["А", "Б"])]:
            data = {"offers": [dict(name=n, items=[dict(SINGLE, purchase_price=price)]) for n in ["А", "Б"]]}
            self.assertEqual(api.post("/api/compare", json=data).json()["recommended_offers"], names)

    def test_zero_and_fraction(self):
        product = dict(SINGLE, purchase_price="0.11", sale_min=0, sale_max="0.33", quantity=3)
        result = api.post("/api/calculate", json=dict(name="Тест", items=[product, product])).json()
        self.assertIsNone(result["margin_min"])
        self.assertEqual(result["profit_max"], 1.32)
        self.assertEqual(result["profit_min"], -0.66)
        self.assertEqual(result["items"][0]["sale_max_with_vat"], 0.4)

    def test_invalid_row(self):
        for field in [dict(quantity=0), dict(name="  "), dict(sale_min=-1), dict(purchase_price=1.333)]:
            data = dict(name="Тест", items=[SINGLE, dict(SINGLE, **field)])
            response = api.post("/api/calculate", json=data)
            self.assertEqual(response.status_code, 422)
            self.assertIn("items.1.", response.json()["detail"])
        response = api.post("/api/calculate", json=dict(name="Тест", items=[SINGLE, dict(SINGLE, sale_min=1700)]))
        self.assertEqual(response.status_code, 400)
        self.assertIn("позиция 2", response.json()["detail"])

    def test_empty_and_limit(self):
        for count in (0, 101):
            r = api.post("/api/calculate", json=dict(name="КП", items=[SINGLE]*count))
            self.assertEqual(r.status_code, 422)
        self.assertEqual(api.post("/api/calculate", json=dict(name="КП", items=[SINGLE]*100)).status_code, 200)

    def test_old_formats(self):
        self.assertEqual(api.post("/api/calculate", json=SINGLE).json(), CALC_ANSWER)
        content = (ROOT / "test_offers.xlsx").read_bytes()
        self.assertEqual(self.upload(content).json(), COMPARE_ANSWER)
        rich = self.upload(content, "?with_items=true").json()
        self.assertEqual(rich["ranking"][0]["items"][0]["quantity"], 2)

    def test_excel_equals_manual(self):
        manual = api.post("/api/compare", json=BASKET).json()
        self.assertEqual(self.upload((ROOT / "offers_items.xlsx").read_bytes()).json(), manual)

    def test_one_excel_and_grouping(self):
        a = ["А", "Баббит", 100, 150, 200, 3]
        b = ["Б", "Пруток", 100, 200, 300, 1]
        one = self.upload(make_excel([a, [], a])).json()
        self.assertEqual(one["profit_min"], 300)
        self.assertEqual(len(one["items"]), 2)
        mixed = self.upload(make_excel([a, b, a])).json()
        self.assertEqual(mixed["offers_count"], 2)
        self.assertEqual(mixed["ranking"][0], one)

    def test_excel_error(self):
        for row in [["", "A", 1, 2, 3, 5], ["КП", " ", 1, 2, 3, 5], ["КП", "A", 1, 7, 3, 5]]:
            r = self.upload(make_excel([row]))
            self.assertEqual(r.status_code, 400)
            self.assertIn("строке 2", r.json()["detail"])

    def test_fx_each_line(self):
        offers = [dict(METALS, currency="RUB"), dict(METALS, name="Другое", currency="USD")]
        with patch("currency.post_rates", return_value=("2025-01-15", {"RUB": 1, "USD": Decimal("2.01")})) as bank:
            r = api.post("/api/compare-currency", json={"offers":offers,"on_date":"2025-01-15"})
            bank.assert_called_once()
            self.assertEqual(r.status_code, 200)
            result = r.json()["ranking"][0]
            self.assertEqual(result["items"][1]["purchase_price"], 1809)
            self.assertEqual(result["currency"], "USD")
            self.assertEqual(result["profit_min"], 160800)


if __name__ == "__main__":
    unittest.main()
