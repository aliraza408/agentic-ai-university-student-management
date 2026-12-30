"""Submitting, viewing and deciding requests."""

from dataclasses import asdict
from typing import Literal

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.request import (AttendanceCorrectionIn, DecisionIn, FeeInstallmentIn,
                                 PrerequisiteExceptionIn, RequestOut)
from app.services import approval_service, request_service

router = APIRouter(prefix="/requests", tags=["requests"])


@router.post("/attendance-correction", response_model=RequestOut, status_code=201)
def attendance_correction(body: AttendanceCorrectionIn, user: AuthUser, db: DbSession):
    view = request_service.submit(
        db, user, "attendance_correction", body.reason, course_code=body.course_code, day=body.date,
        requested_status=body.requested_status)
    approval_service.open_review(db, user, view.id)
    return asdict(view)


@router.post("/fee-installment", response_model=RequestOut, status_code=201)
def fee_installment(body: FeeInstallmentIn, user: AuthUser, db: DbSession):
    schedule = [(part.amount, part.due_date) for part in body.installments or []]
    return asdict(request_service.submit(
        db, user, "fee_installment", body.reason, voucher_number=body.voucher_number, count=body.count,
        installments=schedule or None))


@router.post("/prerequisite-exception", response_model=RequestOut, status_code=201)
def prerequisite_exception(body: PrerequisiteExceptionIn, user: AuthUser, db: DbSession):
    return asdict(request_service.submit(
        db, user, "prerequisite_exception", body.reason, course_code=body.course_code))


@router.get("", response_model=list[RequestOut])
def requests(user: AuthUser, db: DbSession, status: Literal["pending", "approved", "rejected"] | None = None):
    return [asdict(row) for row in request_service.list_requests(db, user, status)]


@router.get("/{request_id}", response_model=RequestOut)
def request(request_id: int, user: AuthUser, db: DbSession):
    return asdict(request_service.get_request(db, user, request_id))


@router.post("/{request_id}/decision", response_model=RequestOut)
def decision(request_id: int, body: DecisionIn, user: AuthUser, db: DbSession):
    return asdict(approval_service.decide(db, user, request_id, body.decision, body.comments))
