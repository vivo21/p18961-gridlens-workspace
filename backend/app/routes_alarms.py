"""Alarm list, detail and acknowledgement endpoints (baseline implementation)."""
from __future__ import annotations

import math
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from .models import Alarm, Device, Site
from .timeutil import utc_now_iso

router = APIRouter()

Status = Literal["open", "acked", "resolved"]
Severity = Literal["critical", "warning", "info"]


class AckBatchIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)


def _enrich(session, alarm: Alarm) -> dict:
    device = session.get(Device, alarm.device_id)
    site = session.get(Site, device.site_id) if device is not None else None
    return {
        "id": alarm.id,
        "site_id": site.id if site is not None else None,
        "site_name": site.name if site is not None else "",
        "device_id": alarm.device_id,
        "device_serial": device.serial if device is not None else "",
        "severity": alarm.severity,
        "code": alarm.code,
        "message": alarm.message,
        "status": alarm.status,
        "opened_at": alarm.opened_at,
        "acked_at": alarm.acked_at,
    }


@router.get("/api/alarms")
def list_alarms(
    request: Request,
    status: Optional[Status] = None,
    severity: Optional[Severity] = None,
    site_id: Optional[int] = None,
    q: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> dict:
    SessionLocal = request.app.state.SessionLocal
    with SessionLocal() as session:
        alarms = session.scalars(
            select(Alarm).order_by(Alarm.opened_at.desc(), Alarm.id.desc())
        ).all()
        base: list[dict] = []
        summary = {"open": 0, "acked": 0, "resolved": 0}
        needle = q.lower() if q is not None else None
        for alarm in alarms:
            item = _enrich(session, alarm)
            if site_id is not None and item["site_id"] != site_id:
                continue
            if severity is not None and alarm.severity != severity:
                continue
            if needle is not None and needle != "":
                if needle not in alarm.message.lower() and needle not in item["device_serial"].lower():
                    continue
            base.append(item)
            summary[alarm.status] += 1

        filtered = [item for item in base if item["status"] == status] if status is not None else base
        total = len(filtered)
        start = (page - 1) * page_size
        items = filtered[start : start + page_size]
        total_pages = math.ceil(total / page_size) if total else 0
        return {
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
            "summary": summary,
        }


@router.post("/api/alarms/ack")
def ack_batch(payload: AckBatchIn, request: Request) -> dict:
    SessionLocal = request.app.state.SessionLocal
    unique: list[int] = []
    seen: set[int] = set()
    for alarm_id in payload.ids:
        if alarm_id not in seen:
            seen.add(alarm_id)
            unique.append(alarm_id)
    now = utc_now_iso()
    with SessionLocal() as session:
        updated_items: list[dict] = []
        skipped: list[int] = []
        not_found: list[int] = []
        for alarm_id in unique:
            alarm = session.get(Alarm, alarm_id)
            if alarm is None:
                not_found.append(alarm_id)
                continue
            if alarm.status != "open":
                skipped.append(alarm_id)
                continue
            alarm.status = "acked"
            alarm.acked_at = now
            session.flush()
            updated_items.append(_enrich(session, alarm))
        session.commit()
    updated_items.sort(key=lambda item: item["id"])
    return {
        "updated": updated_items,
        "skipped_ids": sorted(skipped),
        "not_found_ids": sorted(not_found),
        "updated_count": len(updated_items),
    }


@router.get("/api/alarms/{alarm_id}")
def get_alarm(alarm_id: int, request: Request) -> dict:
    SessionLocal = request.app.state.SessionLocal
    with SessionLocal() as session:
        alarm = session.get(Alarm, alarm_id)
        if alarm is None:
            raise HTTPException(status_code=404, detail="Alarm not found")
        return _enrich(session, alarm)


@router.post("/api/alarms/{alarm_id}/ack")
def ack_single(alarm_id: int, request: Request) -> dict:
    SessionLocal = request.app.state.SessionLocal
    with SessionLocal() as session:
        alarm = session.get(Alarm, alarm_id)
        if alarm is None:
            raise HTTPException(status_code=404, detail="Alarm not found")
        if alarm.status != "open":
            raise HTTPException(status_code=409, detail="Alarm is not open")
        alarm.status = "acked"
        alarm.acked_at = utc_now_iso()
        session.commit()
        return _enrich(session, alarm)
