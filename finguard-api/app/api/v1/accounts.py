"""
Account management router — /api/v1/accounts/*

Endpoints:
  GET    /              list accounts for current user
  POST   /              create account (manual)
  POST   /link          link via Plaid / Open Banking external ID
  GET    /{id}          account detail
  DELETE /{id}          unlink / delete account
  GET    /{id}/risk-profile  risk score + history + alert counts
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, status
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Depends

from app.core.dependencies import CurrentUser
from app.db.base import get_db
from app.schemas.account import (
    AccountCreate,
    AccountLinkRequest,
    AccountResponse,
    AccountRiskProfile,
)
from app.services.account_service import AccountService

router = APIRouter(prefix="/accounts", tags=["Accounts"])

DB = Annotated[AsyncSession, Depends(get_db)]


@router.get(
    "",
    response_model=list[AccountResponse],
    summary="List accounts for the current user",
)
async def list_accounts(
    current_user: CurrentUser,
    db: DB,
) -> list[AccountResponse]:
    return await AccountService(db).list_accounts(current_user)


@router.post(
    "",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new account (manual entry)",
)
async def create_account(
    payload: AccountCreate,
    current_user: CurrentUser,
    db: DB,
) -> AccountResponse:
    return await AccountService(db).create(payload, current_user)


@router.post(
    "/link",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Link an account via Plaid / Open Banking external ID",
)
async def link_account(
    payload: AccountLinkRequest,
    current_user: CurrentUser,
    db: DB,
) -> AccountResponse:
    return await AccountService(db).link(payload, current_user)


@router.get(
    "/{account_id}",
    response_model=AccountResponse,
    summary="Get a single account by ID",
)
async def get_account(
    account_id: UUID,
    current_user: CurrentUser,
    db: DB,
) -> AccountResponse:
    svc = AccountService(db)
    account = await svc._get_account_or_403(account_id, current_user)
    return AccountResponse.model_validate(account)


@router.delete(
    "/{account_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete / unlink an account",
)
async def delete_account(
    account_id: UUID,
    current_user: CurrentUser,
    db: DB,
) -> None:
    await AccountService(db).delete(account_id, current_user)


@router.get(
    "/{account_id}/risk-profile",
    response_model=AccountRiskProfile,
    summary="Get risk score, history, and alert summary for an account",
)
async def get_risk_profile(
    account_id: UUID,
    current_user: CurrentUser,
    db: DB,
) -> AccountRiskProfile:
    return await AccountService(db).get_risk_profile(account_id, current_user)
