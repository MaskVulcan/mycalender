# Smart Calendar

基于 Markdown 的个人日程管理工具。Obsidian 风格存储，支持中文自然语言输入、人物档案、类别聚合统计、终端文字 + 图片双模式输出。

## 安装

```bash
cd mycalender
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
playwright install chromium   # 日历图渲染需要
```

安装完成后即可使用 `sc` 命令：

```bash
sc --help
```

如果你想要一个独立的 CLI 可执行文件，而不是只依赖 Python entrypoint，可以直接编译 Go 包装层：

```bash
cd mycalender
go build -o bin/mycalender ./cmd/mycalender

# 在仓库内直接运行
./bin/mycalender --help

# 如果把二进制放进 PATH，建议同时指定项目根目录
export MYCALENDER_HOME=/absolute/path/to/mycalender
mycalender --help
```

Go 二进制会转发到现有 Python 业务层，所以原有 `sc` 命令和新 `mycalender` 命令可以并存。

## 快速上手

### 添加日程

```bash
# 自然语言输入
sc add 明天下午3点和张总开会讨论Q1进度
sc add 后天晚上8点团队聚餐 --category 社交 --with 全组
sc add "2026-03-25 09:00 和纽约团队晨会" --timezone America/New_York

# 指定详细参数
sc add 代码评审 --date 2026-03-25 --time 10:00-11:00 --category 技术 --with 小王
```

### 查看日程

```bash
sc show                       # 未来 7 天
sc show --week                # 本周
sc show --month               # 本月
sc show --range "3.20-3.31"   # 指定范围
sc show --category 会议        # 按类别筛选
sc show --with 张总            # 按参与人筛选
sc show --search 评审          # 关键字搜索
sc show --date 2026-03-25 --timezone America/New_York  # 按目标时区查看
```

查看日程时，已知参与人的性格特征和协作建议会自动显示在表格下方。

### 类别统计

```bash
sc stats 会议               # 本月「会议」统计
sc stats 会议 --week        # 本周统计
sc stats --all              # 所有类别对比
sc stats 会议 --timezone Europe/London
```

### 生成图片

```bash
# TOAST UI 日历图
sc render                   # 本周周视图
sc render --view month      # 月视图
sc render --view day --date 明天  # 日视图
sc render --view week --timezone America/Los_Angeles

# 热力图
sc render --heatmap 会议           # 本周「会议」频率热力图
sc render --heatmap 会议 --month   # 本月热力图
sc render --heatmap 会议 --year    # 年度热力图
sc render --heatmap __all__ --month  # 所有类别对比热力图

# 生成后自动打开
sc render --open
```

### 人物档案

```bash
# 创建档案
sc people add 张总 --role "技术VP" --personality "果断,注重效率" --tips "准备好数据,发言简洁" --tags "管理层"

# 查看档案（同时展示近期相关日程）
sc people show 张总
sc people show 张总 --timezone America/New_York

# 追加备注
sc people note 张总 上次开会提到想推进微服务
sc people note 张总 --as-personality 开会喜欢直奔主题
sc people note 张总 --as-tip 会议材料提前一天发

# 列出 / 搜索
sc people list
sc people list 管理

# 更新 / 删除
sc people update 张总 --contact "zhang@example.com"
sc people delete 张总
```

### 时区换算

事件现在可以带自己的原始时区，查看/渲染/统计时也可以指定目标时区。

```bash
# 以纽约时间录入事件
sc add "2026-03-25 09:00 和纽约团队同步" --timezone America/New_York

# 以伦敦时区查看同一批日程
sc show --week --timezone Europe/London

# 以洛杉矶时区渲染周视图
sc render --view week --timezone America/Los_Angeles
```

如果事件跨时区后落到前一天或后一天，`show` / `render` / `stats` 会按目标时区重新归档到正确日期。

### 浏览器截图回退

`sc render` 默认优先使用 Playwright 自带 Chromium。若浏览器下载失败，现在会自动回退到系统里的 Chrome/Chromium。

也可以显式指定浏览器路径：

