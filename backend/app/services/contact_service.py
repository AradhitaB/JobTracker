from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.contact import Contact, JobContact
from app.models.user import User
from app.schemas.contact import ContactCreate, ContactUpdate, JobContactCreate, OutreachStatusUpdate


async def _get_user_id(email: str, db: AsyncSession) -> str:
    result = await db.execute(select(User.id).where(User.email == email))
    uid = result.scalar_one_or_none()
    if uid is None:
        raise NotFoundError("User")
    return uid


async def list_contacts(user_email: str, db: AsyncSession) -> list[Contact]:
    user_id = await _get_user_id(user_email, db)
    result = await db.execute(select(Contact).where(Contact.user_id == user_id).order_by(Contact.name))
    return list(result.scalars().all())


async def get_contact(contact_id: str, user_email: str, db: AsyncSession) -> Contact:
    user_id = await _get_user_id(user_email, db)
    result = await db.execute(select(Contact).where(Contact.id == contact_id))
    contact = result.scalar_one_or_none()
    if contact is None:
        raise NotFoundError("Contact")
    if contact.user_id != user_id:
        raise ForbiddenError()
    return contact


async def create_contact(data: ContactCreate, user_email: str, db: AsyncSession) -> Contact:
    user_id = await _get_user_id(user_email, db)
    contact = Contact(user_id=user_id, **data.model_dump())
    db.add(contact)
    await db.commit()
    await db.refresh(contact)
    return contact


async def update_contact(contact_id: str, data: ContactUpdate, user_email: str, db: AsyncSession) -> Contact:
    contact = await get_contact(contact_id, user_email, db)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(contact, key, value)
    await db.commit()
    await db.refresh(contact)
    return contact


async def delete_contact(contact_id: str, user_email: str, db: AsyncSession) -> None:
    contact = await get_contact(contact_id, user_email, db)
    await db.delete(contact)
    await db.commit()


async def update_outreach_status(
    contact_id: str, data: OutreachStatusUpdate, user_email: str, db: AsyncSession
) -> Contact:
    contact = await get_contact(contact_id, user_email, db)
    contact.outreach_status = data.outreach_status
    await db.commit()
    await db.refresh(contact)
    return contact


async def link_contact_to_job(job_id: str, data: JobContactCreate, db: AsyncSession) -> None:
    existing = await db.execute(
        select(JobContact).where(JobContact.job_id == job_id, JobContact.contact_id == data.contact_id)
    )
    if existing.scalar_one_or_none() is None:
        jc = JobContact(job_id=job_id, contact_id=data.contact_id, role=data.role)
        db.add(jc)
        await db.commit()


async def unlink_contact_from_job(job_id: str, contact_id: str, db: AsyncSession) -> None:
    result = await db.execute(
        select(JobContact).where(JobContact.job_id == job_id, JobContact.contact_id == contact_id)
    )
    jc = result.scalar_one_or_none()
    if jc:
        await db.delete(jc)
        await db.commit()
