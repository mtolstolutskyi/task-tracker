import threading
import time
from dataclasses import dataclass
from datetime import date

import httpx

from app.config import settings
from app.errors import AppError


class ExternalServiceError(AppError):
    status_code = 503
    error_type = "external-service-unavailable"


@dataclass(frozen=True)
class Holiday:
    date: date
    name: str
    local_name: str


class TTLCache:
    def __init__(self, ttl: float):
        self.ttl = ttl
        self._data: dict = {}
        self._lock = threading.Lock()

    def get(self, key, allow_stale: bool = False):
        with self._lock:
            item = self._data.get(key)
        if item is None:
            return None
        expires, value = item
        if allow_stale or expires > time.monotonic():
            return value
        return None

    def set(self, key, value) -> None:
        with self._lock:
            self._data[key] = (time.monotonic() + self.ttl, value)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


class HolidayClient:
    def __init__(
        self,
        base_url: str,
        country: str,
        timeout: float,
        retries: int,
        cache_ttl: float,
        transport: httpx.BaseTransport | None = None,
    ):
        self.country = country
        self.retries = retries
        self.cache = TTLCache(cache_ttl)
        self.http = httpx.Client(
            base_url=base_url, timeout=httpx.Timeout(timeout), transport=transport
        )

    def holidays(self, year: int) -> tuple[list[Holiday], str]:
        key = (self.country, year)
        cached = self.cache.get(key)
        if cached is not None:
            return cached, "cache"
        try:
            holidays = self._fetch(year)
        except ExternalServiceError:
            stale = self.cache.get(key, allow_stale=True)
            if stale is not None:
                return stale, "stale-cache"
            raise
        self.cache.set(key, holidays)
        return holidays, "api"

    def holiday_on(self, day: date) -> Holiday | None:
        holidays, _ = self.holidays(day.year)
        return next((h for h in holidays if h.date == day), None)

    def _fetch(self, year: int) -> list[Holiday]:
        last_error = "unknown error"
        for attempt in range(self.retries + 1):
            if attempt:
                time.sleep(0.2 * attempt)
            try:
                response = self.http.get(f"/PublicHolidays/{year}/{self.country}")
            except httpx.TimeoutException:
                last_error = "timeout"
                continue
            except httpx.TransportError as exc:
                last_error = type(exc).__name__
                continue
            if response.status_code >= 500:
                last_error = f"HTTP {response.status_code}"
                continue
            if response.status_code != 200:
                raise ExternalServiceError(f"Calendar service answered {response.status_code}")
            try:
                return [
                    Holiday(date.fromisoformat(i["date"]), i["name"], i["localName"])
                    for i in response.json()
                ]
            except (ValueError, KeyError, TypeError) as exc:
                raise ExternalServiceError("Calendar service sent invalid data") from exc
        raise ExternalServiceError(f"Calendar service is unavailable ({last_error})")


holiday_client = HolidayClient(
    settings.holidays_api_url,
    settings.holidays_country,
    settings.external_timeout,
    settings.external_retries,
    settings.holidays_cache_ttl,
)


def get_holiday_client() -> HolidayClient:
    return holiday_client
