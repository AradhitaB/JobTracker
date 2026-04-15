from __future__ import annotations

from fastapi import APIRouter

from app.dependencies import CurrentUser, DBSession
from app.schemas.company import CompanyCreate, CompanyResponse, CompanyUpdate
from app.services import company_service

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("", response_model=list[CompanyResponse])
async def list_companies(_: CurrentUser, db: DBSession) -> list[CompanyResponse]:
    companies = await company_service.list_companies(db)
    return [CompanyResponse.model_validate(c) for c in companies]


@router.post("", response_model=CompanyResponse, status_code=201)
async def create_company(body: CompanyCreate, _: CurrentUser, db: DBSession) -> CompanyResponse:
    company = await company_service.create_company(body, db)
    return CompanyResponse.model_validate(company)


@router.get("/{company_id}", response_model=CompanyResponse)
async def get_company(company_id: str, _: CurrentUser, db: DBSession) -> CompanyResponse:
    company = await company_service.get_company(company_id, db)
    return CompanyResponse.model_validate(company)


@router.patch("/{company_id}", response_model=CompanyResponse)
async def update_company(company_id: str, body: CompanyUpdate, _: CurrentUser, db: DBSession) -> CompanyResponse:
    company = await company_service.update_company(company_id, body, db)
    return CompanyResponse.model_validate(company)
