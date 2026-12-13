from dataclasses import asdict
from datetime import date

from fastapi import APIRouter, Depends, Query

from app.docs import problems
from app.integrations.holidays import HolidayClient, get_holiday_client
from app.schemas import DayCheck, HolidaysResponse

router = APIRouter(prefix="/calendar", tags=["calendar"])


@router.get(
    "/holidays",
    response_model=HolidaysResponse,
    summary="Державні свята за рік",
    responses=problems(422, 503),
)
def list_holidays(
    year: int = Query(default_factory=lambda: date.today().year, ge=2000, le=2100),
    client: HolidayClient = Depends(get_holiday_client),
):
    """
    Дані беруться із зовнішнього сервісу Nager.Date з тайм-аутом і повторними спробами.
    Результат кешується; поле `source` показує, звідки він: `api`, `cache` або `stale-cache`
    (застарілий кеш, якщо сервіс зараз недоступний).
    """
    holidays, source = client.holidays(year)
    return {
        "year": year,
        "country": client.country,
        "source": source,
        "holidays": [asdict(h) for h in holidays],
    }


@router.get(
    "/check",
    response_model=DayCheck,
    summary="Чи є день робочим",
    responses=problems(422, 503),
)
def check_day(day: date, client: HolidayClient = Depends(get_holiday_client)):
    """Корисно перед встановленням терміну задачі."""
    holiday = client.holiday_on(day)
    weekend = day.weekday() >= 5
    return {
        "date": day,
        "is_weekend": weekend,
        "holiday": holiday.local_name if holiday else None,
        "working_day": not weekend and holiday is None,
    }
