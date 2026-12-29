"""Site list and per-site dashboard endpoints (baseline implementation)."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import func, select

from .models import Alarm, Device, Reading, Site
from .timeutil import local_date

router = APIRouter()


@router.get("/api/sites")
def list_sites(request: Request) -> list[dict]:
    SessionLocal = request.app.state.SessionLocal
    with SessionLocal() as session:
        sites = session.scalars(select(Site).order_by(Site.id)).all()
        result: list[dict] = []
        for site in sites:
            devices = session.scalars(
                select(Device).where(Device.site_id == site.id).order_by(Device.id)
            ).all()
            latest_power = 0
            for device in devices:
                reading = session.scalars(
                    select(Reading)
                    .where(Reading.device_id == device.id)
                    .order_by(Reading.ts.desc(), Reading.id.desc())
                    .limit(1)
                ).first()
                if reading is not None:
                    latest_power += reading.power_w
            open_count = session.scalar(
                select(func.count())
                .select_from(Alarm)
                .join(Device, Alarm.device_id == Device.id)
                .where(Device.site_id == site.id, Alarm.status == "open")
            )
            result.append(
                {
                    "id": site.id,
                    "name": site.name,
                    "region": site.region,
                    "device_count": len(devices),
                    "open_alarm_count": int(open_count or 0),
                    "latest_power_w": latest_power,
                }
            )
        return result


@router.get("/api/sites/{site_id}/dashboard")
def site_dashboard(
    site_id: int,
    request: Request,
    days: int = Query(default=7, ge=1, le=31),
) -> dict:
    SessionLocal = request.app.state.SessionLocal
    with SessionLocal() as session:
        site = session.get(Site, site_id)
        if site is None:
            raise HTTPException(status_code=404, detail="Site not found")
        devices = session.scalars(
            select(Device).where(Device.site_id == site.id).order_by(Device.id)
        ).all()

        rows: list[tuple[int, str, int]] = []
        for device in devices:
            for ts, energy_wh in session.execute(
                select(Reading.ts, Reading.energy_wh).where(Reading.device_id == device.id)
            ).all():
                rows.append((device.id, str(ts), int(energy_wh)))

        dates = [local_date(ts, site.tz_offset_minutes) for _, ts, _ in rows]
        if dates:
            end_date = max(dates)
            start_date = end_date - timedelta(days=days - 1)
            daily: dict[str, dict] = {}
            device_energy: dict[int, int] = {}
            for device_id, ts, energy in rows:
                day = local_date(ts, site.tz_offset_minutes)
                if start_date <= day <= end_date:
                    key = day.isoformat()
                    bucket = daily.get(key)
                    if bucket is None:
                        daily[key] = {"date": key, "energy_wh": energy, "reading_count": 1}
                    else:
                        bucket["energy_wh"] += energy
                        bucket["reading_count"] += 1
                    device_energy[device_id] = device_energy.get(device_id, 0) + energy
            serial_by_id = {device.id: device.serial for device in devices}
            daily_list = [daily[key] for key in sorted(daily)]
            top = sorted(
                (
                    {
                        "device_id": device_id,
                        "serial": serial_by_id[device_id],
                        "energy_wh": energy,
                    }
                    for device_id, energy in device_energy.items()
                ),
                key=lambda item: (-item["energy_wh"], item["device_id"]),
            )[:5]
            window = {
                "days": days,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
            }
        else:
            daily_list = []
            top = []
            window = {"days": days, "start_date": None, "end_date": None}

        counts = {"open": 0, "acked": 0, "resolved": 0}
        status_rows = session.execute(
            select(Alarm.status, func.count())
            .select_from(Alarm)
            .join(Device, Alarm.device_id == Device.id)
            .where(Device.site_id == site.id)
            .group_by(Alarm.status)
        ).all()
        for status, count in status_rows:
            if status in counts:
                counts[status] = int(count)

        return {
            "site": {
                "id": site.id,
                "name": site.name,
                "region": site.region,
                "tz_offset_minutes": site.tz_offset_minutes,
            },
            "window": window,
            "daily": daily_list,
            "top_devices": top,
            "alarm_counts": counts,
        }
