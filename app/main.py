import logging
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request, Response
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from importlib.resources import files

from app.api import auth, chat
from app.database import ROOT, engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("knigobot")
STATIC = ROOT / "app" / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title="Книжный стол", version="1.1", description="Справочная учебной библиотеки.",
              docs_url=None, redoc_url=None, lifespan=lifespan)
app.include_router(auth.router)
app.include_router(chat.router)
app.mount("/assets", StaticFiles(directory=STATIC), name="assets")
app.mount("/swagger", StaticFiles(directory=str(files("swagger_ui").joinpath("static"))), name="swagger")


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Не возвращаем введённый пароль или текст сообщения в описании ошибки.
    details = [
        {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": details})


@app.middleware("http")
async def log_request(request: Request, call_next) -> Response:
    start = perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("Ошибка обработки %s %s", request.method, request.url.path)
        raise
    level = logging.WARNING if response.status_code >= 400 else logging.INFO
    log.log(level, "%s %s %d %.0f мс", request.method, request.url.path, response.status_code,
            (perf_counter() - start) * 1000)
    return response


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/docs", include_in_schema=False)
async def docs() -> Response:
    return get_swagger_ui_html(openapi_url="/openapi.json", title="Книжный стол · API",
                               swagger_js_url="/swagger/swagger-ui-bundle.js",
                               swagger_css_url="/swagger/swagger-ui.css",
                               swagger_favicon_url="/assets/book.svg")
