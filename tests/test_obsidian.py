"""测试 Obsidian 关联和 vault 刷新"""

from __future__ import annotations

from datetime import date

from smart_calendar.storage.event_store import Event, EventStore
from smart_calendar.storage.people_store import PeopleStore, Person
from smart_calendar.storage.vault import VaultSync
from smart_calendar.utils.config import Config


def _write_config(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "config.yml").write_text(
        """
categories:
  会议:
    color: "#FF6B35"
    icon: "🤝"
    heatmap_cmap: "Oranges"
  技术:
    color: "#4ECDC4"
    icon: "💻"
    heatmap_cmap: "Blues"
  其他:
    color: "#DFE6E9"
    icon: "📌"
    heatmap_cmap: "Greys"

defaults:
  timezone: "Asia/Shanghai"
  data_dir: "./data"
  output_dir: "./output"
""",
        encoding="utf-8",
    )


class TestEventNotePreservation:
    def test_delete_last_event_keeps_manual_body(self, tmp_path):
        store = EventStore(tmp_path / "events")
        dt = date(2026, 3, 25)
        saved = store.add(Event(id="", date=dt, time="14:00", title="进度会", category="会议"))
        store.set_note_body(dt, "手写备注：下午前先整理数据")

        assert store.delete(saved.id) is True

        path = tmp_path / "events" / "2026" / "03" / "25.md"
        assert path.exists() is True
        assert "手写备注" in path.read_text(encoding="utf-8")


class TestVaultSync:
    def test_refresh_builds_obsidian_links_and_indexes(self, tmp_path):
        _write_config(tmp_path)

        config = Config(tmp_path)
        store = EventStore(config.events_dir)
        people = PeopleStore(config.people_dir)

        people.add(Person(name="张总", role="技术VP", notes="手写人物备注"))
        store.add(
            Event(
                id="",
                date=date(2026, 3, 25),
                time="14:00-15:00",
                title="项目进度会",
                category="会议",
                participants=["张总", "李经理"],
                location="3楼会议室",
                notes="准备好Q1数据",
            )
        )

        vault = VaultSync(config, store, people)
        vault.refresh_all()

        daily_note = (config.events_dir / "2026" / "03" / "25.md").read_text(encoding="utf-8")
        assert "[[people/张总|张总]]" in daily_note
        assert "[[people/李经理|李经理]]" in daily_note
        assert "[[categories/会议|会议]]" in daily_note
        assert "^evt_" in daily_note

        person_note = (config.people_dir / "张总.md").read_text(encoding="utf-8")
        assert "手写人物备注" in person_note
        assert "[[events/2026/03/25#^" in person_note

        stub_person = people.get("李经理")
        assert stub_person is not None
        assert stub_person.name == "李经理"

        category_note = (config.categories_dir / "会议.md").read_text(encoding="utf-8")
        assert "[[events/2026/03/25#^" in category_note

        root_index = (config.data_dir / "index.md").read_text(encoding="utf-8")
        assert "[[events/index|日程索引]]" in root_index
        assert "[[people/index|人物索引]]" in root_index

    def test_incremental_event_update_refreshes_only_related_notes(self, tmp_path):
        _write_config(tmp_path)

        config = Config(tmp_path)
        store = EventStore(config.events_dir)
        people = PeopleStore(config.people_dir)

        people.add(Person(name="张总", role="技术VP"))
        store.add(
            Event(
                id="",
                date=date(2026, 3, 25),
                time="14:00-15:00",
                title="项目进度会",
                category="会议",
                participants=["张总"],
            )
        )

        vault = VaultSync(config, store, people)
        vault.refresh_all()

        before = store.get(date(2026, 3, 25))[0]
        after = store.update(before.id, category="技术", participants=["李经理"])
        assert after is not None

        vault.sync_after_event_update(before, after)

        old_person_note = (config.people_dir / "张总.md").read_text(encoding="utf-8")
        assert "[[events/2026/03/25#^" not in old_person_note

        new_person_note = (config.people_dir / "李经理.md").read_text(encoding="utf-8")
        assert "[[events/2026/03/25#^" in new_person_note

        old_category_note = (config.categories_dir / "会议.md").read_text(encoding="utf-8")
        assert "[[events/2026/03/25#^" not in old_category_note

        new_category_note = (config.categories_dir / "技术.md").read_text(encoding="utf-8")
        assert "[[events/2026/03/25#^" in new_category_note
