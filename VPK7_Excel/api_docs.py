"""Настройка Swagger UI и единый формат ошибок обоих API."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from models import Error

BAD_RANGE = "Минимальная цена выше максимальной"
OFFLINE = "Микросервис принятия решений недоступен"
BAD_REPLY = "Некорректный ответ микросервиса"
NO_CBR = "Банк России недоступен. Повторите запрос позже или сравните КП в рублях"
BAD_CBR = "Банк России вернул некорректный ответ"
BAD_FILE = "Необходимо загрузить файл формата .xlsx"
LIMIT = "Файл превышает лимит размера или числа записей"
INVALID = "Проверьте поле quantity"


def responses(answer, errors=None, success="Успешная обработка запроса"):
    """Реальные примеры JSON, видимые в разделе Responses каждого метода."""
    def sample(data):
        return {"application/json": {"example": data}}

    result = {200: {"description": success, "content": sample(answer)}}
    for status, (description, example) in (errors or {}).items():
        result[status] = {"description": description, "model": Error,
                          "content": sample({"detail": example})}
    return result


DATA_ERRORS = {400: ("Недопустимый диапазон цен", BAD_RANGE),
               422: ("Неверные поля или структура тела запроса", INVALID)}
SERVER_ERRORS = {502: ("Ошибочный ответ расчётного сервиса", BAD_REPLY),
                 503: ("Нет связи с расчётным сервисом", OFFLINE)}
CBR_ERRORS = {400: ("Проверьте дату и параметры сравнения", "Дата не должна быть в будущем"),
              422: ("Неверный формат даты или полей", "Проверьте поле on_date"),
              502: ("Неожиданный ответ одного из сервисов", BAD_CBR),
              503: ("Ошибка соединения или истекло время ожидания", NO_CBR)}


def create_api(title, description, tags):
    app = FastAPI(title=title, description=description, version="2.2.0",
                  openapi_tags=[{"name": name, "description": text} for name, text in tags],
                  docs_url=None, redoc_url=None)
    # Отдаём ресурсы с того же сервера. Для работы /docs не нужен внешний CDN.
    app.mount("/swagger", StaticFiles(directory=Path(__file__).parent / "swagger"), name="swagger")

    @app.get("/docs", include_in_schema=False)
    def swagger_ui():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url, title=title + " — Swagger UI",
            swagger_js_url="/swagger/swagger-ui-bundle.js",
            swagger_css_url="/swagger/swagger-ui.css",
            swagger_favicon_url="/swagger/favicon-32x32.png",
            swagger_ui_parameters={"displayRequestDuration": True, "filter": True,
                                   "defaultModelsExpandDepth": 1, "validatorUrl": None,
                                   "defaultModelRendering": "example", "syntaxHighlight": False},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # В ответе показываем путь к полю без имён вариантов схемы OpenAPI.
        errors = exc.errors()
        issue = errors[0]
        for err in errors:
            if "items" in err["loc"] and err["type"] not in ("extra_forbidden",) and (
                    err["loc"][-1] != "items" or err["type"] != "missing"):
                issue = err
                break
        skip = {"body", "query", "OfferInput", "Document", "CurrencyOffer", "CurrencyDocument"}
        field = ".".join(str(key) for key in issue["loc"] if key not in skip)
        message = "Проверьте поле " + field if field else "Проверьте тело запроса"
        if issue["type"] == "json_invalid":
            message = "Некорректный JSON"
        if field == "offers" and issue["type"] in ("too_short", "too_long"):
            message = "Для сравнения нужно от 2 до 100 КП"
        return JSONResponse(status_code=422, content={"detail": message})

    return app
