"""Obsidian vault 刷新器"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import frontmatter

from smart_calendar.storage.event_store import Event
from smart_calendar.storage.event_store import EventStore
from smart_calendar.storage.obsidian import (
    merge_generated_section,
    render_categories_index,
    render_category_note,
    render_daily_note,
    render_events_index,
    render_people_index,
    render_person_note,
    render_root_index,
    sanitize_note_name,
    strip_generated_section,
)
from smart_calendar.storage.people_store import PeopleStore, Person
from smart_calendar.utils.config import Config


class VaultSync:
    """重建 Obsidian 兼容的 note 关联和索引"""

    def __init__(self, config: Config, event_store: EventStore, people_store: PeopleStore):
        self.config = config
        self.event_store = event_store
        self.people_store = people_store
        self.data_dir = config.data_dir
        self.categories_dir = config.categories_dir

    def refresh_all(self):
        """刷新整个 vault"""
        self._ensure_layout()

        all_events, dates, people, categories = self._collect_state()

        for dt in dates:
            self._refresh_daily_note(dt)

        for person in people:
            related = [event for event in all_events if person.name in event.participants]
            self._refresh_person_note(person, related)

        for category in categories:
            related = [event for event in all_events if event.category == category]
            self._refresh_category_note(category, related)

        self._write_plain_note(
            self.data_dir / "index.md",
            render_root_index(dates, people, categories),
            metadata={"kind": "index", "title": "Smart Calendar Vault"},
        )
        self._write_plain_note(
            self.config.events_dir / "index.md",
            render_events_index(dates),
            metadata={"kind": "index", "title": "日程索引"},
        )
        self._write_plain_note(
            self.config.people_dir / "index.md",
            render_people_index(people),
            metadata={"kind": "index", "title": "人物索引"},
        )
        self._write_plain_note(
            self.categories_dir / "index.md",
            render_categories_index(categories),
            metadata={"kind": "index", "title": "类别索引"},
        )

    def refresh_subset(
        self,
        *,
        dates: Iterable | None = None,
        people: Iterable[str] | None = None,
        categories: Iterable[str] | None = None,
        refresh_indexes: bool = True,
    ):
        """按受影响范围增量刷新 vault"""
        self._ensure_layout()

        target_dates = {dt for dt in (dates or [])}
        target_people = {name.strip() for name in (people or []) if name and name.strip()}
        target_categories = {name.strip() for name in (categories or []) if name and name.strip()}

        all_events, all_dates, all_people, all_categories = self._collect_state()
        existing_dates = set(all_dates)

        for dt in sorted(target_dates):
            if dt in existing_dates:
                self._refresh_daily_note(dt)

        people_events = {name: [] for name in target_people}
        category_events = {name: [] for name in target_categories}
        for event in all_events:
            for name in target_people:
                if name in event.participants:
                    people_events[name].append(event)
            if event.category in category_events:
                category_events[event.category].append(event)

        people_lookup = {person.name: person for person in all_people}
        for name in sorted(target_people):
            person = people_lookup.get(name)
            if person:
                self._refresh_person_note(person, people_events[name])

        for category in sorted(target_categories):
            self._refresh_category_note(category, category_events[category])

        if refresh_indexes:
            self._refresh_indexes(all_dates, all_people, all_categories)

    def sync_after_event_add(self, event: Event):
        """新增事件后的增量同步"""
        self.refresh_subset(
            dates={event.date},
            people=event.participants,
            categories={event.category},
        )

    def sync_after_event_update(self, before: Event, after: Event):
        """更新事件后的增量同步"""
        self.refresh_subset(
            dates={before.date, after.date},
            people=set(before.participants) | set(after.participants),
            categories={before.category, after.category},
        )

    def sync_after_event_delete(self, event: Event):
        """删除事件后的增量同步"""
        self.refresh_subset(
            dates={event.date},
            people=event.participants,
            categories={event.category},
        )

    def sync_after_person_change(self, name: str):
        """人物档案变更后的增量同步"""
        self.refresh_subset(people={name})

    def sync_after_person_delete(self, name: str):
        """人物档案删除后的增量同步"""
        self.refresh_subset(people={name})

    def _ensure_layout(self):
        for path in (self.data_dir, self.config.events_dir, self.config.people_dir, self.categories_dir):
            path.mkdir(parents=True, exist_ok=True)

    def _collect_state(self) -> tuple[list[Event], list, list[Person], list[str]]:
        all_events = self.event_store.list_all()
        dates = self.event_store.list_all_dates()

        referenced_people = sorted(
            {
                name.strip()
                for event in all_events
                for name in event.participants
                if name and name.strip()
            }
        )
        for name in referenced_people:
            self.people_store.ensure_stub(name)

        people = self.people_store.list_all()
        categories = sorted(set(self.config.list_categories()) | {event.category for event in all_events if event.category})
        return all_events, dates, people, categories

    def _refresh_daily_note(self, dt):
        path = self.event_store._date_to_path(dt)
        _, raw_body = self.event_store._load_file(path)
        events = self.event_store.get(dt)
        body = merge_generated_section(raw_body, render_daily_note(dt, events), placement="prepend")
        self.event_store._save_file(path, [event.to_dict() for event in events], body, event_date=dt)

    def _refresh_person_note(self, person: Person, related_events):
        body = merge_generated_section(person.notes, render_person_note(person, related_events), placement="append")
        self._write_frontmatter_note(
            self.people_store._name_to_path(person.name),
            person.to_dict(),
            body,
        )

    def _refresh_category_note(self, category: str, related_events):
        path = self.categories_dir / f"{sanitize_note_name(category)}.md"
        manual_body = self._read_manual_body(path)
        body = merge_generated_section(manual_body, render_category_note(category, related_events), placement="append")
        self._write_frontmatter_note(
            path,
            {"name": category, "kind": "category"},
            body,
        )

    def _refresh_indexes(self, dates, people: list[Person], categories: list[str]):
        self._write_plain_note(
            self.data_dir / "index.md",
            render_root_index(dates, people, categories),
            metadata={"kind": "index", "title": "Smart Calendar Vault"},
        )
        self._write_plain_note(
            self.config.events_dir / "index.md",
            render_events_index(dates),
            metadata={"kind": "index", "title": "日程索引"},
        )
        self._write_plain_note(
            self.config.people_dir / "index.md",
            render_people_index(people),
            metadata={"kind": "index", "title": "人物索引"},
        )
        self._write_plain_note(
            self.categories_dir / "index.md",
            render_categories_index(categories),
            metadata={"kind": "index", "title": "类别索引"},
        )

    def _read_manual_body(self, path: Path) -> str:
        if not path.exists():
            return ""
        post = frontmatter.load(str(path))
        return strip_generated_section(post.content)

    def _write_plain_note(self, path: Path, generated: str, metadata: dict | None = None):
        manual_body = self._read_manual_body(path)
        body = merge_generated_section(manual_body, generated, placement="append")
        self._write_frontmatter_note(path, metadata or {}, body)

    @staticmethod
    def _write_frontmatter_note(path: Path, metadata: dict, body: str):
        path.parent.mkdir(parents=True, exist_ok=True)
        post = frontmatter.Post(body)
        post.metadata.update(metadata)
        path.write_text(frontmatter.dumps(post), encoding="utf-8")
