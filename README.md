# AutoClass SWJTU · 交大选课助手

面向西南交通大学本科教务选课系统（`yhxt.swjtu.edu.cn`）的本地选课工具。它把全校课表、已选课程、智能筛选、冲突排课、多线程抢课和余量报警放在同一个界面里；登录凭据只保存在你的电脑上。

[使用说明](使用说明.md) · [图文使用说明书](使用说明书.html) · [下载 Release](https://github.com/bzmdqz/auto-check-class-swjtu/releases/latest) · [MIT License](LICENSE)

> 仅供个人学习与效率工具使用。请遵守学校的选课规则，使用风险自负。

## 功能

| 模块 | 说明 |
| --- | --- |
| 01 总览 | 显示当前登录用户、选课阶段、已报课程、**我的课表**和今日课程。登录后按当前用户自动查询已报课程，不需要再手动输入姓名。 |
| 02 全校课表 | 搜索、分页浏览当前学期全部教学班；单独显示课程代码、教师活水评分、时间、名额和已选/已报标记，支持一键刷新评分。 |
| 03 智能筛选 | 排除与已选课程冲突、已满、已选/已报的课程；可按课程名称/代码、教师、课程类型、校区、开课学院、星期、节次、余量筛选，并显示课程代码与教师评分。 |
| 04 智能排课 | 默认勾选当前已选上的教学班，只从已勾选的教学班中排课：同一课程代码选一个教学班，列出所有互不冲突的组合，支持翻页预览、上一个/下一个预览和直接加入抢课队列。 |
| 05 抢课队列 | 1–64 线程、请求间隔范围、持续秒数、遇冲突/已满的处理、自动取消同课程代码的旧申请/已选课程、成功后重新核对课表。 |
| 06 余量报警 | 每 5 秒检查一次监控课程；有人退课、名额重新出现时产生提醒，并可直接自动抢课。 |
| 07 设置 | 账号密码 + 图形验证码登录，或直接粘贴 `ytoken` Cookie；密码登录拿到 `ytoken` 后自动回填 Cookie 输入框；配置线程、延迟、自动取消旧课、忽略时间冲突等。 |
| 新手向导 | 第一次打开自动弹出 7 步向导，介绍每个板块的用途和推荐操作；随时可以点右上角「新手向导」重看。 |

两种界面共用同一套后端能力：浏览器版使用 `webui/`，Qt 桌面版使用 `qt/` 并内置后端资源。

## 快速开始

### 下载 Release（推荐）

1. 打开 [最新 Release](https://github.com/bzmdqz/auto-check-class-swjtu/releases/latest)，下载 `AutoClassQt-win64-v1.5.zip` 并解压到可写目录。
2. 确认电脑上装有 **Python 3.10+**，并且 `python` 能在终端中直接运行。Qt 界面负责显示，后端仍由系统 Python 启动。
3. 双击 `AutoClassQt.exe`。首次启动会把内置后端释放到解压目录的 `runtime\backend`，并自动弹出 7 步新手向导。
4. 打开「07 设置」登录：可以用账号 + 密码 + 图形验证码获取 `ytoken`（会自动回填 Cookie 输入框），也可以粘贴浏览器 Cookie。
5. 登录后回「01 总览」查看我的课表；进入「02 全校课表」勾选课程，再到「04 智能排课」生成方案并加入「05 抢课队列」。

第一次使用可以跟着自动弹出的「新手向导」走一遍；之后想重看，点页面右上角「新手向导」。更完整的图文步骤见 [使用说明书.html](使用说明书.html)。

### 从源码运行网页版

需要 Python 3.10+，不需要安装第三方 Python 包。

```bash
python app.py
```

浏览器会自动打开 `http://127.0.0.1:8765`。可选参数：`--port 8765`、`--host 127.0.0.1`、`--no-browser`。

也可以双击根目录的 `启动网页版.bat`，或运行 Qt 构建产物 `qt/build/AutoClassQt.exe`（`启动抢课台.bat`）。

## 数据与登录

- **账号密码登录**：设置页向学校登录接口提交账号、密码和图形验证码，换取 `ytoken`。程序不保存账号和密码。
- **Cookie 登录**：在浏览器登录后复制 `ytoken=...`，或整串 `Cookie` 请求头内容。
- **登录后的自动同步**：程序按当前 Cookie 对应的用户拉取学生信息、已报课程和课表，自动填充「我的课表」和「已报上的课」。课程代码相同的教学班会按「已选」标记；进入智能排课时，这些已选上的教学班会默认勾选，同时保留用户原有的勾选。
- **离线快照**：仓库自带 2026-2027 第 2 学期的公开课表快照，首次打开即可在 02 搜索，03/04 也能直接筛选和排课。快照文件是：
  - `data/all_courses_126.json`
  - `data/course_schedule_126.json`
- **教师活水评分**：02/03/04/05/06 与总览课表的教师列显示 `活水 x.x（n）`。评分来自 [活水](https://api.huoshui.org) 的公开教师评价，按每位教师所有课程的 `reviewCount` 加权平均；没有评价的教师只显示姓名。仓库附带一份 `data/huoshui_teachers.json` 公开快照，可在 `02 · 全校课表` 点「刷新活水评分」重新拉取。
- **热读取**：登录后、选课窗口开放或页面轮询发现可以选课时，后端会在后台重新拉取当前学期课表与名额；接口成功后自动切换到实时数据，失败则继续使用离线快照或最近缓存。
- **本地数据**：`data/user_state.json`、`data/student_126.json`、`data/my_courses_126.json`、`data/preferred_126.json`、`data/capacity_126.json`、`data/parameters_126.json`、`logs/` 只留在本机，均被 `.gitignore` 排除，也不会进入 Release 包。

> `ytoken` 等同于登录凭据。不要把带有 Cookie 的截图、日志或 `data/user_state.json` 发给别人。

## 抢课与余量报警

- 抢课队列里的每个教学班可以单独启用/停用。多线程 worker 会按设定的延迟范围发送选课请求。
- 开始抢课前，若队列中的教学班与当前**已申请或已选中**的课程同属一个课程代码，会先取消旧课程，再抢新的教学班。
- 选课请求返回成功还不算结束：程序会重新拉取课表确认，确认已选中才把队列标记为「已选上」；重复选课、已满、未到时间等失败会如实显示。
- 状态轮询、后台抓取和抢课成功回调可以同时运行；成功回调在引擎锁外触发，后台状态接口不会和抢课线程互相等待。
- 余量报警支持把课程加入监控；名额从 0 变为有余额时产生提醒。开启「自动抢课」后，提醒触发时同样会先处理同代码旧课，再自动抢新教学班。

## 目录结构

```text
auto_class/
├─ app.py                  # 本地 HTTP 服务与 API
├─ core.py                 # 选课客户端、筛选、排课、抢课引擎
├─ webui/                  # 浏览器界面（HTML / CSS / JS）
├─ qt/
│  ├─ main.cpp             # Qt 6 Widgets 桌面界面
│  ├─ CMakeLists.txt
│  └─ backend.qrc          # 内嵌后端与离线数据
├─ tests/test_core.py      # 单元测试
├─ data/
│  ├─ all_courses_126.json
│  ├─ course_schedule_126.json
│  └─ huoshui_teachers.json
├─ 使用说明.md             # 文字版操作手册（发布包内含）
├─ 使用说明书.html         # 本地截图版图文说明书
├─ docs/manual/images/      # 说明书截图
├─ 启动抢课台.bat
├─ 启动网页版.bat
├─ README.md
├─ LICENSE
└─ .gitignore
```

## 开发与测试

```bash
python -m unittest discover -s tests -v
python -m py_compile app.py core.py
node --check webui/app.js
```

当前测试集覆盖选课客户端请求、冲突筛选、排课、自动取消、队列状态、登录接口、活水评分、占用课表去重与并发安全等 30 个用例。

重新构建 Qt 界面（Windows，Qt 6 + MinGW + CMake + Ninja）：

```bash
cmake -S qt -B qt/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="<Qt安装目录>/6.11.1/mingw_64"
cmake --build qt/build
windeployqt qt/build/AutoClassQt.exe
```

`qt/backend.qrc` 会把 `app.py`、`core.py`、`webui/` 和离线课表 / 活水快照编进可执行文件；Qt 首次启动时解压到本地后端目录。

## 隐私与提交清单

提交前请确认：

- 不提交 `data/` 下除两份离线快照以外的 JSON；
- 不提交 `logs/`、`qt/build/`、`*.zip`、`__pycache__/`；
- 不提交 `user_state.json`、`student_126.json`、`my_courses_126.json`、`preferred_126.json`、`capacity_126.json`、`parameters_126.json`；
- 截图和日志中不包含 Cookie、`ytoken`、账号密码。

## 免责声明

本项目与西南交通大学官方无关，按现状提供，不保证接口长期可用或选课结果。请合理设置线程数与请求间隔，避免给学校系统造成压力。使用本项目产生的一切后果由使用者自行承担。

## License

[MIT](LICENSE)
