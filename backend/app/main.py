"""FastAPI application. Run from backend/:  uvicorn app.main:app --reload"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.routes import academic, agents, attendance, auth, fees, knowledge, students, users
from app.core.exceptions import AppError

app = FastAPI(title="University Student Management API")

for module in (auth, users, students, academic, attendance, fees, knowledge, agents):
    app.include_router(module.router)


@app.exception_handler(AppError)
def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None
    return JSONResponse({"detail": error.message}, status_code=error.status_code, headers=headers)


@app.get("/health")
def health():
    return {"status": "ok"}
