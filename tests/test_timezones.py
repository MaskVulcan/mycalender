"""测试时区换算工具"""

from __future__ import annotations

from datetime import date

from smart_calendar.storage.event_store import Event
from smart_calendar.utils.timezones import (
    build_event_view,
    display_events_for_range,
    event_datetime_range,
    normalize_timezone,
)


class TestTimezoneUtils:
    def test_normalize_timezone(self):
        assert normalize_timezone("Asia/Shanghai") == "Asia/Shanghai"

    def test_event_datetime_range_uses_event_timezone(self):
        event = Event(
            id="evt_001",
            date=date(2026, 3, 26),
            time="01:00-02:30",
            title="跨时区会议",
            timezone="Asia/Shanghai",
        )
        start_at, end_at = event_datetime_range(event, "UTC")

        assert start_at.timezone_name == "Asia/Shanghai"
        assert start_at.hour == 1
        assert end_at.hour == 2
        assert end_at.minute == 30

    def test_build_event_view_converts_timezone(self):
        event = Event(
            id="evt_001",
            date=date(2026, 3, 26),
            time="01:00-02:00",
            title="跨时区会议",
            timezone="Asia/Shanghai",
        )
        view = build_event_view(event, "Asia/Shanghai", "America/New_York")

        assert view.timezone == "America/New_York"
        assert view.date == date(2026, 3, 25)
        assert view.time.startswith("13:00-14:00")

    def test_display_events_for_range_filters_on_converted_date(self):
        event = Event(
            id="evt_001",
            date=date(2026, 3, 26),
            time="01:00",
            title="跨时区会议",
            timezone="Asia/Shanghai",
        )
        views = display_events_for_range(
            [event],
            default_timezone="Asia/Shanghai",
            target_timezone="America/New_York",
            start=date(2026, 3, 25),
            end=date(2026, 3, 25),
        )

        assert len(views) == 1
        assert views[0].date == date(2026, 3, 25)
