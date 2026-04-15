from __future__ import annotations

from fastapi import APIRouter

from app.dependencies import CurrentUser, DBSession
from app.schemas.contact import (
    ContactCreate,
    ContactResponse,
    ContactUpdate,
    JobContactCreate,
    OutreachStatusUpdate,
)
from app.services import contact_service

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=list[ContactResponse])
async def list_contacts(current_user: CurrentUser, db: DBSession) -> list[ContactResponse]:
    contacts = await contact_service.list_contacts(current_user, db)
    return [ContactResponse.model_validate(c) for c in contacts]


@router.post("", response_model=ContactResponse, status_code=201)
async def create_contact(body: ContactCreate, current_user: CurrentUser, db: DBSession) -> ContactResponse:
    contact = await contact_service.create_contact(body, current_user, db)
    return ContactResponse.model_validate(contact)


@router.get("/{contact_id}", response_model=ContactResponse)
async def get_contact(contact_id: str, current_user: CurrentUser, db: DBSession) -> ContactResponse:
    contact = await contact_service.get_contact(contact_id, current_user, db)
    return ContactResponse.model_validate(contact)


@router.patch("/{contact_id}", response_model=ContactResponse)
async def update_contact(contact_id: str, body: ContactUpdate, current_user: CurrentUser, db: DBSession) -> ContactResponse:
    contact = await contact_service.update_contact(contact_id, body, current_user, db)
    return ContactResponse.model_validate(contact)


@router.delete("/{contact_id}", status_code=204)
async def delete_contact(contact_id: str, current_user: CurrentUser, db: DBSession) -> None:
    await contact_service.delete_contact(contact_id, current_user, db)


@router.patch("/{contact_id}/outreach-status", response_model=ContactResponse)
async def update_outreach_status(
    contact_id: str, body: OutreachStatusUpdate, current_user: CurrentUser, db: DBSession
) -> ContactResponse:
    contact = await contact_service.update_outreach_status(contact_id, body, current_user, db)
    return ContactResponse.model_validate(contact)
