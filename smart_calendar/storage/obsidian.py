"""Obsidian 兼容的 Markdown 关联辅助函数"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from smart_calendar.storage.event_store import Event
    from smart_calendar.storage.people_store import Person


AUTO_SECTION_START = "<!-- smart-calendar:auto:start -->"
AUTO_SECTION_END = "<!-- smart-calendar:auto:end -->"


def sanitize_note_name(name: str) -> str:
    """将名称转换为安全的 Obsidian note 文件名"""
    return name.replace("/", "_").replace("\\", "_").strip()


def wikilink(path: str, label: str | None = None) -> str:
    """构造 Obsidian wiki link"""
    if label:
        return f"[[{path}|{label}]]"
    return f"[[{path}]]"


def daily_note_relpath(dt: date) -> str:
    """日记 note 相对路径（不含 .md）"""
    return f"events/{dt.year:04d}/{dt.month:02d}/{dt.day:02d}"


def person_note_relpath(name: str) -> str:
    """人物 note 相对路径（不含 .md）"""
    return f"people/{sanitize_note_name(name)}"


def category_note_relpath(category: str) -> str:
    """类别 note 相对路径（不含 .md）"""
    return f"categories/{sanitize_note_name(category)}"


def split_generated_section(body: str) -> tuple[str, str]:
    """拆分正文中的自动生成区块，返回 (手写内容, 自动内容)"""
    if AUTO_SECTION_START not in body or AUTO_SECTION_END not in body:
        return body.strip(), ""

    start = body.index(AUTO_SECTION_START)
    end = body.index(AUTO_SECTION_END, start)

    prefix = body[:start].strip()
    generated = body[start + len(AUTO_SECTION_START):end].strip()
    suffix = body[end + len(AUTO_SECTION_END):].strip()

    manual_parts = [part for part in (prefix, suffix) if part]
    manual = "\n\n".join(manual_parts).strip()
    return manual, generated


def strip_generated_section(body: str) -> str:
    """移除自动生成区块，只保留手写内容"""
    return split_generated_section(body)[0]


def merge_generated_section(
    body: str,
    generated: str,
    *,
    placement: str = "append",
) -> str:
    """将自动生成区块合并回正文，同时保留手写内容"""
    manual = strip_generated_section(body).strip()
    block = f"{AUTO_SECTION_START}\n{generated.strip()}\n{AUTO_SECTION_END}"

    if placement == "prepend":
        parts = [block, manual]
    else:
        parts = [manual, block]

    result = "\n\n".join(part for part in parts if part).strip()
    return f"{result}\n" if result else ""


def _inline(text: str) -> str:
    return " ".join(text.split())


def render_daily_note(dt: date, events: list[Event]) -> str:
    """生成日期 note 的 Obsidian 正文"""
    lines = [
        f"# {dt.isoformat()}",
        "",
        (
            f"{wikilink('index', '总览')} · "
            f"{wikilink('events/index', '日程索引')} · "
            f"{wikilink('people/index', '人物索引')} · "
            f"{wikilink('categories/index', '类别索引')}"
        ),
        "",
        "## 日程",
    ]

    if events:
        for event in events:
            lines.append(f"- [{event.time}] {_inline(event.title)} ^{event.id}")
            lines.append(f"  - 类别: {wikilink(category_note_relpath(event.category), event.category)}")
            if event.participants:
                participants = ", ".join(
                    wikilink(person_note_relpath(name), name)
                    for name in event.participants
                    if name.strip()
                )
                lines.append(f"  - 参与人: {participants}")
            if event.location:
                lines.append(f"  - 地点: {_inline(event.location)}")
            if event.notes:
                lines.append(f"  - 备注: {_inline(event.notes)}")
            if event.priority and event.priority != "normal":
                lines.append(f"  - 优先级: {event.priority}")
    else:
        lines.append("- 暂无日程")

    related_people = sorted({name.strip() for event in events for name in event.participants if name.strip()})
    if related_people:
        lines.extend(["", "## 相关人物"])
        lines.extend(f"- {wikilink(person_note_relpath(name), name)}" for name in related_people)

    related_categories = sorted({event.category for event in events if event.category})
    if related_categories:
        lines.extend(["", "## 相关类别"])
        lines.extend(
            f"- {wikilink(category_note_relpath(category), category)}"
            for category in related_categories
        )

    return "\n".join(lines).strip()


def render_person_note(person: Person, related_events: list[Event]) -> str:
    """生成人物 note 的自动区块"""
    lines = [
        f"# {person.name}",
        "",
        f"{wikilink('index', '总览')} · {wikilink('people/index', '人物索引')}",
        "",
        "## 档案",
        f"- 姓名: {person.name}",
    ]

    if person.role:
        lines.append(f"- 角色: {_inline(person.role)}")
    if person.contact:
        lines.append(f"- 联系方式: {_inline(person.contact)}")
    if person.tags:
        lines.append(f"- 标签: {', '.join(_inline(tag) for tag in person.tags)}")
    if person.personality:
        lines.append(f"- 性格特征: {', '.join(_inline(item) for item in person.personality)}")
    if person.collaboration_tips:
        lines.append(f"- 协作建议: {', '.join(_inline(item) for item in person.collaboration_tips)}")

    lines.extend(["", "## 相关日程"])
    if related_events:
        for event in related_events:
            label = f"{event.date.isoformat()} {event.time} {event.title}"
            link = wikilink(f"{daily_note_relpath(event.date)}#^{event.id}", label)
            lines.append(f"- {link}")
    else:
        lines.append("- 暂无关联日程")

    return "\n".join(lines).strip()


def render_category_note(category: str, related_events: list[Event]) -> str:
    """生成类别 note 的自动区块"""
    lines = [
        f"# {category}",
        "",
        f"{wikilink('index', '总览')} · {wikilink('categories/index', '类别索引')}",
        "",
        "## 相关日程",
    ]

    if related_events:
        for event in related_events:
            label = f"{event.date.isoformat()} {event.time} {event.title}"
            lines.append(f"- {wikilink(f'{daily_note_relpath(event.date)}#^{event.id}', label)}")
    else:
        lines.append("- 暂无关联日程")

    related_people = sorted({name.strip() for event in related_events for name in event.participants if name.strip()})
    if related_people:
        lines.extend(["", "## 相关人物"])
        lines.extend(f"- {wikilink(person_note_relpath(name), name)}" for name in related_people)

    return "\n".join(lines).strip()


def render_root_index(
    dates: list[date],
    people: list[Person],
    categories: list[str],
) -> str:
    """生成 vault 根索引"""
    recent_dates = sorted(dates, reverse=True)[:14]

    lines = [
        "# Smart Calendar Vault",
        "",
        f"- {wikilink('events/index', '日程索引')}",
        f"- {wikilink('people/index', '人物索引')}",
        f"- {wikilink('categories/index', '类别索引')}",
        "",
        "## 最近日期",
    ]

    if recent_dates:
        lines.extend(f"- {wikilink(daily_note_relpath(dt), dt.isoformat())}" for dt in recent_dates)
    else:
        lines.append("- 暂无日程")

    lines.extend(["", "## 人物总数", f"- {len(people)}", "", "## 类别总数", f"- {len(categories)}"])
    return "\n".join(lines).strip()


def render_events_index(dates: list[date]) -> str:
    """生成日期索引页"""
    lines = [
        "# 日程索引",
        "",
        f"{wikilink('index', '总览')}",
        "",
        "## 全部日期",
    ]

    if dates:
        for dt in sorted(dates, reverse=True):
            lines.append(f"- {wikilink(daily_note_relpath(dt), dt.isoformat())}")
    else:
        lines.append("- 暂无日程")

    return "\n".join(lines).strip()


def render_people_index(people: list[Person]) -> str:
    """生成人物索引页"""
    lines = [
        "# 人物索引",
        "",
        f"{wikilink('index', '总览')}",
        "",
        "## 全部人物",
    ]

    if people:
        for person in sorted(people, key=lambda item: item.name):
            label = person.name if not person.role else f"{person.name} · {person.role}"
            lines.append(f"- {wikilink(person_note_relpath(person.name), label)}")
    else:
        lines.append("- 暂无人物档案")

    return "\n".join(lines).strip()


def render_categories_index(categories: list[str]) -> str:
    """生成类别索引页"""
    lines = [
        "# 类别索引",
        "",
        f"{wikilink('index', '总览')}",
        "",
        "## 全部类别",
    ]

    if categories:
        for category in categories:
            lines.append(f"- {wikilink(category_note_relpath(category), category)}")
    else:
        lines.append("- 暂无类别")

    return "\n".join(lines).strip()
