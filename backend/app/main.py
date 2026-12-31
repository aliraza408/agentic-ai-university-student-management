"""FastAPI application. Run from backend/:  uvicorn app.main:app --reload"""

import logging
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.agents.checkpointer import setup_checkpointer
from app.api.routes import academic, agents, attendance, auth, chat, dashboard, fees, knowledge, reference, requests, students, users
from app.core.exceptions import AppError

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        setup_checkpointer()
    except psycopg.OperationalError:
        logging.getLogger(__name__).warning("The database is not reachable, so confirmations are not set up")
    yield


app = FastAPI(title="University Student Management API", lifespan=lifespan)

for module in (auth, users, students, academic, attendance, fees, knowledge, agents, requests, chat, reference, dashboard):
    app.include_router(module.router)


@app.exception_handler(AppError)
def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None
    return JSONResponse({"detail": error.message}, status_code=error.status_code, headers=headers)


@app.get("/health")
def health():
    return {"status": "ok"}