```bash
export SC_BROWSER_EXECUTABLE=/snap/bin/chromium
sc render --view week
```

### 刷新 Obsidian 关联

```bash
# 重新生成 daily note / 人物页 / 类别页 / 索引页
sc vault

# 或者使用 Go 包装后的命令
mycalender vault
```

推荐直接把 `data/` 目录当成 Obsidian vault 打开。刷新后会自动生成：

- `data/index.md` 总索引
- `data/events/YYYY/MM/DD.md` 的 daily note wiki link
- `data/people/*.md` 的相关日程链接
- `data/categories/*.md` 的类别聚合页

### 删除日程

```bash
sc delete evt_20260325_abc123
```

## 项目结构

```
mycalendar/
├── cmd/
│   └── mycalender/
│       └── main.go             # Go CLI 包装层（独立可编译）
├── go.mod
├── smart_calendar/
│   ├── cli.py                  # 命令行入口 (sc 命令)
│   ├── storage/
│   │   ├── event_store.py      # 日程 CRUD (Markdown + YAML frontmatter)
│   │   └── people_store.py     # 人物档案 CRUD
│   ├── parser/
│   │   └── date_parser.py      # 中文自然语言日期解析
│   ├── query/
│   │   ├── engine.py           # 按时间/类别/人物筛选
│   │   └── aggregator.py       # 类别聚合统计
│   ├── render/
│   │   ├── text_render.py      # Rich 终端文字输出
│   │   ├── calendar_render.py  # TOAST UI Calendar → PNG
│   │   ├── heatmap_render.py   # july 热力图
│   │   └── templates/
│   │       └── toast_ui.html   # TOAST UI Jinja2 模板
│   └── utils/
│       ├── config.py           # 配置加载
│       └── holidays.py         # 中国节假日封装
├── data/
│   ├── config.yml              # 类别定义 + 颜色配置
│   ├── index.md                # Obsidian vault 根索引
│   ├── events/                 # 日程文件 (YYYY/MM/DD.md)
│   └── people/                 # 人物档案 ({姓名}.md)
│   └── categories/             # 类别 note
├── tests/                      # pytest 单元测试
├── output/                     # 生成的图片
└── docs/
    └── design.md               # 设计文档
```

## 数据格式

### 日程文件 (`data/events/2026/03/25.md`)

```yaml
---
events:
  - id: "evt_20260325_abc123"
    time: "14:00-15:30"
    title: "项目进度会"
    category: "会议"
    timezone: "Asia/Shanghai"
    participants: ["张总", "李经理"]
    location: "3楼会议室"
    notes: "准备好Q1数据"
    priority: "high"
---
```

刷新 vault 后，Markdown 正文里会自动生成 Obsidian wiki link，例如：

```markdown
# 2026-03-25

[[index|总览]] · [[events/index|日程索引]] · [[people/index|人物索引]]

## 日程
- [14:00-15:30] 项目进度会 ^evt_20260325_abc123
  - 类别: [[categories/会议|会议]]
  - 参与人: [[people/张总|张总]], [[people/李经理|李经理]]
```

### 人物档案 (`data/people/张总.md`)

```yaml
---
name: "张总"
role: "技术VP"
personality: ["果断", "注重效率"]
collaboration_tips: ["准备好数据", "发言简洁"]
contact: "zhang@example.com"
tags: ["管理层"]
---

自由格式的备忘笔记...
```

## 技术栈

| 库 | 用途 |
|----|------|
| `python-frontmatter` | Markdown + YAML 读写 |
| `dateparser` + `pendulum` | 中文自然语言日期解析 |
| `rich` | 终端彩色表格 |
| `@toast-ui/calendar` + `playwright` | 日历图 HTML → PNG |
| `july` + `matplotlib` | 频率热力图 |
| `chinese-calendar` | 中国节假日/调休判断 |
| `jinja2` | HTML 模板渲染 |

## 运行测试

```bash
pip install pytest
python -m pytest tests/ -v

# Go 包装层
go test ./...
```
