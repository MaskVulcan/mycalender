"""日历图渲染 — TOAST UI Calendar + Playwright 截图"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import os
from pathlib import Path
import shutil

from jinja2 import Environment, FileSystemLoader

from smart_calendar.storage.event_store import Event
from smart_calendar.utils.timezones import EventView
from smart_calendar.utils.config import Config


# 视图 → TOAST UI view name
_VIEW_MAP = {
    "month": "month",
    "week": "week",
    "day": "day",
}

# 视图 → 默认截图尺寸
_SIZE_MAP = {
    "month": {"width": 1200, "height": 900},
    "week": {"width": 1200, "height": 1200},
    "day": {"width": 900, "height": 1000},
}

_BROWSER_ENV = "SC_BROWSER_EXECUTABLE"
_SYSTEM_BROWSER_CANDIDATES = [
    "chromium",
    "chromium-browser",
    "google-chrome",
    "google-chrome-stable",
    "chrome",
    "microsoft-edge",
    "microsoft-edge-stable",
    "chrome-headless-shell",
]


class CalendarRender:
    """TOAST UI Calendar → PNG 渲染器"""

    def __init__(self, config: Config | None = None):
        self.config = config or Config()
        template_dir = Path(__file__).parent / "templates"
        self.env = Environment(loader=FileSystemLoader(str(template_dir)))

    def _launch_args(self) -> list[str]:
        """浏览器启动参数"""
        args = ["--disable-dev-shm-usage"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            args.append("--no-sandbox")
        return args

    def _resolve_system_browser(self) -> str | None:
        """定位系统浏览器，用于 Playwright 自带浏览器不可用时回退"""
        configured = os.environ.get(_BROWSER_ENV)
        if configured:
            expanded = os.path.expanduser(configured)
            if os.path.isabs(expanded) and os.access(expanded, os.X_OK):
                return expanded
            resolved = shutil.which(expanded)
            if resolved:
                return resolved
            return None

        for candidate in _SYSTEM_BROWSER_CANDIDATES:
            resolved = shutil.which(candidate)
            if resolved:
                return resolved

        for fallback in ("/snap/bin/chromium", "/snap/bin/chromium-browser"):
            if os.access(fallback, os.X_OK):
                return fallback

        return None

    def _launch_browser(self, playwright):
        """启动浏览器，优先用 Playwright 自带 Chromium，失败时回退到系统浏览器"""
        launch_args = self._launch_args()
        system_browser = self._resolve_system_browser()
        errors: list[str] = []

        try:
            return playwright.chromium.launch(args=launch_args)
        except Exception as exc:
            errors.append(f"Playwright Chromium 不可用: {exc}")

        if system_browser:
            try:
                return playwright.chromium.launch(
                    executable_path=system_browser,
                    args=launch_args,
                )
            except Exception as exc:
                errors.append(f"系统浏览器启动失败 ({system_browser}): {exc}")
        else:
            errors.append(
                "未找到系统浏览器；可安装 chromium，或设置 "
                f"{_BROWSER_ENV}=/path/to/chrome"
            )

        raise RuntimeError("；".join(errors))

    def _build_event_data(self, events: list[Event | EventView]) -> list[dict]:
        """将 Event 转为模板需要的 dict 格式"""
        result = []
        for e in events:
            icon = self.config.get_category_icon(e.category)
            start_dt = getattr(e, "start_at", None)
            end_dt = getattr(e, "end_at", None)
            if start_dt is None or end_dt is None:
                time_parts = e.time.split("-")
                start_time = time_parts[0].strip()
                end_time = time_parts[1].strip() if len(time_parts) > 1 else None

                start_hour, start_minute = (int(item) for item in start_time.split(":"))
                start_dt = datetime(e.date.year, e.date.month, e.date.day, start_hour, start_minute)
                if end_time:
                    end_hour, end_minute = (int(item) for item in end_time.split(":"))
                    end_dt = datetime(e.date.year, e.date.month, e.date.day, end_hour, end_minute)
                    if end_dt <= start_dt:
                        end_dt = end_dt + timedelta(days=1)
                else:
                    end_dt = start_dt + timedelta(hours=1)

            result.append(
                {
                    "id": e.id,
                    "category": e.category,
                    "icon": icon,
                    "title": e.title,
                    "start_iso": start_dt.isoformat(),
                    "end_iso": end_dt.isoformat(),
                    "location": e.location,
                    "participants": e.participants,
                }
            )
        return result

    def render_html(
        self,
        events: list[Event | EventView],
        view: str = "week",
        focus_date: date | None = None,
        title: str = "Smart Calendar",
        date_range: str = "",
    ) -> str:
        """渲染 HTML 字符串"""
        if focus_date is None:
            import pendulum

            focus_date = pendulum.now(self.config.timezone).date()

        tui_view = _VIEW_MAP.get(view, "week")
        size = _SIZE_MAP.get(view, _SIZE_MAP["week"])

        # 动态计算小时范围：覆盖所有事件
        work_start, work_end = self.config.work_hours
        hour_start = work_start
        hour_end = work_end + 1

        for e in events:
            start_dt = getattr(e, "start_at", None)
            end_dt = getattr(e, "end_at", None)
            if start_dt is None or end_dt is None:
                time_parts = e.time.split("-")
                start_time = time_parts[0].strip()
                end_time = time_parts[1].strip() if len(time_parts) > 1 else None
                start_hour, start_minute = (int(item) for item in start_time.split(":"))
                start_dt = datetime(e.date.year, e.date.month, e.date.day, start_hour, start_minute)
                if end_time:
                    end_hour, end_minute = (int(item) for item in end_time.split(":"))
                    end_dt = datetime(e.date.year, e.date.month, e.date.day, end_hour, end_minute)
                    if end_dt <= start_dt:
                        end_dt = end_dt + timedelta(days=1)
                else:
                    end_dt = start_dt + timedelta(hours=1)
            if start_dt.hour > 0:
                hour_start = min(hour_start, start_dt.hour)
                # 事件结束至少 +1 小时余量
                hour_end = max(hour_end, end_dt.hour + 1)

        hour_end = min(hour_end, 24)  # 上限 24

        # 根据时间跨度动态计算高度（每小时约 80px，最少 600px）
        hour_span = hour_end - hour_start
        cal_height = max(600, hour_span * 80)

        template = self.env.get_template("toast_ui.html")
        html = template.render(
            title=title,
            date_range=date_range,
            view=tui_view,
            focus_date=focus_date.isoformat(),
            events=self._build_event_data(events),
            categories=self.config.categories,
            height=cal_height,
            hour_start=hour_start,
            hour_end=hour_end,
        )
        return html

    def render_png(
        self,
        events: list[Event | EventView],
        output_path: str | Path,
        view: str = "week",
        focus_date: date | None = None,
        title: str = "Smart Calendar",
        date_range: str = "",
    ) -> Path:
        """渲染日历图为 PNG 文件"""
        from playwright.sync_api import sync_playwright

        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        html = self.render_html(events, view, focus_date, title, date_range)
        size = _SIZE_MAP.get(view, _SIZE_MAP["week"])

        with sync_playwright() as p:
            browser = self._launch_browser(p)
            page = browser.new_page(
                viewport={"width": size["width"], "height": size["height"]},
                device_scale_factor=2,
            )
            page.set_content(html)
            # 等待 TOAST UI Calendar 渲染完成（DOM 元素就绪）
            try:
                page.wait_for_selector(
                    ".toastui-calendar-layout",
                    state="attached",
                    timeout=10000,
                )
                # 额外等待短暂时间确保事件渲染到位
                page.wait_for_timeout(500)
            except Exception:
                # fallback: 如果选择器未找到，等待固定时间
                page.wait_for_timeout(3000)
            page.screenshot(path=str(output_path), full_page=True)
            browser.close()

        return output_path
