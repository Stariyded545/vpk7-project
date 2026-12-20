"""Локальные тесты. Запуск из корня проекта: python -m unittest -v"""
from pathlib import Path
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

import decision_service
import main
import currency
from datetime import date
from examples import CALC_ANSWER, COMPARE, FOREX, SINGLE, FOREX_BODY

ROOT = Path(__file__).resolve().parents[1]
api = TestClient(main.app)
calc = TestClient(decision_service.app)


class ApiTest(unittest.TestCase):
    def test_swagger(self):
        for client, count in [(api, 7), (calc, 4)]:
            self.assertIn("SwaggerUIBundle", client.get("/docs").text)
            self.assertEqual(client.get("/swagger/swagger-ui.css").status_code, 200)
            spec = client.get("/openapi.json").json()
            self.assertEqual(len(spec["paths"]), count)
            for route in spec["paths"].values():
                for details in route.values():
                    self.assertIn("example", details["responses"]["200"]["content"]["application/json"])

    def test_calculation(self):
        self.assertEqual(calc.post("/api/calculate", json=SINGLE).json(), CALC_ANSWER)

    def test_zero(self):
        r = calc.post("/api/calculate", json=dict(SINGLE, sale_min=0))
        self.assertIsNone(r.json()["margin_min"])

    def test_equal_profit(self):
        a = dict(SINGLE, name="А", purchase_price=100, sale_min=300)
        b = dict(SINGLE, name="Б")
        self.assertEqual(calc.post("/api/compare", json={"offers": [b, a]}).json()["recommended_offers"], ["А"])

    def test_undefined_margin(self):
        a = dict(SINGLE, name="А", purchase_price=0, sale_min=0)
        b = dict(SINGLE, name="Б", sale_min=1000)
        self.assertEqual(calc.post("/api/compare", json={"offers": [a, b]}).json()["recommended_offers"], ["Б"])

    def test_bounds(self):
        for fields in [dict(quantity=0), dict(name="  "), dict(quantity=True),
                       dict(purchase_price=-1), dict(sale_min=0.123), dict(extra=1)]:
            self.assertEqual(api.post("/api/calculate", json=dict(SINGLE, **fields)).status_code, 422)
        self.assertEqual(api.post("/api/upload").status_code, 422)

    def test_excel_errors(self):
        for name, content, status in [("test.xlsx", b"bad", 400), ("test.xlsx", b"x" * 2100000, 413),
                                      ("bad.xlsx", (ROOT / "tests/bad_headers.xlsx").read_bytes(), 400)]:
            self.assertEqual(api.post("/api/upload", files={"file": (name, content)}).status_code, status)

    def test_decision_offline(self):
        with patch("main.httpx.post", side_effect=httpx.ConnectError("test")):
            self.assertEqual(api.post("/api/compare", json=COMPARE).status_code, 503)

    def test_bad_decision_reply(self):
        with patch("main.httpx.post", return_value=httpx.Response(200, json={})):
            self.assertEqual(api.post("/api/compare", json=COMPARE).status_code, 502)

    def test_cbr_offline(self):
        with patch("currency.httpx.request", side_effect=httpx.ReadTimeout("test")):
            self.assertEqual(api.post("/api/compare-currency", json=FOREX).status_code, 503)
            self.assertEqual(api.get("/api/rates").status_code, 503)
            self.assertEqual(api.get("/").status_code, 200)

    def test_bad_reply(self):
        for xml in ["<bad", "<ValCurs/>", "<ValCurs Date='15.01.2025'/>"]:
            with patch("currency.httpx.request", return_value=httpx.Response(200, text=xml)):
                self.assertEqual(api.get("/api/rates?on_date=2025-01-15").status_code, 502)

    def test_nominal(self):
        parts = ["<ValCurs Date='15.01.2025'>"]
        for code in currency.CODES:
            parts.append(f"<Valute><CharCode>{code}</CharCode><Value>19,5713</Value><Nominal>100</Nominal></Valute>")
        root = currency.fromstring("".join(parts) + "</ValCurs>")
        actual, rates = currency.parse_rates(root, False, date(2025, 1, 15))
        self.assertEqual(str(rates["KZT"]), "0.195713")

    def test_rub_does_not_call_bank(self):
        body = FOREX_BODY.openapi_examples["rub"]["value"]
        with patch("currency.post_rates") as bank, patch("main.compare", side_effect=lambda data:
                main.CompareResult.model_validate(calc.post("/api/compare", json=data.model_dump(mode="json")).json())):
            answer = api.post("/api/compare-currency", json=body)
            self.assertEqual(answer.status_code, 200)
            self.assertIsNone(answer.json()["rate_date"])
            bank.assert_not_called()

    def test_duplicates(self):
        body = dict(FOREX, offers=[FOREX["offers"][0]] * 2)
        self.assertEqual(api.post("/api/compare-currency", json=body).status_code, 400)

    def test_cors(self):
        headers = {"Origin": "http://127.0.0.1:5500", "Access-Control-Request-Method": "POST"}
        self.assertEqual(api.options("/api/compare", headers=headers).status_code, 200)
        headers["Origin"] = "https://not-allowed.example"
        self.assertEqual(api.options("/api/compare", headers=headers).status_code, 400)


if __name__ == "__main__":
    unittest.main()
