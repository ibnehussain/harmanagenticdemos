from types import SimpleNamespace

import services.cache as cache_module
import services.weather_service as weather_service
from services.cache import TTLCache


def _freeze_time(monkeypatch, start=1000.0):
    now = [start]
    monkeypatch.setattr(cache_module, "time", SimpleNamespace(time=lambda: now[0]))
    return now


def test_get_returns_value_before_ttl_elapses(monkeypatch):
    now = _freeze_time(monkeypatch)
    cache = TTLCache(ttl_seconds=60)

    cache.set("london", {"temperature": 12})
    now[0] += 59

    assert cache.get("london") == {"temperature": 12}


def test_get_returns_none_after_ttl_elapses(monkeypatch):
    now = _freeze_time(monkeypatch)
    cache = TTLCache(ttl_seconds=60)

    cache.set("london", {"temperature": 12})
    now[0] += 61

    assert cache.get("london") is None


def test_falsy_values_are_returned_not_treated_as_misses():
    cache = TTLCache()
    cache.set("zero", 0)
    cache.set("empty", [])

    assert cache.get("zero") == 0
    assert cache.get("empty") == []


def test_set_on_existing_key_restarts_its_ttl(monkeypatch):
    now = _freeze_time(monkeypatch)
    cache = TTLCache(ttl_seconds=60)

    cache.set("london", "old")
    now[0] += 50
    cache.set("london", "new")
    now[0] += 50

    assert cache.get("london") == "new"


def test_entries_expire_independently(monkeypatch):
    now = _freeze_time(monkeypatch)
    cache = TTLCache(ttl_seconds=60)

    cache.set("london", "a")
    now[0] += 30
    cache.set("paris", "b")
    now[0] += 40

    assert cache.get("london") is None
    assert cache.get("paris") == "b"


def test_get_weather_serves_repeat_lookups_from_cache(monkeypatch):
    forecast_calls = []

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "current": {
                    "temperature_2m": 12.3,
                    "relative_humidity_2m": 80,
                    "wind_speed_10m": 5.1,
                    "weather_code": 3,
                }
            }

    def fake_get(url, params=None, timeout=None):
        forecast_calls.append(params["temperature_unit"])
        return FakeResponse()

    monkeypatch.setattr(weather_service, "_cache", TTLCache(ttl_seconds=300))
    monkeypatch.setattr(
        weather_service,
        "geocode_city",
        lambda city: {
            "latitude": 51.5,
            "longitude": -0.12,
            "name": "London",
            "country": "United Kingdom",
        },
    )
    monkeypatch.setattr(weather_service.requests, "get", fake_get)

    first = weather_service.get_weather("London")
    second = weather_service.get_weather("  london ")
    fahrenheit = weather_service.get_weather("London", unit="fahrenheit")

    assert second == first
    assert fahrenheit["temperature"] == first["temperature"]
    assert forecast_calls == ["celsius", "fahrenheit"]
