"""时区转换工具"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pendulum

from smart_calendar.storage.event_store import Event


FETCH_MARGIN_DAYS = 2


@dataclass
class EventView:
    """面向展示层的事件视图，已完成时区换算"""

    id: str
    date: date
    time: str
    title: str
    category: str
    participants: list[str]
    location: str
    notes: str
    priority: str
    timezone: str
    source_timezone: str
    start_at: pendulum.DateTime
    end_at: pendulum.DateTime

    @property
    def start_hour(self) -> int:
        return self.start_at.hour

    @property
    def start_minute(self) -> int:
        return self.start_at.minute


def normalize_timezone(timezone: str) -> str:
    """校验并标准化时区名"""
    return pendulum.timezone(timezone).name


def today_in_timezone(timezone: str) -> date:
    """返回指定时区下的今天"""
    return pendulum.now(normalize_timezone(timezone)).date()


def event_source_timezone(event: Event, default_timezone: str) -> str:
    """事件自身时区，没有则回退到默认时区"""
    raw = event.timezone or default_timezone
    return normalize_timezone(raw)


def event_datetime_range(event: Event, default_timezone: str) -> tuple[pendulum.DateTime, pendulum.DateTime]:
    """还原事件在原始时区下的起止时间"""
    source_timezone = event_source_timezone(event, default_timezone)
    parts = event.time.split("-")
    start_hour, start_minute = (int(item) for item in parts[0].strip().split(":"))
    start_at = pendulum.datetime(
        event.date.year,
        event.date.month,
        event.date.day,
        start_hour,
        start_minute,
        tz=source_timezone,
    )

    if len(parts) > 1:
        end_hour, end_minute = (int(item) for item in parts[1].strip().split(":"))
        end_at = pendulum.datetime(
            event.date.year,
            event.date.month,
            event.date.day,
            end_hour,
            end_minute,
            tz=source_timezone,
        )
        if end_at <= start_at:
            end_at = end_at.add(days=1)
    else:
        end_at = start_at.add(hours=1)

    return start_at, end_at


def build_event_view(
    event: Event,
    default_timezone: str,
    target_timezone: str | None = None,
) -> EventView:
    """按目标时区构建展示事件"""
    source_timezone = event_source_timezone(event, default_timezone)
    target_timezone = normalize_timezone(target_timezone or source_timezone)
    start_at, end_at = event_datetime_range(event, default_timezone)
    start_local = start_at.in_timezone(target_timezone)
    end_local = end_at.in_timezone(target_timezone)

    include_range = "-" in event.time
    if include_range:
        time_label = f"{start_local.format('HH:mm')}-{end_local.format('HH:mm')}"
        day_delta = (end_local.date() - start_local.date()).days
        if day_delta > 0:
            time_label += f" (+{day_delta}d)"
        elif day_delta < 0:
            time_label += f" ({day_delta}d)"
    else:
        time_label = start_local.format("HH:mm")

    return EventView(
        id=event.id,
        date=start_local.date(),
        time=time_label,
        title=event.title,
        category=event.category,
        participants=list(event.participants),
        location=event.location,
        notes=event.notes,
        priority=event.priority,
        timezone=target_timezone,
        source_timezone=source_timezone,
        start_at=start_local,
        end_at=end_local,
    )


def overlaps_date_range(view: EventView, start: date, end: date) -> bool:
    """判断展示事件是否与目标日期范围重叠"""
    return view.start_at.date() <= end and view.end_at.date() >= start


def display_events_for_range(
    events: list[Event],
    *,
    default_timezone: str,
    target_timezone: str,
    start: date,
    end: date,
) -> list[EventView]:
    """批量换算并筛选落入目标日期范围的事件"""
    views = [
        build_event_view(event, default_timezone, target_timezone)
        for event in events
    ]
    filtered = [view for view in views if overlaps_date_range(view, start, end)]
    filtered.sort(key=lambda item: (item.start_at, item.end_at, item.title))
    return filtered
