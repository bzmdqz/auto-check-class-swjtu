#include <QApplication>
#include <QMainWindow>
#include <QWidget>
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QGridLayout>
#include <QFormLayout>
#include <QLabel>
#include <QPushButton>
#include <QLineEdit>
#include <QComboBox>
#include <QSpinBox>
#include <QCheckBox>
#include <QTableWidget>
#include <QHeaderView>
#include <QTabWidget>
#include <QListWidget>
#include <QPlainTextEdit>
#include <QTextBrowser>
#include <QFrame>
#include <QTimer>
#include <QEventLoop>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <QNetworkAccessManager>
#include <QNetworkRequest>
#include <QNetworkReply>
#include <QTcpServer>
#include <QHostAddress>
#include <QUrlQuery>
#include <QUrl>
#include <QMessageBox>
#include <QDialog>
#include <QStatusBar>
#include <QProcess>
#include <QStandardPaths>
#include <QDir>
#include <QFileInfo>
#include <QFile>
#include <QCoreApplication>
#include <QCommandLineParser>
#include <QDesktopServices>
#include <QLocale>
#include <QSignalBlocker>
#include <QDate>
#include <QThread>
#include <QSet>
#include <QVector>
#include <QByteArray>
#include <QPixmap>
#include <QSystemTrayIcon>
#include <QStyle>
#include <algorithm>

static const char *APP_QSS = R"QSS(
* { font-family: "Microsoft YaHei UI", "Segoe UI"; font-size: 13px; color: #1a2337; }
QMainWindow, QWidget#Root { background: #f2f5f9; }
QFrame#TopBar { background: #101a2c; border: none; }
QLabel#BrandMark { background: #a51c30; color: white; border-radius: 12px; font-size: 22px; font-weight: 800; }
QLabel#BrandName { color: white; font-size: 22px; font-weight: 800; }
QLabel#BrandSub { color: #93a2bd; font-size: 11px; }
QLabel#Chip { background: #1c2a42; color: #cfd9ea; border-radius: 12px; padding: 5px 12px; font-size: 12px; }
QLabel#ChipOk { background: #123a2f; color: #7adbb3; border-radius: 12px; padding: 5px 12px; font-size: 12px; }
QLabel#ChipWarn { background: #4a2a18; color: #ffbe7d; border-radius: 12px; padding: 5px 12px; font-size: 12px; }
QTabWidget::pane { border: none; background: #f2f5f9; top: -1px; }
QTabBar::tab { background: transparent; color: #6c778c; padding: 10px 20px; font-size: 14px; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: #a51c30; font-weight: 700; border-bottom: 2px solid #a51c30; }
QTabBar::tab:hover { color: #a51c30; }
QFrame#Card { background: #ffffff; border: 1px solid #e3e8f0; border-radius: 12px; }
QLabel#H1 { font-size: 26px; font-weight: 800; color: #101a2c; }
QLabel#H2 { font-size: 18px; font-weight: 700; color: #101a2c; }
QLabel#Muted { color: #6c778c; font-size: 12px; }
QLabel#StatValue { font-size: 30px; font-weight: 800; color: #101a2c; }
QLabel#StatValueRed { font-size: 30px; font-weight: 800; color: #a51c30; }
QLabel#StatLabel { color: #6c778c; font-size: 12px; }
QLabel#Body { font-size: 13px; }
QPushButton { background: #a51c30; color: #ffffff; border: 1px solid #a51c30; border-radius: 8px; padding: 7px 14px; font-weight: 600; }
QPushButton:hover { background: #8b1727; }
QPushButton:disabled { background: #c8cfdc; color: #eef1f6; border-color: #c8cfdc; }
QPushButton#Secondary { background: #ffffff; color: #1a2337; border: 1px solid #cbd5e3; }
QPushButton#Secondary:hover { color: #a51c30; border-color: #a51c30; }
QPushButton#Ghost { background: transparent; color: #a51c30; border: none; padding: 2px 6px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextBrowser, QListWidget {
    background: #ffffff; border: 1px solid #cdd6e3; border-radius: 8px; padding: 5px 8px; selection-background-color: #f3d9de; selection-color: #1a2337;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QListWidget:focus { border: 1px solid #a51c30; }
QTableWidget { background: #ffffff; alternate-background-color: #f7f9fc; gridline-color: #e8edf5; border: none; selection-background-color: #f3e4e8; selection-color: #1a2337; }
QHeaderView::section { background: #f2f5f9; border: none; border-bottom: 1px solid #dbe2ed; padding: 7px 5px; font-weight: 600; color: #58627a; }
QScrollBar:vertical { background: #f0f3f8; width: 10px; border-radius: 5px; }
QScrollBar::handle:vertical { background: #c7d2e2; border-radius: 5px; min-height: 20px; }
QCheckBox { spacing: 6px; }
QLabel#Success { color: #177c54; }
QLabel#Warn { color: #a66a10; }
)QSS";

static QString jstr(const QJsonValue &v)
{
    if (v.isString()) return v.toString();
    if (v.isBool()) return v.toBool() ? QStringLiteral("是") : QStringLiteral("否");
    if (v.isDouble()) {
        double d = v.toDouble();
        if (qFuzzyCompare(d + 1.0, qRound(d) + 1.0)) return QString::number(qRound(d));
        return QString::number(d);
    }
    return QString();
}

static int jint(const QJsonValue &v)
{
    if (v.isDouble()) return v.toInt();
    return v.toString().toInt();
}

static QString teacherLabel(const QJsonObject &o)
{
    QString s = o.value(QStringLiteral("staffName")).toString();
    const QJsonValue score = o.value(QStringLiteral("huoshuiScore"));
    if (s.isEmpty() || !score.isDouble()) return s;
    s += QStringLiteral(" · 活水 %1").arg(score.toDouble(), 0, 'f', 1);
    const int reviews = o.value(QStringLiteral("huoshuiReviews")).toInt();
    if (reviews > 0) s += QStringLiteral("（%1）").arg(reviews);
    return s;
}

static QString timetableHtml(const QJsonArray &solidRows, const QJsonArray &dashedRows = QJsonArray(), const QString &nowText = QString())
{
    struct BlockDef { int day; int start; int end; QString html; bool dashed; };
    QVector<BlockDef> blocks;
    auto addRows = [&blocks](const QJsonArray &rows, bool dashed) {
        for (const auto &rv : rows) {
            QJsonObject o = rv.toObject();
            QJsonArray bs = o.value(QStringLiteral("blocks")).toArray();
            if (bs.isEmpty() && o.contains(QStringLiteral("day"))) bs.append(o);
            for (const auto &bv : bs) {
                QJsonObject b = bv.toObject();
                QString name = o.value(QStringLiteral("courseName")).toString();
                if (name.isEmpty()) name = o.value(QStringLiteral("name")).toString();
                QString staff = teacherLabel(o);
                QString room = b.value(QStringLiteral("room")).toString();
                QString title = o.value(QStringLiteral("teachId")).toString() + QStringLiteral(" ") + name + (staff.isEmpty() ? QString() : QStringLiteral("（") + staff + QStringLiteral("）"));
                QString style = dashed ? QStringLiteral("background:#fff5f6;")
                                       : QStringLiteral("background:#ffffff;");
                QString html = QStringLiteral("<div style='%1 padding:1px 3px; margin:0;'><b>%2</b><br/><span style='font-size:11px;color:#52607a;'>地点: %3</span></div>")
                    .arg(style, title.toHtmlEscaped(), room.toHtmlEscaped());
                blocks.append(BlockDef{b.value(QStringLiteral("day")).toInt(), b.value(QStringLiteral("start")).toInt(), b.value(QStringLiteral("end")).toInt(), html, dashed});
            }
        }
    };
    addRows(solidRows, false);
    addRows(dashedRows, true);

    QVector<QSet<int>> cover(14);
    for (int i = 0; i < blocks.size(); ++i) {
        int s = qMax(1, blocks[i].start), e = qMin(13, blocks[i].end);
        for (int p = s; p <= e; ++p) cover[p].insert(i);
    }
    QVector<QVector<int>> span(8, QVector<int>(14, 0));
    QVector<QVector<char>> covered(8, QVector<char>(14, 0));
    QVector<QVector<QString>> cell(8, QVector<QString>(14));
    QVector<QVector<QString>> cellStyle(8, QVector<QString>(14));
    for (int d = 1; d <= 7; ++d) {
        int p = 1;
        while (p <= 13) {
            QSet<int> cur;
            for (int i = 0; i < blocks.size(); ++i) if (blocks[i].day == d && blocks[i].start <= p && blocks[i].end >= p) cur.insert(i);
            int q = p;
            while (q < 13) {
                QSet<int> next;
                for (int i = 0; i < blocks.size(); ++i) if (blocks[i].day == d && blocks[i].start <= q + 1 && blocks[i].end >= q + 1) next.insert(i);
                if (next != cur) break;
                ++q;
            }
            if (!cur.isEmpty()) {
                QString html;
                for (int i : cur) html += blocks[i].html;
                cell[d][p] = html; span[d][p] = q - p + 1;
                bool hasDashed = false;
                for (int i : cur) if (blocks[i].dashed) hasDashed = true;
                cellStyle[d][p] = hasDashed ? QStringLiteral("border:1px dashed #a51c30;") : QStringLiteral("border:1px solid #6b8fb3;");
                for (int k = p; k <= q; ++k) covered[d][k] = 1;
            }
            p = q + 1;
        }
    }

    QStringList wd{ QStringLiteral("星期一"), QStringLiteral("星期二"), QStringLiteral("星期三"), QStringLiteral("星期四"), QStringLiteral("星期五"), QStringLiteral("星期六"), QStringLiteral("星期日") };
    QDate day = QDate::fromString(nowText.left(10), Qt::ISODate);
    if (!day.isValid()) day = QDate::currentDate();
    day = day.addDays(1 - day.dayOfWeek());
    QString out = QStringLiteral("<table width='100%' cellspacing='0' cellpadding='2' style='border-collapse:collapse; font-size:12px;'>");
    out += QStringLiteral("<tr><td align='center' width='26' style='border:1px solid #d9e1ec; background:#eef2f8; color:#58627a;'>节</td>");
    for (int d = 1; d <= 7; ++d)
        out += QStringLiteral("<td align='center' style='border:1px solid #d9e1ec; background:#eef2f8;'><b>%1</b><br/><span style='font-size:10px;color:#6c778c;'>%2</span></td>").arg(wd.at(d - 1), day.addDays(d - 1).toString(QStringLiteral("yyyy-MM-dd")));
    out += QStringLiteral("</tr>");
    for (int p = 1; p <= 13; ++p) {
        out += QStringLiteral("<tr><td align='center' style='border:1px solid #d9e1ec; background:#f7f9fc; color:#58627a;'>%1</td>").arg(p);
        for (int d = 1; d <= 7; ++d) {
            if (span[d][p] > 0)
                out += QStringLiteral("<td rowspan='%1' valign='top' style='%2'>%3</td>").arg(span[d][p]).arg(cellStyle[d][p]).arg(cell[d][p]);
            else if (!covered[d][p])
                out += QStringLiteral("<td style='border:1px solid #d9e1ec;'>&nbsp;</td>");
        }
        out += QStringLiteral("</tr>");
    }
    out += QStringLiteral("</table>");
    return out;
}

static void showGuideDialog(QWidget *parent)
{
    const QStringList labels = {
        QStringLiteral("01 总览"), QStringLiteral("02 全校课表"), QStringLiteral("03 智能筛选"),
        QStringLiteral("04 智能排课"), QStringLiteral("05 抢课队列"), QStringLiteral("06 余量报警"),
        QStringLiteral("07 设置")
    };
    const QStringList titles = {
        QStringLiteral("01 总览 · 先看全局"), QStringLiteral("02 全校课表 · 查课和老师"),
        QStringLiteral("03 智能筛选 · 挑出不冲突的课"), QStringLiteral("04 智能排课 · 组合不冲突的方案"),
        QStringLiteral("05 抢课队列 · 设参数并发请求"), QStringLiteral("06 余量报警 · 盯退课名额"),
        QStringLiteral("07 设置 · 登录并保存偏好")
    };
    const QStringList subtitles = {
        QStringLiteral("这里汇总全校教学班、可选课程和你的已报课程。登录后会自动生成「我的课表」，并显示当前身份与选课阶段。"),
        QStringLiteral("浏览当前学期的全部教学班，支持按课程名、教师、课号或教学班搜索。内置离线快照，首次打开就能查；登录后可拉取最新课表。"),
        QStringLiteral("结合你的已选课表，按条件筛出还能选的教学班。默认只看「智能可选」：没有时间冲突、没有同代码已申请 / 已选，且有余量。"),
        QStringLiteral("只从你在「智能筛选」勾选的教学班里排课，同一课程代码的多个教学班每套方案只选一个。方案只表示时间不冲突、名额未满，最终以学校系统结果为准。"),
        QStringLiteral("对队列里启用的教学班发送多线程选课请求。请求返回成功后会重新核对课表，确认选中才标记为「已成功」；是否选上以学校系统为准。"),
        QStringLiteral("关注想蹲的教学班。登录后后台每 5 秒检查一次，出现退课名额会生成提醒；有余量时会按抢课队列规则尝试自动选上，同课程代码的旧课会先退掉。"),
        QStringLiteral("用学号、密码和验证码换取登录凭据，或直接粘贴浏览器里的 Cookie。登录凭据只保存在本机，不会上传到第三方。")
    };
    const QStringList bodies = {
        QStringLiteral("<ul><li>看四张统计卡片：全校教学班、智能筛选可选、已申请、已选上</li><li>在「当前身份」「选课窗口」确认登录状态和选课阶段</li><li>在「我的课表」按周查看已报课程</li><li>用「拉取全校课表」「刷新名额」更新数据，刷新名额约需 30 秒</li></ul><p><b>推荐操作：</b>点「验证登录态」检查登录；若尚未登录，按提示到「07 设置」完成登录，再回来点「刷新名额」。</p>"),
        QStringLiteral("<ul><li>搜索课程名、教师、课号或教学班，按课程类型、校区过滤</li><li>查看课程代码、学分、时间地点和剩余 / 总容量</li><li>教师列显示「活水」评分，点「刷新活水评分」可更新</li><li>每行可直接点「＋ 加入队列」或「关注余量」</li></ul><p><b>推荐操作：</b>在搜索框输入课程名或课程代码，点「搜索」；想拿最新全校数据时点「重新拉取全校课表」。</p>"),
        QStringLiteral("<ul><li>按课程名 / 代码、老师、课程类型、学院、星期和名额筛选</li><li>勾选「专业当学期必修课（优选班）」只看培养方案内的课</li><li>用「可选 + 冲突（可强选）」查看冲突课，用「已满」「全部课程」扩大范围</li><li>勾选要修的教学班，顶部会显示「已勾选 N 门」</li></ul><p><b>推荐操作：</b>选好筛选条件后点「筛选」，勾选目标教学班，再点「去智能排课 →」。</p>"),
        QStringLiteral("<ul><li>查看「① 已勾选的教学班」，可点「← 去智能筛选勾选」调整</li><li>点「开始智能排课 →」生成方案，每页 20 套，可翻页查看</li><li>用「预览此方案」或「← 上一个方案 / 下一个方案 →」对照课表：实线是已选，虚线是方案</li><li>选好方案后点「可抢教学班加入队列」；「清空已选」只清勾选和方案，不影响已提交申请和队列</li></ul><p><b>推荐操作：</b>点「开始智能排课 →」，翻看几套方案后，在目标方案上点「可抢教学班加入队列」。</p>"),
        QStringLiteral("<ul><li>调整线程数（1–64）、延迟最小 / 最大（ms）、持续秒数（0 表示不限）</li><li>按需勾选「忽略时间冲突」「全部成功即停」「抢课前自动取消旧申请」</li><li>每门课可单独勾选「参与」，也可点「移除」移出队列，移除不等于取消申请</li><li>在「抢课日志」查看每次请求的结果</li></ul><p><b>推荐操作：</b>确认队列和参数后点「▶ 开始抢课」；需要提前结束点「■ 停止」，已提交的申请不会自动撤销。</p>"),
        QStringLiteral("<ul><li>输入教学班 ID 或课程名，点「添加关注」</li><li>在「正在关注」查看余量和申请 / 已选人数，可点「取消关注」</li><li>点「开启浏览器通知」接收退课提醒，也可点「立即检查」马上查一次</li><li>提醒显示在「退课提醒」，点「全部已读」清除未读数</li></ul><p><b>推荐操作：</b>先在「02 全校课表」或「03 智能筛选」的课程行点「关注余量」，回到本页点「开启浏览器通知」，需要时点「立即检查」。</p>"),
        QStringLiteral("<ul><li>在「账号密码登录」点「获取验证码」，填好验证码后点「登录」</li><li>也可粘贴 Cookie，点「保存 Cookie 并验证登录」</li><li>在「抢课 / 队列默认参数」调整线程、延迟等，点「保存设置」</li><li>在「数据快照」查看课表、名额和活水评分的更新时间</li></ul><p><b>推荐操作：</b>首次使用点「获取验证码」，输入图中字符后点「登录」；登录成功后回「01 总览」查看「我的课表」。</p>")
    };

    QDialog dlg(parent);
    dlg.setWindowTitle(QStringLiteral("新手向导 · 7 个板块"));
    dlg.resize(900, 590);
    dlg.setStyleSheet(QStringLiteral("QDialog { background: #f4f7fb; } QListWidget { background: #ffffff; border: 1px solid #e3e8f0; border-radius: 10px; padding: 6px; } QListWidget::item { padding: 10px 8px; border-radius: 7px; } QListWidget::item:selected { background: #fff2f4; color: #8c172c; font-weight: 700; }"));
    auto *root = new QVBoxLayout(&dlg);
    root->setContentsMargins(20, 18, 20, 16);
    root->setSpacing(12);
    auto *head = new QHBoxLayout();
    auto *brand = new QLabel(QStringLiteral("新手向导"));
    brand->setObjectName(QStringLiteral("H1"));
    auto *tip = new QLabel(QStringLiteral("第一次使用？跟着 7 个板块走一遍。随时可以点右上角「新手向导」再看。"));
    tip->setStyleSheet(QStringLiteral("color:#667085;"));
    head->addWidget(brand);
    head->addWidget(tip);
    head->addStretch();
    auto *close = new QPushButton(QStringLiteral("关闭"));
    close->setObjectName(QStringLiteral("Ghost"));
    head->addWidget(close);
    root->addLayout(head);

    auto *body = new QHBoxLayout();
    body->setSpacing(16);
    auto *steps = new QListWidget();
    steps->setFixedWidth(190);
    steps->addItems(labels);
    body->addWidget(steps);
    auto *right = new QVBoxLayout();
    right->setSpacing(8);
    auto *title = new QLabel();
    title->setStyleSheet(QStringLiteral("font-size: 22px; font-weight: 700; color: #101a2c;"));
    auto *sub = new QLabel();
    sub->setWordWrap(true);
    sub->setStyleSheet(QStringLiteral("color: #667085; font-size: 13px;"));
    auto *text = new QTextBrowser();
    text->setOpenExternalLinks(false);
    auto *progress = new QLabel();
    progress->setStyleSheet(QStringLiteral("color:#7b8798;"));
    right->addWidget(title);
    right->addWidget(sub);
    right->addWidget(text, 1);
    right->addWidget(progress);
    body->addLayout(right, 1);
    root->addLayout(body, 1);

    auto *foot = new QHBoxLayout();
    auto *skip = new QPushButton(QStringLiteral("跳过"));
    skip->setObjectName(QStringLiteral("Secondary"));
    foot->addWidget(skip);
    foot->addStretch();
    auto *prev = new QPushButton(QStringLiteral("上一步"));
    prev->setObjectName(QStringLiteral("Secondary"));
    auto *next = new QPushButton(QStringLiteral("下一步"));
    foot->addWidget(prev);
    foot->addWidget(next);
    root->addLayout(foot);

    QObject::connect(steps, &QListWidget::currentRowChanged, &dlg, [&](int row) {
        if (row < 0) return;
        title->setText(titles.at(row));
        sub->setText(subtitles.at(row));
        text->setHtml(bodies.at(row));
        progress->setText(QStringLiteral("第 %1 / %2 步").arg(row + 1).arg(labels.size()));
        prev->setEnabled(row > 0);
        next->setText(row == labels.size() - 1 ? QStringLiteral("完成并开始使用") : QStringLiteral("下一步"));
    });
    QObject::connect(prev, &QPushButton::clicked, &dlg, [&]() { steps->setCurrentRow(qMax(0, steps->currentRow() - 1)); });
    QObject::connect(next, &QPushButton::clicked, &dlg, [&]() {
        if (steps->currentRow() < labels.size() - 1) steps->setCurrentRow(steps->currentRow() + 1);
        else dlg.accept();
    });
    QObject::connect(skip, &QPushButton::clicked, &dlg, &QDialog::reject);
    QObject::connect(close, &QPushButton::clicked, &dlg, &QDialog::reject);
    steps->setCurrentRow(0);
    dlg.exec();
}

class MainWindow : public QMainWindow
{
public:
    MainWindow(const QString &apiBase, bool useExternalApi);
    ~MainWindow() override;

    void goTab(int n) { if (tabs && n >= 0 && n < tabs->count()) tabs->setCurrentIndex(n); }
    bool ensureBackend();
    void loadAllInitial() { refreshState(); loadCatalog(1); loadFilter(); loadPlanNames(); }
    void setFilterForShot(const QString &text, const QString &seat) {
        filterName->setText(text);
        int si = filterSeat->findData(seat);
        if (si >= 0) filterSeat->setCurrentIndex(si);
        renderFilterView();
    }
    void pickFirstConflictForShot() {
        for (int r = 0; r < filterTable->rowCount(); ++r) {
            if (filterTable->item(r, 9) && filterTable->item(r, 9)->text().contains(QStringLiteral("可强选"))) {
                if (auto *cb = qobject_cast<QCheckBox *>(filterTable->cellWidget(r, 0))) { cb->setChecked(true); break; }
            }
        }
    }
    QString api;
    bool apiExplicit = false;
    bool autoTour = true;

private:
    QNetworkAccessManager *net = nullptr;
    QTimer *pollTimer = nullptr;
    QJsonObject state;
    QProcess *ownedBackend = nullptr;
    bool facetsLoaded = false;
    bool settingsLoaded = false;
    bool populatingQueue = false;
    bool httpBusy = false;
    QString lastQueueKey;
    int catalogPage = 1;
    int catalogTotal = 0;

    QLabel *chipTerm = nullptr;
    QLabel *chipLogin = nullptr;
    QLabel *backendChip = nullptr;
    QTabWidget *tabs = nullptr;

    QLabel *statCatalog = nullptr, *statEligible = nullptr, *statApplied = nullptr, *statSelected = nullptr;
    QLabel *statCatalogSub = nullptr, *statEligibleSub = nullptr, *statAppliedSub = nullptr, *statSelectedSub = nullptr;
    QLabel *identityBody = nullptr, *windowBody = nullptr, *timetableTitle = nullptr;
    QTextBrowser *timetableText = nullptr;

    QLineEdit *catalogSearch = nullptr;
    QComboBox *catalogType = nullptr, *catalogCampus = nullptr;
    QLabel *catalogSummary = nullptr, *catalogPageInfo = nullptr;
    QLabel *huoshuiSummary = nullptr;
    QTableWidget *catalogTable = nullptr;
    QPushButton *catalogPrev = nullptr, *catalogNext = nullptr;

    QLabel *filterSummary = nullptr;
    QLineEdit *filterName = nullptr, *filterTeacher = nullptr;
    QComboBox *filterSeat = nullptr, *filterType = nullptr, *filterCollege = nullptr, *filterDay = nullptr;
    QCheckBox *filterRequired = nullptr;
    QLabel *filterPickCount = nullptr;
    QPushButton *filterToPlan = nullptr;
    QTableWidget *filterTable = nullptr;
    QJsonArray filterAll;
    QStringList pickedIds;
    bool populatingFilter = false;

    QLabel *planPickedLabel = nullptr;
    QListWidget *planPickedList = nullptr;
    QLabel *planTimetableTitle = nullptr;
    QTextBrowser *planTimetable = nullptr;
    QTextBrowser *planResult = nullptr;
    QComboBox *planChoice = nullptr;
    QPushButton *planAddBtn = nullptr;
    QLabel *planPageInfo = nullptr;
    QPushButton *planPrevBtn = nullptr, *planNextBtn = nullptr;
    QPushButton *planStepPrev = nullptr, *planStepNext = nullptr;
    QStringList requirements;
    QJsonArray lastSolutions;
    int planOffset = 0, planLimit = 20, planTotal = 0;
    int planPreview = -1;

    QTableWidget *queueTable = nullptr;
    QLabel *queueSummary = nullptr, *grabState = nullptr, *grabStats = nullptr;
    QSpinBox *spinThreads = nullptr, *spinDelayMin = nullptr, *spinDelayMax = nullptr, *spinDuration = nullptr;
    QCheckBox *chkIgnore = nullptr, *chkStopAll = nullptr;
    QPlainTextEdit *logBox = nullptr;
    QPushButton *startBtn = nullptr, *stopBtn = nullptr;

    QPlainTextEdit *cookieEdit = nullptr;
    QLabel *settingsMsg = nullptr;
    QLineEdit *loginUser = nullptr, *loginPass = nullptr, *loginCode = nullptr;
    QLabel *captchaLabel = nullptr, *loginPwdMsg = nullptr;
    QString loginUuid, loginSalt;
    QLineEdit *watchQuery = nullptr;
    QTableWidget *watchTable = nullptr;
    QTextBrowser *alertBox = nullptr;
    QLabel *watchSummary = nullptr, *watchStateLabel = nullptr;
    QSystemTrayIcon *tray = nullptr;
    int lastAlertId = -1;
    bool wasFetching = false;
    bool wasHuoshuiRunning = false;
    bool tourChecked = false;

    QJsonObject httpJson(const QString &path, const QString &method = QStringLiteral("GET"),
                         const QJsonObject &body = QJsonObject(), int timeoutMs = 30000);
    void loadLoginCode();
    void passwordLogin();
    void renderWatch();
    void refreshState();
    void applyState();
    void loadCatalog(int page = 1);
    void loadFilter();
    void renderFilterView();
    void syncPickedViews();
    void renderPlanTimetable();
    void loadPlanPage(int offset, int previewIndex = 0);
    void loadPlanNames();
    void saveSettings(bool includeCookie);
    void startGrab();
    QString queueStateText(const QString &s);
    void fillQueueTable(const QJsonArray &arr);
};

MainWindow::MainWindow(const QString &apiBase, bool useExternalApi) : api(apiBase), apiExplicit(useExternalApi)
{
    while (api.endsWith('/')) api.chop(1);
    net = new QNetworkAccessManager(this);
    setWindowTitle(QStringLiteral("交大抢课台 · Qt 桌面版"));
    resize(1440, 940);
    setMinimumSize(1180, 760);

    auto *root = new QWidget(this);
    root->setObjectName(QStringLiteral("Root"));
    setCentralWidget(root);
    auto *rootLay = new QVBoxLayout(root);
    rootLay->setContentsMargins(0, 0, 0, 0);
    rootLay->setSpacing(0);

    // ---------- 顶部栏 ----------
    auto *top = new QFrame(root);
    top->setObjectName(QStringLiteral("TopBar"));
    top->setFixedHeight(70);
    auto *topLay = new QHBoxLayout(top);
    topLay->setContentsMargins(22, 10, 22, 10);
    topLay->setSpacing(10);
    auto *mark = new QLabel(QStringLiteral("交"));
    mark->setObjectName(QStringLiteral("BrandMark"));
    mark->setFixedSize(42, 42);
    mark->setAlignment(Qt::AlignCenter);
    topLay->addWidget(mark);
    auto *brandBox = new QVBoxLayout();
    brandBox->setSpacing(0);
    auto *brandName = new QLabel(QStringLiteral("交大抢课台 · Qt"));
    brandName->setObjectName(QStringLiteral("BrandName"));
    auto *brandSub = new QLabel(QStringLiteral("SWJTU · 选课 / 排课 / 抢课  |  本地桌面端"));
    brandSub->setObjectName(QStringLiteral("BrandSub"));
    brandBox->addWidget(brandName);
    brandBox->addWidget(brandSub);
    topLay->addLayout(brandBox);
    topLay->addStretch();
    backendChip = new QLabel(QStringLiteral("本地服务"));
    backendChip->setObjectName(QStringLiteral("Chip"));
    chipTerm = new QLabel(QStringLiteral("—"));
    chipTerm->setObjectName(QStringLiteral("Chip"));
    chipLogin = new QLabel(QStringLiteral("未验证登录态"));
    chipLogin->setObjectName(QStringLiteral("ChipWarn"));
    topLay->addWidget(backendChip);
    topLay->addWidget(chipTerm);
    topLay->addWidget(chipLogin);
    auto *guideBtn = new QPushButton(QStringLiteral("新手向导"));
    guideBtn->setObjectName(QStringLiteral("Secondary"));
    guideBtn->setToolTip(QStringLiteral("重新查看 7 个板块的新手向导"));
    topLay->addWidget(guideBtn);
    connect(guideBtn, &QPushButton::clicked, this, [this]() {
        showGuideDialog(this);
        state.insert(QStringLiteral("tourSeen"), true);
        QJsonObject empty;
        httpJson(QStringLiteral("/api/tour_seen"), QStringLiteral("POST"), empty);
    });
    rootLay->addWidget(top);

    tabs = new QTabWidget(this);
    tabs->setDocumentMode(true);
    tabs->setStyleSheet(QStringLiteral("QTabBar::tab { min-width: 100px; }"));
    rootLay->addWidget(tabs, 1);

    auto addPage = [this](QWidget *w, const QString &title) {
        auto *scroll = new QWidget();
        auto *lay = new QVBoxLayout(scroll);
        lay->setContentsMargins(26, 20, 26, 20);
        lay->setSpacing(14);
        lay->addWidget(w);
        tabs->addTab(scroll, title);
    };

    // ---------- 1 总览 ----------
    {
        auto *page = new QWidget();
        auto *lay = new QVBoxLayout(page);
        lay->setSpacing(14);

        auto *hi = new QLabel(QStringLiteral("把想上的课，排进这张课表。"));
        hi->setObjectName(QStringLiteral("H1"));
        lay->addWidget(hi);
        auto *sub = new QLabel(QStringLiteral("拉取全校课表 → 结合当前已选课表筛出可选课程 → 为要修的课智能排课 → 多线程抢课。"));
        sub->setObjectName(QStringLiteral("Muted"));
        lay->addWidget(sub);

        auto *stats = new QHBoxLayout();
        stats->setSpacing(12);
        auto makeStat = [&](const QString &label, QLabel *&val, QLabel *&subLabel, bool red) {
            auto *card = new QFrame();
            card->setObjectName(QStringLiteral("Card"));
            auto *vl = new QVBoxLayout(card);
            vl->setContentsMargins(18, 14, 18, 14);
            auto *l = new QLabel(label);
            l->setObjectName(QStringLiteral("StatLabel"));
            val = new QLabel(QStringLiteral("—"));
            val->setObjectName(red ? QStringLiteral("StatValueRed") : QStringLiteral("StatValue"));
            subLabel = new QLabel(QStringLiteral(""));
            subLabel->setObjectName(QStringLiteral("StatLabel"));
            vl->addWidget(l); vl->addWidget(val); vl->addWidget(subLabel);
            stats->addWidget(card, 1);
        };
        makeStat(QStringLiteral("全校教学班"), statCatalog, statCatalogSub, false);
        makeStat(QStringLiteral("智能筛选 · 可选"), statEligible, statEligibleSub, true);
        makeStat(QStringLiteral("已申请"), statApplied, statAppliedSub, false);
        makeStat(QStringLiteral("已选上"), statSelected, statSelectedSub, false);
        lay->addLayout(stats);

        auto *btns = new QHBoxLayout();
        auto *loginBtn = new QPushButton(QStringLiteral("验证登录态"));
        auto *fetchBtn = new QPushButton(QStringLiteral("拉取全校课表"));
        fetchBtn->setObjectName(QStringLiteral("Secondary"));
        auto *filterBtn = new QPushButton(QStringLiteral("刷新智能筛选"));
        filterBtn->setObjectName(QStringLiteral("Secondary"));
        auto *capBtn = new QPushButton(QStringLiteral("刷新名额"));
        capBtn->setObjectName(QStringLiteral("Secondary"));
        btns->addWidget(loginBtn); btns->addWidget(fetchBtn); btns->addWidget(capBtn); btns->addWidget(filterBtn); btns->addStretch();
        lay->addLayout(btns);
        connect(loginBtn, &QPushButton::clicked, this, [this]() { tabs->setCurrentIndex(6); });
        connect(fetchBtn, &QPushButton::clicked, this, [this]() {
            QJsonObject b;
            auto r = httpJson(QStringLiteral("/api/courses/fetch"), QStringLiteral("POST"), b);
            statusBar()->showMessage(r.value(QStringLiteral("ok")).toBool() ? QStringLiteral("已开始拉取全校课表…") : r.value(QStringLiteral("error")).toString());
            refreshState();
        });
        connect(filterBtn, &QPushButton::clicked, this, [this]() { loadFilter(); tabs->setCurrentIndex(2); });
        connect(capBtn, &QPushButton::clicked, this, [this]() {
            QJsonObject b;
            auto r = httpJson(QStringLiteral("/api/capacity/fetch"), QStringLiteral("POST"), b);
            statusBar()->showMessage(r.value(QStringLiteral("ok")).toBool() ? QStringLiteral("已开始刷新名额（约 30 秒）…") : r.value(QStringLiteral("error")).toString());
            refreshState();
        });

        auto *cardsRow = new QHBoxLayout();
        cardsRow->setSpacing(12);
        auto *idCard = new QFrame(); idCard->setObjectName(QStringLiteral("Card"));
        auto *idLay = new QVBoxLayout(idCard); idLay->setContentsMargins(18, 12, 18, 12);
        auto *idTitle = new QLabel(QStringLiteral("当前身份")); idTitle->setObjectName(QStringLiteral("H2"));
        identityBody = new QLabel(QStringLiteral("—")); identityBody->setObjectName(QStringLiteral("Body")); identityBody->setWordWrap(true);
        idLay->addWidget(idTitle); idLay->addWidget(identityBody);
        auto *winCard = new QFrame(); winCard->setObjectName(QStringLiteral("Card"));
        auto *winLay = new QVBoxLayout(winCard); winLay->setContentsMargins(18, 12, 18, 12);
        auto *winTitle = new QLabel(QStringLiteral("选课窗口")); winTitle->setObjectName(QStringLiteral("H2"));
        windowBody = new QLabel(QStringLiteral("—")); windowBody->setObjectName(QStringLiteral("Body")); windowBody->setWordWrap(true);
        winLay->addWidget(winTitle); winLay->addWidget(windowBody);
        cardsRow->addWidget(idCard, 1); cardsRow->addWidget(winCard, 1);
        lay->addLayout(cardsRow);

        auto *ttCard = new QFrame(); ttCard->setObjectName(QStringLiteral("Card"));
        auto *ttLay = new QVBoxLayout(ttCard); ttLay->setContentsMargins(18, 12, 18, 12);
        timetableTitle = new QLabel(QStringLiteral("我的课表")); timetableTitle->setObjectName(QStringLiteral("H2"));
        ttLay->addWidget(timetableTitle);
        timetableText = new QTextBrowser(); timetableText->setReadOnly(true); timetableText->setMinimumHeight(360); timetableText->setMaximumHeight(420); timetableText->setOpenExternalLinks(false);
        ttLay->addWidget(timetableText);
        lay->addWidget(ttCard);
        lay->addStretch();

        addPage(page, QStringLiteral("01 · 总览"));
    }

    // ---------- 2 全校课表 ----------
    {
        auto *page = new QWidget(); auto *lay = new QVBoxLayout(page); lay->setSpacing(10);
        auto *h = new QLabel(QStringLiteral("全校课表")); h->setObjectName(QStringLiteral("H1")); lay->addWidget(h);
        auto *s = new QLabel(QStringLiteral("本学期全部教学班，来自教务系统快照。搜索课程名、教师、课号或教学班。")); s->setObjectName(QStringLiteral("Muted")); lay->addWidget(s);

        auto *bar = new QHBoxLayout(); bar->setSpacing(8);
        catalogSearch = new QLineEdit(); catalogSearch->setPlaceholderText(QStringLiteral("搜索：课程名 / 教师 / 课号 / 教学班…"));
        catalogSearch->setClearButtonEnabled(true);
        catalogType = new QComboBox(); catalogCampus = new QComboBox();
        auto *searchBtn = new QPushButton(QStringLiteral("搜索"));
        bar->addWidget(catalogSearch, 1); bar->addWidget(catalogType); bar->addWidget(catalogCampus); bar->addWidget(searchBtn);
        lay->addLayout(bar);
        auto *hsRow = new QHBoxLayout();
        huoshuiSummary = new QLabel(QStringLiteral("活水评分加载中…")); huoshuiSummary->setObjectName(QStringLiteral("Muted"));
        auto *hsBtn = new QPushButton(QStringLiteral("刷新活水评分")); hsBtn->setObjectName(QStringLiteral("Secondary"));
        hsRow->addWidget(huoshuiSummary, 1); hsRow->addWidget(hsBtn); lay->addLayout(hsRow);
        connect(hsBtn, &QPushButton::clicked, this, [this]() {
            auto d = httpJson(QStringLiteral("/api/huoshui/fetch"), QStringLiteral("POST"));
            statusBar()->showMessage(d.value(QStringLiteral("ok")).toBool()
                ? d.value(QStringLiteral("message")).toString(QStringLiteral("开始刷新活水评分"))
                : d.value(QStringLiteral("error")).toString());
            refreshState();
        });

        catalogSummary = new QLabel(QStringLiteral("—")); catalogSummary->setObjectName(QStringLiteral("Muted")); lay->addWidget(catalogSummary);
        catalogTable = new QTableWidget(0, 9);
        catalogTable->setHorizontalHeaderLabels({QStringLiteral("教学班"), QStringLiteral("课程"), QStringLiteral("课程代码"), QStringLiteral("教师"), QStringLiteral("学分"), QStringLiteral("类型"), QStringLiteral("时间 · 地点"), QStringLiteral("容量"), QStringLiteral("操作")});
        catalogTable->setEditTriggers(QAbstractItemView::NoEditTriggers); catalogTable->setSelectionBehavior(QAbstractItemView::SelectRows);
        catalogTable->setAlternatingRowColors(true); catalogTable->verticalHeader()->setVisible(false);
        catalogTable->horizontalHeader()->setStretchLastSection(false);
        catalogTable->setShowGrid(false);
        catalogTable->setWordWrap(true);
        catalogTable->setColumnWidth(0, 96); catalogTable->setColumnWidth(1, 200); catalogTable->setColumnWidth(2, 100); catalogTable->setColumnWidth(3, 160); catalogTable->setColumnWidth(4, 48); catalogTable->setColumnWidth(5, 58); catalogTable->setColumnWidth(6, 350); catalogTable->setColumnWidth(7, 160); catalogTable->setColumnWidth(8, 84);
        catalogTable->horizontalHeader()->setSectionResizeMode(1, QHeaderView::Stretch);
        lay->addWidget(catalogTable, 1);

        auto *pg = new QHBoxLayout(); pg->addStretch();
        catalogPrev = new QPushButton(QStringLiteral("← 上一页")); catalogPrev->setObjectName(QStringLiteral("Secondary"));
        catalogPageInfo = new QLabel(QStringLiteral("—")); catalogPageInfo->setObjectName(QStringLiteral("Muted"));
        catalogNext = new QPushButton(QStringLiteral("下一页 →")); catalogNext->setObjectName(QStringLiteral("Secondary"));
        pg->addWidget(catalogPrev); pg->addWidget(catalogPageInfo); pg->addWidget(catalogNext); pg->addStretch();
        lay->addLayout(pg);

        connect(searchBtn, &QPushButton::clicked, this, [this]() { loadCatalog(1); });
        connect(catalogSearch, &QLineEdit::returnPressed, this, [this]() { loadCatalog(1); });
        connect(catalogPrev, &QPushButton::clicked, this, [this]() { if (catalogPage > 1) loadCatalog(catalogPage - 1); });
        connect(catalogNext, &QPushButton::clicked, this, [this]() { if (catalogPage * 50 < catalogTotal) loadCatalog(catalogPage + 1); });
        addPage(page, QStringLiteral("02 · 全校课表"));
    }

    // ---------- 3 智能筛选 ----------
    {
        auto *page = new QWidget(); auto *lay = new QVBoxLayout(page); lay->setSpacing(10);
        auto *h = new QLabel(QStringLiteral("智能筛选")); h->setObjectName(QStringLiteral("H1")); lay->addWidget(h);
        auto *s = new QLabel(QStringLiteral("结合当前已选课表的每一个已占用节次，自动排除冲突、已申请、已满的教学班，只留下能选的。")); s->setObjectName(QStringLiteral("Muted")); lay->addWidget(s);

        auto *c1 = new QHBoxLayout(); c1->setSpacing(6);
        c1->addWidget(new QLabel(QStringLiteral("名字")));
        filterName = new QLineEdit(); filterName->setPlaceholderText(QStringLiteral("课程名 / 课号")); filterName->setClearButtonEnabled(true); c1->addWidget(filterName, 1);
        c1->addWidget(new QLabel(QStringLiteral("老师")));
        filterTeacher = new QLineEdit(); filterTeacher->setPlaceholderText(QStringLiteral("教师姓名")); filterTeacher->setClearButtonEnabled(true); c1->addWidget(filterTeacher, 1);
        c1->addWidget(new QLabel(QStringLiteral("余量")));
        filterSeat = new QComboBox();
        filterSeat->addItem(QStringLiteral("可选（默认）"), QStringLiteral("eligible"));
        filterSeat->addItem(QStringLiteral("可选 + 冲突（可强选）"), QStringLiteral("pickable"));
        filterSeat->addItem(QStringLiteral("未满"), QStringLiteral("open"));
        filterSeat->addItem(QStringLiteral("已满"), QStringLiteral("full"));
        filterSeat->addItem(QStringLiteral("冲突"), QStringLiteral("conflict"));
        filterSeat->addItem(QStringLiteral("已申请"), QStringLiteral("already"));
        filterSeat->addItem(QStringLiteral("全部"), QStringLiteral("all"));
        c1->addWidget(filterSeat);
        auto *findBtn = new QPushButton(QStringLiteral("筛选"));
        auto *resetBtn = new QPushButton(QStringLiteral("清空条件")); resetBtn->setObjectName(QStringLiteral("Secondary"));
        c1->addWidget(findBtn); c1->addWidget(resetBtn); lay->addLayout(c1);

        auto *c2 = new QHBoxLayout(); c2->setSpacing(6);
        c2->addWidget(new QLabel(QStringLiteral("类型"))); filterType = new QComboBox(); c2->addWidget(filterType);
        c2->addWidget(new QLabel(QStringLiteral("学院"))); filterCollege = new QComboBox(); c2->addWidget(filterCollege);
        c2->addWidget(new QLabel(QStringLiteral("星期"))); filterDay = new QComboBox();
        filterDay->addItem(QStringLiteral("全部星期"), 0);
        for (int d = 1; d <= 7; ++d) filterDay->addItem(QStringLiteral("星期") + QString(QChar(0x4e00 + d - 1)), d);
        c2->addWidget(filterDay);
        filterRequired = new QCheckBox(QStringLiteral("专业当学期必修课（优选班）")); filterRequired->setChecked(false); c2->addWidget(filterRequired);
        c2->addStretch();
        filterPickCount = new QLabel(QStringLiteral("已勾选 0 门")); filterPickCount->setObjectName(QStringLiteral("Body")); c2->addWidget(filterPickCount);
        filterToPlan = new QPushButton(QStringLiteral("去智能排课 →")); c2->addWidget(filterToPlan); lay->addLayout(c2);

        auto *toprow = new QHBoxLayout(); filterSummary = new QLabel(QStringLiteral("—")); filterSummary->setObjectName(QStringLiteral("Body"));
        auto *reload = new QPushButton(QStringLiteral("重新筛选")); reload->setObjectName(QStringLiteral("Secondary"));
        toprow->addWidget(filterSummary, 1); toprow->addWidget(reload); lay->addLayout(toprow);
        filterTable = new QTableWidget(0, 11);
        filterTable->setHorizontalHeaderLabels({QStringLiteral("选"), QStringLiteral("教学班"), QStringLiteral("课程"), QStringLiteral("课程代码"), QStringLiteral("教师"), QStringLiteral("学分"), QStringLiteral("类型"), QStringLiteral("时间 · 地点"), QStringLiteral("余量"), QStringLiteral("状态"), QStringLiteral("操作")});
        filterTable->setEditTriggers(QAbstractItemView::NoEditTriggers); filterTable->setSelectionBehavior(QAbstractItemView::SelectRows);
        filterTable->setAlternatingRowColors(true); filterTable->verticalHeader()->setVisible(false); filterTable->setShowGrid(false);
        filterTable->setWordWrap(true);
        filterTable->setColumnWidth(0, 34); filterTable->setColumnWidth(1, 90); filterTable->setColumnWidth(2, 190); filterTable->setColumnWidth(3, 90); filterTable->setColumnWidth(4, 160); filterTable->setColumnWidth(5, 48); filterTable->setColumnWidth(6, 58); filterTable->setColumnWidth(7, 270); filterTable->setColumnWidth(8, 60); filterTable->setColumnWidth(9, 96); filterTable->setColumnWidth(10, 84);
        filterTable->horizontalHeader()->setSectionResizeMode(2, QHeaderView::Stretch);
        lay->addWidget(filterTable, 1);
        connect(reload, &QPushButton::clicked, this, [this]() { loadFilter(); });
        connect(findBtn, &QPushButton::clicked, this, [this]() { renderFilterView(); });
        connect(filterName, &QLineEdit::textChanged, this, [this](const QString &) { renderFilterView(); });
        connect(filterTeacher, &QLineEdit::textChanged, this, [this](const QString &) { renderFilterView(); });
        connect(filterSeat, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) { renderFilterView(); });
        connect(filterType, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) { renderFilterView(); });
        connect(filterCollege, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) { renderFilterView(); });
        connect(filterDay, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int) { renderFilterView(); });
        connect(filterRequired, &QCheckBox::toggled, this, [this](bool) { renderFilterView(); });
        connect(resetBtn, &QPushButton::clicked, this, [this]() {
            filterName->clear(); filterTeacher->clear(); filterSeat->setCurrentIndex(0); filterType->setCurrentIndex(0); filterCollege->setCurrentIndex(0); filterDay->setCurrentIndex(0); filterRequired->setChecked(false); renderFilterView();
        });
        connect(filterToPlan, &QPushButton::clicked, this, [this]() { refreshState(); tabs->setCurrentIndex(3); });
        addPage(page, QStringLiteral("03 · 智能筛选"));
    }

    // ---------- 4 智能排课 ----------
    {
        auto *page = new QWidget(); auto *lay = new QVBoxLayout(page); lay->setSpacing(10);
        auto *h = new QLabel(QStringLiteral("智能排课")); h->setObjectName(QStringLiteral("H1")); lay->addWidget(h);
        auto *s = new QLabel(QStringLiteral("先在「03 · 智能筛选」里勾选要修的教学班。点「开始智能排课」后只使用已勾选的教学班（同课程代码可勾选多个教师 / 时间），列出所有互不冲突且未满员的组合；每套方案同一课程代码只选一个教学班。可用「上一个方案」「下一个方案」快速切换查看，跨页自动加载。实线方块是当前课表，红色虚线方块是方案待换选的新教学班。")); s->setObjectName(QStringLiteral("Muted")); s->setWordWrap(true); lay->addWidget(s);

        auto *pickedRow = new QHBoxLayout();
        planPickedLabel = new QLabel(QStringLiteral("已勾选的课（0）：请先到「智能筛选」勾选能选的课。")); planPickedLabel->setObjectName(QStringLiteral("Body")); planPickedLabel->setWordWrap(true);
        auto *fromFilter = new QPushButton(QStringLiteral("← 去智能筛选")); fromFilter->setObjectName(QStringLiteral("Secondary"));
        pickedRow->addWidget(planPickedLabel, 1); pickedRow->addWidget(fromFilter); lay->addLayout(pickedRow);
        planPickedList = new QListWidget(); planPickedList->setMaximumHeight(84); lay->addWidget(planPickedList);

        auto *runrow = new QHBoxLayout();
        auto *runBtn = new QPushButton(QStringLiteral("开始智能排课")); runBtn->setObjectName(QStringLiteral("PlanRunButton"));
        planChoice = new QComboBox(); planChoice->setMinimumWidth(220);
        planStepPrev = new QPushButton(QStringLiteral("← 上一个方案")); planStepPrev->setObjectName(QStringLiteral("PlanStepPrevButton")); planStepPrev->setEnabled(false);
        planStepNext = new QPushButton(QStringLiteral("下一个方案 →")); planStepNext->setObjectName(QStringLiteral("PlanStepNextButton")); planStepNext->setEnabled(false);
        planAddBtn = new QPushButton(QStringLiteral("把所选方案整套加入抢课队列")); planAddBtn->setObjectName(QStringLiteral("Secondary")); planAddBtn->setEnabled(false);
        runrow->addWidget(runBtn); runrow->addWidget(planStepPrev); runrow->addWidget(planChoice); runrow->addWidget(planStepNext); runrow->addWidget(planAddBtn); runrow->addStretch(); lay->addLayout(runrow);
        auto *pagerow = new QHBoxLayout();
        planPageInfo = new QLabel(QStringLiteral("已勾选教学班排课 · 每页 %1 套").arg(planLimit)); planPageInfo->setObjectName(QStringLiteral("Muted"));
        planPrevBtn = new QPushButton(QStringLiteral("← 上一页")); planPrevBtn->setObjectName(QStringLiteral("Secondary")); planPrevBtn->setEnabled(false);
        planNextBtn = new QPushButton(QStringLiteral("下一页 →")); planNextBtn->setObjectName(QStringLiteral("Secondary")); planNextBtn->setEnabled(false);
        pagerow->addWidget(planPageInfo, 1); pagerow->addWidget(planPrevBtn); pagerow->addWidget(planNextBtn); lay->addLayout(pagerow);
        planTimetableTitle = new QLabel(QStringLiteral("方案课表预览 · 实线=已选，红色虚线=方案待排")); planTimetableTitle->setObjectName(QStringLiteral("H2")); lay->addWidget(planTimetableTitle);
        planTimetable = new QTextBrowser(); planTimetable->setOpenExternalLinks(false); planTimetable->setMinimumHeight(340); lay->addWidget(planTimetable, 1);
        planResult = new QTextBrowser(); planResult->setMaximumHeight(130); planResult->setHtml(QStringLiteral("<p style='color:#6c778c'>点「开始智能排课」查看结果。</p>")); lay->addWidget(planResult);
        connect(fromFilter, &QPushButton::clicked, this, [this]() { refreshState(); tabs->setCurrentIndex(2); });
        connect(planChoice, QOverload<int>::of(&QComboBox::currentIndexChanged), this, [this](int i) { planPreview = i; renderPlanTimetable(); });
        connect(runBtn, &QPushButton::clicked, this, [this]() { loadPlanPage(0); });
        connect(planStepPrev, &QPushButton::clicked, this, [this]() {
            if (lastSolutions.isEmpty()) return;
            if (planPreview > 0) { planChoice->setCurrentIndex(planPreview - 1); return; }
            if (planOffset > 0) { loadPlanPage(qMax(0, planOffset - planLimit), -1); return; }
            planChoice->setCurrentIndex(lastSolutions.size() - 1);
        });
        connect(planStepNext, &QPushButton::clicked, this, [this]() {
            if (lastSolutions.isEmpty()) return;
            if (planPreview < 0) { planChoice->setCurrentIndex(0); return; }
            if (planPreview + 1 < lastSolutions.size()) { planChoice->setCurrentIndex(planPreview + 1); return; }
            if (planOffset + lastSolutions.size() < planTotal) loadPlanPage(planOffset + planLimit, 0);
        });
        connect(planPrevBtn, &QPushButton::clicked, this, [this]() { loadPlanPage(planOffset - planLimit); });
        connect(planNextBtn, &QPushButton::clicked, this, [this]() { loadPlanPage(planOffset + planLimit); });
        connect(planAddBtn, &QPushButton::clicked, this, [this]() {
            int idx = planChoice->currentIndex(); if (idx < 0 || idx >= lastSolutions.size()) return;
            QJsonArray ids;
            for (auto iv : lastSolutions.at(idx).toObject().value(QStringLiteral("items")).toArray()) {
                auto io = iv.toObject();
                if (!io.value(QStringLiteral("hasApplied")).toBool() && !io.value(QStringLiteral("hasSelected")).toBool())
                    ids.append(io.value(QStringLiteral("teachId")).toString());
            }
            if (ids.isEmpty()) { QMessageBox::information(this, QStringLiteral("提示"), QStringLiteral("这套方案的课程都已在当前课表，无需加入队列。")); return; }
            QJsonObject b; b.insert(QStringLiteral("teachIds"), ids);
            auto d = httpJson(QStringLiteral("/api/queue_add"), QStringLiteral("POST"), b);
            statusBar()->showMessage(QStringLiteral("已加入抢课队列：新增 %1 个").arg(d.value(QStringLiteral("added")).toInt()));
            refreshState(); goTab(4);
        });
        addPage(page, QStringLiteral("04 · 智能排课"));
    }

    // ---------- 5 抢课队列 ----------
    {
        auto *page = new QWidget(); auto *lay = new QVBoxLayout(page); lay->setSpacing(10);
        auto *h = new QLabel(QStringLiteral("抢课队列")); h->setObjectName(QStringLiteral("H1")); lay->addWidget(h);
        auto *s = new QLabel(QStringLiteral("多线程并发发送选课请求：每个线程每次请求后随机等待一段时间。")); s->setObjectName(QStringLiteral("Muted")); lay->addWidget(s);

        auto *cfgCard = new QFrame(); cfgCard->setObjectName(QStringLiteral("Card")); auto *cfgLay = new QHBoxLayout(cfgCard); cfgLay->setContentsMargins(14, 10, 14, 10);
        cfgLay->addWidget(new QLabel(QStringLiteral("线程数"))); spinThreads = new QSpinBox(); spinThreads->setRange(1, 64); cfgLay->addWidget(spinThreads);
        cfgLay->addWidget(new QLabel(QStringLiteral("最小延迟 ms"))); spinDelayMin = new QSpinBox(); spinDelayMin->setRange(0, 60000); cfgLay->addWidget(spinDelayMin);
        cfgLay->addWidget(new QLabel(QStringLiteral("最大延迟 ms"))); spinDelayMax = new QSpinBox(); spinDelayMax->setRange(0, 60000); cfgLay->addWidget(spinDelayMax);
        cfgLay->addWidget(new QLabel(QStringLiteral("持续秒"))); spinDuration = new QSpinBox(); spinDuration->setRange(0, 86400); cfgLay->addWidget(spinDuration);
        chkIgnore = new QCheckBox(QStringLiteral("忽略时间冲突")); cfgLay->addWidget(chkIgnore);
        chkStopAll = new QCheckBox(QStringLiteral("全部成功即停")); cfgLay->addWidget(chkStopAll);
        auto *saveBtn = new QPushButton(QStringLiteral("保存参数")); saveBtn->setObjectName(QStringLiteral("Secondary")); cfgLay->addWidget(saveBtn);
        lay->addWidget(cfgCard);

        auto *mrow = new QHBoxLayout(); queueSummary = new QLabel(QStringLiteral("队列：—")); queueSummary->setObjectName(QStringLiteral("Body")); mrow->addWidget(queueSummary); mrow->addStretch();
        auto *clearBtn = new QPushButton(QStringLiteral("清空队列")); clearBtn->setObjectName(QStringLiteral("Secondary"));
        startBtn = new QPushButton(QStringLiteral("开始抢课")); stopBtn = new QPushButton(QStringLiteral("停止")); stopBtn->setObjectName(QStringLiteral("Secondary")); stopBtn->setEnabled(false);
        mrow->addWidget(clearBtn); mrow->addWidget(startBtn); mrow->addWidget(stopBtn); lay->addLayout(mrow);

        grabState = new QLabel(QStringLiteral("引擎：待机")); grabState->setObjectName(QStringLiteral("H2")); lay->addWidget(grabState);
        grabStats = new QLabel(QStringLiteral("尝试 0 · 成功 0 · 速率 0 次/秒 · 已运行 0 秒")); grabStats->setObjectName(QStringLiteral("Muted")); lay->addWidget(grabStats);
        queueTable = new QTableWidget(0, 8); queueTable->setHorizontalHeaderLabels({QStringLiteral("启用"), QStringLiteral("教学班"), QStringLiteral("课程"), QStringLiteral("教师"), QStringLiteral("时间 · 地点"), QStringLiteral("状态"), QStringLiteral("尝试"), QStringLiteral("操作")});
        queueTable->setEditTriggers(QAbstractItemView::NoEditTriggers); queueTable->verticalHeader()->setVisible(false); queueTable->setShowGrid(false); queueTable->setAlternatingRowColors(true);
        queueTable->setColumnWidth(0, 46); queueTable->setColumnWidth(1, 96); queueTable->setColumnWidth(2, 220); queueTable->setColumnWidth(3, 140); queueTable->setColumnWidth(4, 300); queueTable->setColumnWidth(5, 90); queueTable->setColumnWidth(6, 50); queueTable->setColumnWidth(7, 70);
        queueTable->horizontalHeader()->setSectionResizeMode(2, QHeaderView::Stretch);
        lay->addWidget(queueTable, 1);
        auto *lcap = new QLabel(QStringLiteral("实时日志")); lcap->setObjectName(QStringLiteral("Muted")); lay->addWidget(lcap);
        logBox = new QPlainTextEdit(); logBox->setReadOnly(true); logBox->setMaximumHeight(170); logBox->setStyleSheet(QStringLiteral("font-family: Consolas, 'Microsoft YaHei UI'; font-size: 12px;")); lay->addWidget(logBox);

        connect(saveBtn, &QPushButton::clicked, this, [this]() { saveSettings(false); });
        connect(clearBtn, &QPushButton::clicked, this, [this]() { httpJson(QStringLiteral("/api/queue_clear"), QStringLiteral("POST")); refreshState(); });
        connect(startBtn, &QPushButton::clicked, this, [this]() { startGrab(); });
        connect(stopBtn, &QPushButton::clicked, this, [this]() { httpJson(QStringLiteral("/api/grab_stop"), QStringLiteral("POST")); refreshState(); });
        addPage(page, QStringLiteral("05 · 抢课队列"));
    }

    // ---------- 6 余量报警 ----------
    {
        auto *page = new QWidget(); auto *lay = new QVBoxLayout(page); lay->setSpacing(10);
        auto *h = new QLabel(QStringLiteral("余量报警")); h->setObjectName(QStringLiteral("H1")); lay->addWidget(h);
        auto *s = new QLabel(QStringLiteral("关注想蹲的教学班。登录后每 5 秒检查一次；有余量会自动按抢课队列规则选上，同课程代码的已选课会先退掉。")); s->setObjectName(QStringLiteral("Muted")); lay->addWidget(s);
        auto *row = new QHBoxLayout();
        watchQuery = new QLineEdit(); watchQuery->setPlaceholderText(QStringLiteral("教学班 ID 或课程名，例如 B1432 或 英语公共演讲"));
        auto *addBtn = new QPushButton(QStringLiteral("添加关注"));
        auto *checkBtn = new QPushButton(QStringLiteral("立即检查")); checkBtn->setObjectName(QStringLiteral("Secondary"));
        row->addWidget(watchQuery, 1); row->addWidget(addBtn); row->addWidget(checkBtn); lay->addLayout(row);
        auto *mrow = new QHBoxLayout();
        watchSummary = new QLabel(QStringLiteral("正在关注 0 个教学班")); watchSummary->setObjectName(QStringLiteral("Body"));
        watchStateLabel = new QLabel(QStringLiteral("尚未检查")); watchStateLabel->setObjectName(QStringLiteral("Muted"));
        mrow->addWidget(watchSummary); mrow->addWidget(watchStateLabel, 1); lay->addLayout(mrow);
        watchTable = new QTableWidget(0, 7);
        watchTable->setHorizontalHeaderLabels({QStringLiteral("教学班"), QStringLiteral("课程"), QStringLiteral("教师"), QStringLiteral("时间 · 地点"), QStringLiteral("余量"), QStringLiteral("申请 / 已选"), QStringLiteral("操作")});
        watchTable->setEditTriggers(QAbstractItemView::NoEditTriggers); watchTable->verticalHeader()->setVisible(false); watchTable->setShowGrid(false); watchTable->setAlternatingRowColors(true);
        watchTable->setColumnWidth(0, 90); watchTable->setColumnWidth(1, 220); watchTable->setColumnWidth(2, 140); watchTable->setColumnWidth(3, 280); watchTable->setColumnWidth(4, 50); watchTable->setColumnWidth(5, 90); watchTable->setColumnWidth(6, 80);
        watchTable->horizontalHeader()->setSectionResizeMode(3, QHeaderView::Stretch);
        lay->addWidget(watchTable, 1);
        auto *acap = new QLabel(QStringLiteral("退课提醒")); acap->setObjectName(QStringLiteral("H2")); lay->addWidget(acap);
        alertBox = new QTextBrowser(); alertBox->setReadOnly(true); alertBox->setMinimumHeight(170); lay->addWidget(alertBox);
        auto *arow = new QHBoxLayout();
        auto *readBtn = new QPushButton(QStringLiteral("全部已读")); readBtn->setObjectName(QStringLiteral("Secondary"));
        auto *clearAlerts = new QPushButton(QStringLiteral("清空提醒")); clearAlerts->setObjectName(QStringLiteral("Secondary"));
        arow->addStretch(); arow->addWidget(readBtn); arow->addWidget(clearAlerts); lay->addLayout(arow);
        auto addWatchNow = [this]() {
            const QString q = watchQuery->text().trimmed();
            if (q.isEmpty()) { watchStateLabel->setText(QStringLiteral("请输入教学班 ID 或课程名")); return; }
            QJsonObject b; b.insert(QStringLiteral("query"), q);
            auto r = httpJson(QStringLiteral("/api/watch_add"), QStringLiteral("POST"), b);
            if (r.value(QStringLiteral("ok")).toBool()) { watchQuery->clear(); watchStateLabel->setText(r.value(QStringLiteral("message")).toString()); }
            else watchStateLabel->setText(r.value(QStringLiteral("error")).toString());
            refreshState();
        };
        connect(addBtn, &QPushButton::clicked, this, addWatchNow);
        connect(watchQuery, &QLineEdit::returnPressed, this, addWatchNow);
        connect(checkBtn, &QPushButton::clicked, this, [this]() { httpJson(QStringLiteral("/api/watch_check"), QStringLiteral("POST")); refreshState(); });
        connect(readBtn, &QPushButton::clicked, this, [this]() { httpJson(QStringLiteral("/api/alerts_read"), QStringLiteral("POST")); refreshState(); });
        connect(clearAlerts, &QPushButton::clicked, this, [this]() { httpJson(QStringLiteral("/api/alerts_clear"), QStringLiteral("POST")); lastAlertId = 0; refreshState(); });
        addPage(page, QStringLiteral("06 · 余量报警"));
    }

    // ---------- 7 设置 ----------
    {
        auto *page = new QWidget(); auto *lay = new QVBoxLayout(page); lay->setSpacing(10);
        auto *h = new QLabel(QStringLiteral("设置")); h->setObjectName(QStringLiteral("H1")); lay->addWidget(h);
        auto *s = new QLabel(QStringLiteral("Cookie 只保存在本机 data/user_state.json，不会上传到别处。")); s->setObjectName(QStringLiteral("Muted")); lay->addWidget(s);
        auto *card = new QFrame(); card->setObjectName(QStringLiteral("Card")); auto *cl = new QVBoxLayout(card); cl->setContentsMargins(18, 14, 18, 14);
        auto *ct = new QLabel(QStringLiteral("Cookie 登录")); ct->setObjectName(QStringLiteral("H2")); cl->addWidget(ct);
        auto *hint = new QLabel(QStringLiteral("从浏览器开发者工具的请求头里复制完整 Cookie 粘贴到下面（例如 ytoken=...; sidebarStatus=0）。"));
        hint->setObjectName(QStringLiteral("Muted")); cl->addWidget(hint);
        cookieEdit = new QPlainTextEdit(); cookieEdit->setPlaceholderText(QStringLiteral("粘贴完整 Cookie…")); cookieEdit->setMaximumHeight(110); cl->addWidget(cookieEdit);
        auto *brow = new QHBoxLayout(); auto *loginSave = new QPushButton(QStringLiteral("保存并验证登录")); settingsMsg = new QLabel(QStringLiteral("")); settingsMsg->setObjectName(QStringLiteral("Muted"));
        brow->addWidget(loginSave); brow->addWidget(settingsMsg, 1); cl->addLayout(brow); lay->addWidget(card);

        auto *pwCard = new QFrame(); pwCard->setObjectName(QStringLiteral("Card")); auto *pwLay = new QVBoxLayout(pwCard); pwLay->setContentsMargins(18, 14, 18, 14);
        auto *pwTitle = new QLabel(QStringLiteral("账号密码登录")); pwTitle->setObjectName(QStringLiteral("H2")); pwLay->addWidget(pwTitle);
        auto *pwHint = new QLabel(QStringLiteral("输入学号、密码和验证码，登录成功后自动获取 ytoken 并保存 Cookie。")); pwHint->setObjectName(QStringLiteral("Muted")); pwLay->addWidget(pwHint);
        auto *pwForm = new QGridLayout(); pwForm->setHorizontalSpacing(8); pwForm->setVerticalSpacing(8);
        loginUser = new QLineEdit(); loginUser->setPlaceholderText(QStringLiteral("学号"));
        loginPass = new QLineEdit(); loginPass->setPlaceholderText(QStringLiteral("密码")); loginPass->setEchoMode(QLineEdit::Password);
        loginCode = new QLineEdit(); loginCode->setPlaceholderText(QStringLiteral("验证码"));
        captchaLabel = new QLabel(QStringLiteral("点「获取验证码」")); captchaLabel->setFixedSize(120, 40); captchaLabel->setAlignment(Qt::AlignCenter); captchaLabel->setStyleSheet(QStringLiteral("border:1px solid #d9e1ec; border-radius:4px; background:#fff;"));
        auto *codeBtn = new QPushButton(QStringLiteral("获取验证码")); codeBtn->setObjectName(QStringLiteral("Secondary"));
        auto *pwdBtn = new QPushButton(QStringLiteral("登录并获取 ytoken"));
        pwForm->addWidget(loginUser, 0, 0); pwForm->addWidget(loginPass, 0, 1); pwForm->addWidget(loginCode, 0, 2);
        pwForm->addWidget(captchaLabel, 1, 0); pwForm->addWidget(codeBtn, 1, 1); pwForm->addWidget(pwdBtn, 1, 2);
        pwLay->addLayout(pwForm);
        loginPwdMsg = new QLabel(QStringLiteral("")); loginPwdMsg->setObjectName(QStringLiteral("Muted")); pwLay->addWidget(loginPwdMsg);
        lay->addWidget(pwCard);
        connect(codeBtn, &QPushButton::clicked, this, [this]() { loadLoginCode(); });
        connect(pwdBtn, &QPushButton::clicked, this, [this]() { passwordLogin(); });
        connect(loginCode, &QLineEdit::returnPressed, this, [this]() { passwordLogin(); });

        auto *card2 = new QFrame(); card2->setObjectName(QStringLiteral("Card")); auto *cl2 = new QVBoxLayout(card2); cl2->setContentsMargins(18, 14, 18, 14);
        auto *h2 = new QLabel(QStringLiteral("版本与入口")); h2->setObjectName(QStringLiteral("H2")); cl2->addWidget(h2);
        auto *body = new QLabel(QStringLiteral("Qt 桌面版直接连接本机 Python 服务（默认 127.0.0.1:8767）。\n启动时若服务未运行会自动拉起内置后端。\n\n浏览器版地址：http://127.0.0.1:8767 （功能与桌面版一致）"));
        body->setObjectName(QStringLiteral("Body")); body->setWordWrap(true); cl2->addWidget(body);
        auto *webbtn = new QPushButton(QStringLiteral("用浏览器打开 Web 版")); webbtn->setObjectName(QStringLiteral("Secondary")); cl2->addWidget(webbtn);
        connect(webbtn, &QPushButton::clicked, this, [this]() { QDesktopServices::openUrl(QUrl(api)); });
        lay->addWidget(card2);
        lay->addStretch();
        connect(loginSave, &QPushButton::clicked, this, [this]() {
            auto cookie = cookieEdit->toPlainText().trimmed();
            QJsonObject b; b.insert(QStringLiteral("cookie"), cookie);
            settingsMsg->setText(QStringLiteral("正在验证登录…"));
            QApplication::setOverrideCursor(Qt::WaitCursor);
            auto d = httpJson(QStringLiteral("/api/login"), QStringLiteral("POST"), b, 60000);
            QApplication::restoreOverrideCursor();
            if (d.value(QStringLiteral("ok")).toBool()) settingsMsg->setText(d.value(QStringLiteral("message")).toString());
            else settingsMsg->setText(QStringLiteral("验证失败：") + d.value(QStringLiteral("error")).toString());
            refreshState();
            if (d.value(QStringLiteral("ok")).toBool()) { loadCatalog(1); loadFilter(); }
        });
        addPage(page, QStringLiteral("07 · 设置"));
    }

    pollTimer = new QTimer(this);
    connect(pollTimer, &QTimer::timeout, this, [this]() { refreshState(); });
    pollTimer->start(1200);
    if (QSystemTrayIcon::isSystemTrayAvailable()) {
        tray = new QSystemTrayIcon(this);
        tray->setIcon(style()->standardIcon(QStyle::SP_MessageBoxInformation));
        tray->setToolTip(QStringLiteral("交大抢课台 · 余量报警"));
        tray->show();
    }
}

MainWindow::~MainWindow()
{
    if (ownedBackend && ownedBackend->state() != QProcess::NotRunning) {
        ownedBackend->kill();
        ownedBackend->waitForFinished(1000);
    }
}

QJsonObject MainWindow::httpJson(const QString &path, const QString &method, const QJsonObject &body, int timeoutMs)
{
    if (httpBusy) {
        QJsonObject busyObject; busyObject.insert(QStringLiteral("ok"), false); busyObject.insert(QStringLiteral("error"), QStringLiteral("上一请求仍在进行"));
        return busyObject;
    }
    httpBusy = true;
    if (pollTimer) pollTimer->stop();
    QNetworkRequest req(QUrl(api + path));
    req.setHeader(QNetworkRequest::ContentTypeHeader, QStringLiteral("application/json"));
    QNetworkReply *reply = (method == QStringLiteral("POST"))
        ? net->post(req, QJsonDocument(body).toJson(QJsonDocument::Compact))
        : net->get(req);
    QEventLoop loop;
    QTimer timer;
    timer.setSingleShot(true);
    connect(reply, &QNetworkReply::finished, &loop, &QEventLoop::quit);
    connect(&timer, &QTimer::timeout, &loop, &QEventLoop::quit);
    timer.start(timeoutMs);
    if (!reply->isFinished()) loop.exec();
    QByteArray data = reply->readAll();
    QJsonParseError err{};
    QJsonDocument doc = QJsonDocument::fromJson(data, &err);
    QString errStr = reply->errorString();
    reply->deleteLater();
    QJsonObject result;
    if (doc.isObject()) result = doc.object();
    else { result.insert(QStringLiteral("ok"), false); result.insert(QStringLiteral("error"), errStr); }
    httpBusy = false;
    if (pollTimer) pollTimer->start(1200);
    return result;
}

static QString extractBundledBackend()
{
    const QString base = QCoreApplication::applicationDirPath() + QStringLiteral("/runtime/backend");
    const char *names[] = {"app.py", "core.py", "webui/index.html", "webui/app.js", "webui/style.css",
                           "data/all_courses_126.json", "data/course_schedule_126.json", "data/huoshui_teachers.json"};
    for (const char *name : names) {
        QFile src(QStringLiteral(":/backend/") + QString::fromLatin1(name));
        if (!src.open(QIODevice::ReadOnly)) return QString();
        const QString target = base + QLatin1Char('/') + QString::fromLatin1(name);
        if (!QDir().mkpath(QFileInfo(target).absolutePath())) return QString();
        QFile dst(target);
        if (!dst.open(QIODevice::WriteOnly | QIODevice::Truncate)) return QString();
        if (dst.write(src.readAll()) < 0) return QString();
    }
    return base + QStringLiteral("/app.py");
}

bool MainWindow::ensureBackend()
{
    auto dirEq = [](const QString &a, const QString &b) {
#ifdef Q_OS_WIN
        return QString::compare(QDir::cleanPath(a), QDir::cleanPath(b), Qt::CaseInsensitive) == 0;
#else
        return QDir::cleanPath(a) == QDir::cleanPath(b);
#endif
    };
    auto pingAt = [this](const QString &base, QJsonObject *out = nullptr) {
        const QString saved = api;
        api = base;
        const QJsonObject p = httpJson(QStringLiteral("/api/ping"), QStringLiteral("GET"), QJsonObject(), 700);
        api = saved;
        if (out) *out = p;
        return p.value(QStringLiteral("ok")).toBool();
    };
    const QString expectedData = QCoreApplication::applicationDirPath() + QStringLiteral("/runtime/backend/data");
    auto matches = [&](const QJsonObject &p) {
        return p.value(QStringLiteral("app")).toString() == QStringLiteral("auto_class")
            && dirEq(p.value(QStringLiteral("dataDir")).toString(), expectedData);
    };
    QString py = QStandardPaths::findExecutable(QStringLiteral("python"));
    if (py.isEmpty()) py = QStringLiteral("python");

    if (apiExplicit) {
        if (pingAt(api)) return true;
        const QString appPy = extractBundledBackend();
        if (appPy.isEmpty()) return false;
        QUrl u(api); int port = u.port() > 0 ? u.port() : 8765;
        ownedBackend = new QProcess(this);
        ownedBackend->setWorkingDirectory(QFileInfo(appPy).absolutePath());
        ownedBackend->setProcessChannelMode(QProcess::ForwardedChannels);
        ownedBackend->start(py, QStringList{appPy, QStringLiteral("--no-browser"), QStringLiteral("--port"), QString::number(port)});
        ownedBackend->waitForStarted(2000);
        for (int i = 0; i < 30; ++i) {
            QEventLoop loop; QTimer::singleShot(200, &loop, &QEventLoop::quit); loop.exec();
            if (pingAt(api)) return true;
        }
        return false;
    }

    QVector<int> ports;
    for (int port = 8767; port <= 8777; ++port) ports << port;
    auto portFree = [](int port) {
        QTcpServer probe;
        if (!probe.listen(QHostAddress::LocalHost, port)) return false;
        probe.close();
        return true;
    };
    int freePort = -1;
    for (int port : ports) {
        if (portFree(port)) {
            if (freePort < 0) freePort = port;
            continue;
        }
        const QString base = QStringLiteral("http://127.0.0.1:%1").arg(port);
        QJsonObject p;
        if (pingAt(base, &p) && matches(p)) { api = base; return true; }
    }
    if (freePort < 0) return false;
    const QString appPy = extractBundledBackend();
    if (appPy.isEmpty()) return false;
    const QString base = QStringLiteral("http://127.0.0.1:%1").arg(freePort);
    auto *proc = new QProcess(this);
    proc->setWorkingDirectory(QFileInfo(appPy).absolutePath());
    proc->setProcessChannelMode(QProcess::ForwardedChannels);
    proc->start(py, QStringList{appPy, QStringLiteral("--no-browser"), QStringLiteral("--port"), QString::number(freePort)});
    proc->waitForStarted(2000);
    bool up = false;
    for (int i = 0; i < 60; ++i) {
        QThread::msleep(100);
        if (!portFree(freePort)) {
            QJsonObject q;
            if (pingAt(base, &q) && matches(q)) { up = true; break; }
        }
        if (proc->state() == QProcess::NotRunning) break;
    }
    if (up) { ownedBackend = proc; api = base; return true; }
    proc->kill();
    proc->waitForFinished(500);
    proc->deleteLater();
    return false;
}

void MainWindow::refreshState()
{
    if (httpBusy) return;
    auto d = httpJson(QStringLiteral("/api/state"));
    if (d.contains(QStringLiteral("error")) && !d.contains(QStringLiteral("counts"))) {
        backendChip->setText(QStringLiteral("● 本地服务未连接"));
        backendChip->setObjectName(QStringLiteral("ChipWarn"));
        backendChip->style()->unpolish(backendChip); backendChip->style()->polish(backendChip);
        statusBar()->showMessage(QStringLiteral("无法连接本地服务：") + d.value(QStringLiteral("error")).toString());
        return;
    }
    state = d;
    if (statusBar()->currentMessage().startsWith(QStringLiteral("无法连接本地服务"))) statusBar()->clearMessage();
    applyState();
}

QString MainWindow::queueStateText(const QString &s)
{
    if (s == QStringLiteral("success")) return QStringLiteral("成功");
    if (s == QStringLiteral("running")) return QStringLiteral("抢课中");
    if (s == QStringLiteral("need_confirm")) return QStringLiteral("时间冲突待确认");
    if (s == QStringLiteral("replaced")) return QStringLiteral("已退课让位");
    return QStringLiteral("待抢");
}

void MainWindow::fillQueueTable(const QJsonArray &arr)
{
    populatingQueue = true;
    queueTable->setRowCount(arr.size());
    for (int r = 0; r < arr.size(); ++r) {
        auto o = arr.at(r).toObject();
        auto tid = o.value(QStringLiteral("teachId")).toString();
        auto *cb = new QCheckBox();
        cb->setChecked(o.value(QStringLiteral("enabled")).toBool(true));
        connect(cb, &QCheckBox::toggled, this, [this, tid](bool c) {
            if (populatingQueue) return;
            QJsonObject b; b.insert(QStringLiteral("teachId"), tid); b.insert(QStringLiteral("enabled"), c);
            httpJson(QStringLiteral("/api/queue_toggle"), QStringLiteral("POST"), b);
            QTimer::singleShot(0, this, [this]() { refreshState(); });
        });
        queueTable->setCellWidget(r, 0, cb);
        auto set = [&](int c, const QString &s) { auto *it = new QTableWidgetItem(s); queueTable->setItem(r, c, it); };
        set(1, tid); set(2, o.value(QStringLiteral("courseName")).toString()); set(3, teacherLabel(o));
        set(4, o.value(QStringLiteral("classTimePlace")).toString()); set(5, queueStateText(o.value(QStringLiteral("state")).toString()));
        set(6, QString::number(o.value(QStringLiteral("attempts")).toInt()));
        auto *rb = new QPushButton(QStringLiteral("移除"));
        rb->setStyleSheet(QStringLiteral("padding: 2px 8px; font-size: 12px;"));
        connect(rb, &QPushButton::clicked, this, [this, tid]() {
            QJsonObject b; b.insert(QStringLiteral("teachId"), tid);
            httpJson(QStringLiteral("/api/queue_remove"), QStringLiteral("POST"), b); refreshState();
        });
        queueTable->setCellWidget(r, 7, rb);
        queueTable->setRowHeight(r, 32);
    }
    populatingQueue = false;
}

void MainWindow::loadLoginCode()
{
    loginPwdMsg->setText(QStringLiteral("正在获取验证码…"));
    QApplication::setOverrideCursor(Qt::WaitCursor);
    auto d = httpJson(QStringLiteral("/api/login_code"), QStringLiteral("POST"), QJsonObject(), 30000);
    QApplication::restoreOverrideCursor();
    if (!d.value(QStringLiteral("ok")).toBool()) {
        loginPwdMsg->setText(QStringLiteral("验证码获取失败：") + d.value(QStringLiteral("error")).toString());
        return;
    }
    loginUuid = d.value(QStringLiteral("uuid")).toString();
    loginSalt = d.value(QStringLiteral("salt")).toString();
    const QString img = d.value(QStringLiteral("img")).toString();
    QPixmap pm;
    const int comma = img.indexOf(',');
    if (comma >= 0) pm.loadFromData(QByteArray::fromBase64(img.mid(comma + 1).toLatin1()), "PNG");
    if (pm.isNull()) {
        captchaLabel->setText(QStringLiteral("加载失败"));
        loginPwdMsg->setText(QStringLiteral("验证码图片解析失败，请重试"));
        return;
    }
    captchaLabel->setPixmap(pm.scaled(captchaLabel->size(), Qt::KeepAspectRatio, Qt::SmoothTransformation));
    loginCode->clear();
    loginPwdMsg->setText(QStringLiteral("验证码已刷新，输入后点击「登录并获取 ytoken」"));
}

void MainWindow::passwordLogin()
{
    const QString username = loginUser->text().trimmed();
    const QString password = loginPass->text();
    const QString code = loginCode->text().trimmed();
    if (username.isEmpty() || password.isEmpty() || code.isEmpty() || loginUuid.isEmpty()) {
        loginPwdMsg->setText(QStringLiteral("请填写学号、密码和验证码；没有验证码就先点「获取验证码」"));
        return;
    }
    QJsonObject b;
    b.insert(QStringLiteral("username"), username);
    b.insert(QStringLiteral("password"), password);
    b.insert(QStringLiteral("code"), code);
    b.insert(QStringLiteral("uuid"), loginUuid);
    b.insert(QStringLiteral("salt"), loginSalt);
    loginPwdMsg->setText(QStringLiteral("正在登录并获取 ytoken…"));
    QApplication::setOverrideCursor(Qt::WaitCursor);
    auto d = httpJson(QStringLiteral("/api/login_password"), QStringLiteral("POST"), b, 60000);
    QApplication::restoreOverrideCursor();
    if (d.value(QStringLiteral("ok")).toBool()) {
        loginPwdMsg->setText(d.value(QStringLiteral("message")).toString());
        loginPass->clear();
        loginCode->clear();
        settingsLoaded = false;
        refreshState();
        loadCatalog(1);
        loadFilter();
    } else {
        const QString err = d.value(QStringLiteral("error")).toString();
        loadLoginCode();
        loginPwdMsg->setText(QStringLiteral("登录失败：") + err + QStringLiteral("（验证码已刷新，请重试）"));
    }
}

void MainWindow::renderWatch()
{
    auto watch = state.value(QStringLiteral("watch")).toArray();
    auto alerts = state.value(QStringLiteral("alerts")).toArray();
    auto ws = state.value(QStringLiteral("watchState")).toObject();
    watchSummary->setText(QStringLiteral("正在关注 %1 个教学班").arg(watch.size()));
    QString wst = ws.value(QStringLiteral("checking")).toBool() ? QStringLiteral("检查中…")
                  : (ws.value(QStringLiteral("lastCheck")).toString().isEmpty() ? QStringLiteral("尚未检查")
                     : QStringLiteral("上次检查 ") + ws.value(QStringLiteral("lastCheck")).toString());
    if (!ws.value(QStringLiteral("lastError")).toString().isEmpty()) wst += QStringLiteral(" · ") + ws.value(QStringLiteral("lastError")).toString();
    if (!ws.value(QStringLiteral("lastResult")).toString().isEmpty()) wst += QStringLiteral(" · ") + ws.value(QStringLiteral("lastResult")).toString();
    watchStateLabel->setText(wst);

    watchTable->setRowCount(watch.size());
    for (int r = 0; r < watch.size(); ++r) {
        auto o = watch.at(r).toObject();
        const QString tid = o.value(QStringLiteral("teachId")).toString();
        watchTable->setItem(r, 0, new QTableWidgetItem(tid));
        watchTable->setItem(r, 1, new QTableWidgetItem(o.value(QStringLiteral("courseName")).toString()));
        watchTable->setItem(r, 2, new QTableWidgetItem(teacherLabel(o)));
        watchTable->setItem(r, 3, new QTableWidgetItem(o.value(QStringLiteral("classTimePlace")).toString()));
        watchTable->setItem(r, 4, new QTableWidgetItem(o.value(QStringLiteral("remaining")).isDouble() ? QString::number(o.value(QStringLiteral("remaining")).toInt()) : QStringLiteral("—")));
        watchTable->setItem(r, 5, new QTableWidgetItem(QStringLiteral("%1 / %2").arg(o.value(QStringLiteral("applyNumber")).toInt()).arg(o.value(QStringLiteral("studentNumber")).toInt())));
        auto *rb = new QPushButton(QStringLiteral("取消关注"));
        rb->setObjectName(QStringLiteral("Secondary"));
        connect(rb, &QPushButton::clicked, this, [this, tid]() {
            QJsonObject b; b.insert(QStringLiteral("teachId"), tid);
            httpJson(QStringLiteral("/api/watch_remove"), QStringLiteral("POST"), b);
            refreshState();
        });
        watchTable->setCellWidget(r, 6, rb);
        watchTable->setRowHeight(r, 32);
    }

    int unread = 0;
    QString html = QStringLiteral("<style>body{font-family:'Microsoft YaHei UI';font-size:13px;} .m{color:#6c778c;font-size:12px;}</style>");
    if (alerts.isEmpty()) html += QStringLiteral("<p class='m'>暂无退课提醒。关注课程后，系统会在登录状态下每 5 秒检查一次，有余量就自动选上。</p>");
    for (auto v : alerts) {
        auto o = v.toObject();
        const bool isUnread = !o.value(QStringLiteral("read")).toBool();
        if (isUnread) ++unread;
        html += QStringLiteral("<div style='padding:8px 10px; border-bottom:1px solid #eef1f6;%1'>%2<b>%3</b> <span class='m'>%4</span><br>%5</div>")
            .arg(isUnread ? QStringLiteral(" background:#fff2f4;") : QString(),
                 isUnread ? QStringLiteral("<span style='color:#a51c30;font-weight:700;'>[新]</span> ") : QString(),
                 o.value(QStringLiteral("courseName")).toString().toHtmlEscaped(),
                 o.value(QStringLiteral("time")).toString().toHtmlEscaped(),
                 o.value(QStringLiteral("message")).toString().toHtmlEscaped());
    }
    alertBox->setHtml(html);
    tabs->setTabText(5, QStringLiteral("06 · 余量报警") + (unread ? QStringLiteral(" (%1)").arg(unread) : QString()));

    int maxId = 0;
    QStringList fresh;
    for (auto v : alerts) {
        auto o = v.toObject();
        const int id = o.value(QStringLiteral("id")).toInt();
        maxId = qMax(maxId, id);
        if (lastAlertId >= 0 && id > lastAlertId) fresh << o.value(QStringLiteral("message")).toString();
    }
    if (lastAlertId < 0) lastAlertId = maxId;
    if (maxId == 0) lastAlertId = 0;
    else if (!fresh.isEmpty()) {
        lastAlertId = maxId;
        if (tray) tray->showMessage(QStringLiteral("退课名额提醒"), fresh.join(QStringLiteral("\n")), QSystemTrayIcon::Information, 8000);
        QApplication::beep();
        statusBar()->showMessage(QStringLiteral("退课名额提醒：") + fresh.join(QStringLiteral(" | ")), 8000);
    }
}

void MainWindow::applyState()
{
    auto login = state.value(QStringLiteral("login")).toObject();
    auto student = login.value(QStringLiteral("student")).toObject();
    auto term = login.value(QStringLiteral("term")).toObject();
    auto counts = state.value(QStringLiteral("counts")).toObject();
    auto ff = counts.value(QStringLiteral("filter")).toObject();

    backendChip->setText(QStringLiteral("● 本地服务已连接"));
    backendChip->setObjectName(QStringLiteral("ChipOk"));
    chipTerm->setText(term.value(QStringLiteral("termName")).toString().isEmpty() ? QStringLiteral("—") : term.value(QStringLiteral("termName")).toString());
    if (login.value(QStringLiteral("verified")).toBool()) {
        chipLogin->setText(QStringLiteral("● ") + student.value(QStringLiteral("studentName")).toString() + QStringLiteral(" · ") + student.value(QStringLiteral("studentId")).toString());
        chipLogin->setObjectName(QStringLiteral("ChipOk"));
    } else {
        chipLogin->setText(QStringLiteral("未验证登录态"));
        chipLogin->setObjectName(QStringLiteral("ChipWarn"));
    }
    chipLogin->style()->unpolish(chipLogin); chipLogin->style()->polish(chipLogin);
    backendChip->style()->unpolish(backendChip); backendChip->style()->polish(backendChip);

    statCatalog->setText(QLocale().toString(counts.value(QStringLiteral("catalog")).toInt()));
    const auto catalogMeta = state.value(QStringLiteral("catalogMeta")).toObject();
    const QString catalogAt = catalogMeta.value(QStringLiteral("fetchedAt")).toString();
    const bool catalogOffline = catalogMeta.value(QStringLiteral("source")).toString() == QStringLiteral("offline");
    const int capCount = counts.value(QStringLiteral("capacity")).toInt();
    statCatalogSub->setText((catalogAt.isEmpty() ? QStringLiteral("尚未拉取全校课表")
                            : (catalogOffline ? QStringLiteral("离线快照 ") : QStringLiteral("快照 ")) + catalogAt)
        + (capCount > 0 ? QStringLiteral(" · 名额 %1").arg(capCount) : QStringLiteral(" · 名额未刷新")));
    statEligible->setText(QLocale().toString(ff.value(QStringLiteral("eligible")).toInt()));
    statEligibleSub->setText(QStringLiteral("已申请 ") + QString::number(ff.value(QStringLiteral("already")).toInt()) + QStringLiteral(" · 冲突 ") + QString::number(ff.value(QStringLiteral("conflict")).toInt()) + QStringLiteral(" · 已满 ") + QString::number(ff.value(QStringLiteral("full")).toInt()));
    statApplied->setText(QString::number(counts.value(QStringLiteral("applied")).toInt()));
    if (login.value(QStringLiteral("verified")).toBool())
        statAppliedSub->setText(QStringLiteral("已申请学分 ") + jstr(student.value(QStringLiteral("currentApplyNum"))) + QStringLiteral(" / 上限 ") + jstr(student.value(QStringLiteral("chooseMax"))));
    else statAppliedSub->setText(QStringLiteral("尚未验证登录态"));
    statSelected->setText(QString::number(counts.value(QStringLiteral("selected")).toInt()));
    statSelectedSub->setText(QStringLiteral("已占 ") + QString::number(counts.value(QStringLiteral("occupiedSlots")).toInt()) + QStringLiteral(" 个节次"));

    if (login.value(QStringLiteral("verified")).toBool()) {
        identityBody->setText(QStringLiteral("%1 · %2\n%3 · %4 · %5\n已申请学分 %6 / 上限 %7")
            .arg(student.value(QStringLiteral("studentName")).toString(), student.value(QStringLiteral("studentId")).toString(),
                 student.value(QStringLiteral("collegeName")).toString(), student.value(QStringLiteral("majorName")).toString(),
                 student.value(QStringLiteral("className")).toString(), jstr(student.value(QStringLiteral("currentApplyNum"))),
                 jstr(student.value(QStringLiteral("chooseMax")))));
    } else identityBody->setText(QStringLiteral("尚未验证登录态。到「设置」页使用账号密码登录或粘贴 Cookie 验证。"));
    if (login.value(QStringLiteral("verified")).toBool()) {
        const QString phaseText = login.value(QStringLiteral("phaseText")).toString();
        const QString phaseLine = phaseText.isEmpty()
            ? (login.value(QStringLiteral("chooseTime")).toBool() ? QStringLiteral("● 当前在选课时间内") : QStringLiteral("○ 当前不在选课时间"))
            : phaseText;
        windowBody->setText(QStringLiteral("%1 · %2\n%3 → %4\n%5")
            .arg(term.value(QStringLiteral("termName")).toString(), term.value(QStringLiteral("courseModeText")).toString(),
                 term.value(QStringLiteral("courseBeginTime")).toString(), term.value(QStringLiteral("courseEndTime")).toString(),
                 phaseLine));
    } else windowBody->setText(QStringLiteral("尚未验证登录态。到「设置」页使用账号密码登录或粘贴 Cookie 验证。"));

    auto tt = state.value(QStringLiteral("timetable")).toArray();
    auto ttc = state.value(QStringLiteral("timetableCourses")).toArray();
    auto myMeta = state.value(QStringLiteral("myMeta")).toObject();
    timetableTitle->setText(QStringLiteral("我的课表 · %1 门已报上 · %2 个时间块").arg(ttc.size()).arg(tt.size()));
    QString timetablePage;
    if (!ttc.isEmpty()) {
        timetablePage += QStringLiteral("<div style='font-size:12px; color:#52607a; margin-bottom:5px;'>按登录用户 %1 检索到 %2 门已报上的课%3</div>")
            .arg(myMeta.value(QStringLiteral("studentName")).toString().toHtmlEscaped())
            .arg(ttc.size())
            .arg(myMeta.value(QStringLiteral("fetchedAt")).toString().isEmpty()
                     ? QString() : QStringLiteral(" · ") + myMeta.value(QStringLiteral("fetchedAt")).toString().toHtmlEscaped());
    }
    timetablePage += timetableHtml(tt, QJsonArray(), state.value(QStringLiteral("now")).toString());
    if (!ttc.isEmpty()) {
        timetablePage += QStringLiteral("<div style='font-size:12px; color:#334155; margin-top:10px;'><b>已报上的课程（含时间待定的课程）</b></div>");
        for (const auto &v : ttc) {
            auto o = v.toObject();
            QString tp = o.value(QStringLiteral("classTimePlace")).toString().toHtmlEscaped();
            tp.replace(QStringLiteral("\n"), QStringLiteral("<br/>"));
            if (tp.isEmpty()) tp = QStringLiteral("时间待定");
            timetablePage += QStringLiteral("<div style='font-size:12px; margin-top:4px; padding:4px 6px; border:1px solid #d9e1ec;'>")
                + QStringLiteral("<b>%1</b> %2%3 · <span style='color:#52607a;'>%4</span></div>")
                    .arg(o.value(QStringLiteral("teachId")).toString().toHtmlEscaped(),
                         o.value(QStringLiteral("courseName")).toString().toHtmlEscaped(),
                         o.value(QStringLiteral("staffName")).toString().isEmpty()
                             ? QString() : QStringLiteral(" · ") + o.value(QStringLiteral("staffName")).toString().toHtmlEscaped(),
                         tp);
        }
    }
    timetableText->setHtml(timetablePage);

    if (!facetsLoaded) {
        auto fc = state.value(QStringLiteral("facets")).toObject();
        catalogType->addItem(QStringLiteral("全部类型"), QString());
        catalogCampus->addItem(QStringLiteral("全部校区"), QString());
        for (auto v : fc.value(QStringLiteral("types")).toArray()) { auto o = v.toObject(); catalogType->addItem(o.value(QStringLiteral("name")).toString() + QStringLiteral(" (%1)").arg(o.value(QStringLiteral("count")).toInt()), o.value(QStringLiteral("name")).toString()); }
        for (auto v : fc.value(QStringLiteral("campuses")).toArray()) { auto o = v.toObject(); catalogCampus->addItem(o.value(QStringLiteral("name")).toString() + QStringLiteral(" (%1)").arg(o.value(QStringLiteral("count")).toInt()), o.value(QStringLiteral("name")).toString()); }
        facetsLoaded = true;
    }

    auto settings = state.value(QStringLiteral("settings")).toObject();
    if (!settingsLoaded) {
        spinThreads->setValue(settings.value(QStringLiteral("threads")).toInt(8));
        spinDelayMin->setValue(settings.value(QStringLiteral("delay_min_ms")).toInt(120));
        spinDelayMax->setValue(settings.value(QStringLiteral("delay_max_ms")).toInt(420));
        spinDuration->setValue(settings.value(QStringLiteral("duration_sec")).toInt(0));
        chkIgnore->setChecked(settings.value(QStringLiteral("ignore_time_conflict")).toBool(false));
        chkStopAll->setChecked(settings.value(QStringLiteral("stop_on_all_success")).toBool(true));
        cookieEdit->setPlainText(settings.value(QStringLiteral("cookie")).toString());
        settingsLoaded = true;
    }

    auto q = state.value(QStringLiteral("queue")).toArray();
    queueSummary->setText(QStringLiteral("队列 %1 个教学班 · 启用 %2").arg(q.size()).arg([&](){ int n = 0; for (auto v : q) if (v.toObject().value(QStringLiteral("enabled")).toBool(true) && !v.toObject().value(QStringLiteral("success")).toBool(false)) n++; return n; }()));
    QString qkey;
    for (auto v : q) { auto o = v.toObject(); qkey += o.value(QStringLiteral("teachId")).toString() + (o.value(QStringLiteral("enabled")).toBool(true) ? QStringLiteral("|1;") : QStringLiteral("|0;")); }
    if (qkey != lastQueueKey) { lastQueueKey = qkey; fillQueueTable(q); }
    else {
        for (int r = 0; r < q.size() && r < queueTable->rowCount(); ++r) {
            auto o = q.at(r).toObject();
            if (auto *it = queueTable->item(r, 5)) it->setText(queueStateText(o.value(QStringLiteral("state")).toString()));
            if (auto *it = queueTable->item(r, 6)) it->setText(QString::number(o.value(QStringLiteral("attempts")).toInt()));
        }
    }

    auto gs = state.value(QStringLiteral("grab")).toObject();
    bool running = gs.value(QStringLiteral("running")).toBool();
    startBtn->setEnabled(!running); stopBtn->setEnabled(running);
    auto st = gs.value(QStringLiteral("stats")).toObject();
    grabState->setText(running ? QStringLiteral("引擎：● 正在抢课") : (gs.value(QStringLiteral("stopReason")).toString().isEmpty() ? QStringLiteral("引擎：待机") : QStringLiteral("引擎：已停止（") + gs.value(QStringLiteral("stopReason")).toString() + QStringLiteral("）")));
    grabStats->setText(QStringLiteral("尝试 %1 · 成功 %2 · 速率 %3 次/秒 · 已运行 %4 秒 · 线程 %5 · 延迟 %6–%7 ms")
        .arg(st.value(QStringLiteral("attempts")).toInt()).arg(st.value(QStringLiteral("success")).toInt()).arg(st.value(QStringLiteral("rate")).toDouble()).arg(gs.value(QStringLiteral("elapsed")).toDouble())
        .arg(gs.value(QStringLiteral("config")).toObject().value(QStringLiteral("threads")).toInt()).arg(gs.value(QStringLiteral("config")).toObject().value(QStringLiteral("delayMinMs")).toInt()).arg(gs.value(QStringLiteral("config")).toObject().value(QStringLiteral("delayMaxMs")).toInt()));
    QStringList logs;
    for (auto v : gs.value(QStringLiteral("logs")).toArray()) {
        auto o = v.toObject();
        logs << QStringLiteral("[%1] %2 %3 %4 %5 ms | %6").arg(o.value(QStringLiteral("time")).toString(), o.value(QStringLiteral("thread")).toString(), o.value(QStringLiteral("teachId")).toString(), o.value(QStringLiteral("kind")).toString(), QString::number(o.value(QStringLiteral("ms")).toDouble()), o.value(QStringLiteral("message")).toString());
    }
    if (logBox->toPlainText() != logs.join(QStringLiteral("\n"))) logBox->setPlainText(logs.join(QStringLiteral("\n")));
    syncPickedViews();
    renderPlanTimetable();
    renderWatch();

    auto hs = state.value(QStringLiteral("huoshui")).toObject();
    const bool hsRunning = hs.value(QStringLiteral("running")).toBool();
    if (huoshuiSummary) {
        huoshuiSummary->setText(hs.value(QStringLiteral("fetchedAt")).toString().isEmpty()
            ? QStringLiteral("活水评分尚未拉取")
            : QStringLiteral("活水评分：%1 位老师 · %2").arg(hs.value(QStringLiteral("teacherCount")).toInt()).arg(hs.value(QStringLiteral("fetchedAt")).toString()));
    }
    if (wasHuoshuiRunning && !hsRunning) {
        if (hs.value(QStringLiteral("ok")).toBool()) {
            statusBar()->showMessage(QStringLiteral("活水评分已更新：%1 位老师有评分").arg(hs.value(QStringLiteral("teacherCount")).toInt()));
            loadCatalog(catalogPage);
            loadFilter();
            loadPlanNames();
        } else {
            statusBar()->showMessage(QStringLiteral("活水评分刷新失败：") + hs.value(QStringLiteral("message")).toString());
        }
    }
    wasHuoshuiRunning = hsRunning;

    auto fetch = state.value(QStringLiteral("fetch")).toObject();
    const bool fetching = fetch.value(QStringLiteral("running")).toBool();
    if (wasFetching && !fetching && fetch.value(QStringLiteral("ok")).toBool()) {
        loadCatalog(1);
        loadFilter();
        loadPlanNames();
    }
    wasFetching = fetching;

    if (!tourChecked && state.contains(QStringLiteral("tourSeen"))) {
        tourChecked = true;
        if (autoTour && !state.value(QStringLiteral("tourSeen")).toBool()) {
            QTimer::singleShot(350, this, [this]() {
                if (state.value(QStringLiteral("tourSeen")).toBool()) return;
                showGuideDialog(this);
                state.insert(QStringLiteral("tourSeen"), true);
                QJsonObject empty;
                httpJson(QStringLiteral("/api/tour_seen"), QStringLiteral("POST"), empty);
            });
        }
    }
}

void MainWindow::loadCatalog(int page)
{
    QUrlQuery q; q.addQueryItem(QStringLiteral("q"), catalogSearch->text().trimmed());
    q.addQueryItem(QStringLiteral("courseType"), catalogType->currentData().toString());
    q.addQueryItem(QStringLiteral("campusName"), catalogCampus->currentData().toString());
    q.addQueryItem(QStringLiteral("page"), QString::number(page));
    q.addQueryItem(QStringLiteral("pageSize"), QStringLiteral("50"));
    auto d = httpJson(QStringLiteral("/api/catalog?") + q.toString(QUrl::FullyEncoded));
    if (!d.value(QStringLiteral("ok")).toBool()) { statusBar()->showMessage(d.value(QStringLiteral("error")).toString()); return; }
    catalogPage = d.value(QStringLiteral("page")).toInt(); catalogTotal = d.value(QStringLiteral("total")).toInt();
    auto items = d.value(QStringLiteral("items")).toArray();
    catalogTable->setRowCount(items.size());
    for (int r = 0; r < items.size(); ++r) {
        auto o = items.at(r).toObject(); auto tid = o.value(QStringLiteral("teachId")).toString();
        auto *first = new QTableWidgetItem(tid); catalogTable->setItem(r, 0, first);
        catalogTable->setItem(r, 1, new QTableWidgetItem(o.value(QStringLiteral("courseName")).toString()));
        catalogTable->setItem(r, 2, new QTableWidgetItem(o.value(QStringLiteral("courseCode")).toString()));
        catalogTable->setItem(r, 3, new QTableWidgetItem(teacherLabel(o)));
        catalogTable->setItem(r, 4, new QTableWidgetItem(jstr(o.value(QStringLiteral("creditHour")))));
        catalogTable->setItem(r, 5, new QTableWidgetItem(o.value(QStringLiteral("courseType")).toString()));
        catalogTable->setItem(r, 6, new QTableWidgetItem(o.value(QStringLiteral("classTimePlace")).toString()));
        auto rem = o.value(QStringLiteral("remaining"));
        catalogTable->setItem(r, 7, new QTableWidgetItem(rem.isNull() ? QStringLiteral("未公布") : QStringLiteral("%1 / %2").arg(rem.toInt()).arg(o.value(QStringLiteral("fullNumber")).toInt())));
        auto *b = new QPushButton(QStringLiteral("加入队列")); b->setStyleSheet(QStringLiteral("padding:2px 8px; font-size:12px;"));
        connect(b, &QPushButton::clicked, this, [this, tid]() {
            QJsonArray ids; ids.append(tid); QJsonObject body; body.insert(QStringLiteral("teachIds"), ids);
            auto rr = httpJson(QStringLiteral("/api/queue_add"), QStringLiteral("POST"), body);
            statusBar()->showMessage(rr.value(QStringLiteral("ok")).toBool() ? QStringLiteral("已加入抢课队列：") + tid : rr.value(QStringLiteral("error")).toString());
            refreshState();
        });
        catalogTable->setCellWidget(r, 8, b);
    }
    catalogTable->resizeRowsToContents();
    int pages = qMax(1, (catalogTotal + 49) / 50);
    catalogSummary->setText(QStringLiteral("共 %1 条 · 第 %2 / %3 页 · 每页 50 条").arg(catalogTotal).arg(catalogPage).arg(pages));
    catalogPageInfo->setText(QStringLiteral("第 %1 / %2 页").arg(catalogPage).arg(pages));
    catalogPrev->setEnabled(catalogPage > 1); catalogNext->setEnabled(catalogPage < pages);
}

void MainWindow::loadFilter()
{
    auto d = httpJson(QStringLiteral("/api/filter?limit=5000&scope=all"));
    if (!d.value(QStringLiteral("ok")).toBool()) { filterSummary->setText(QStringLiteral("筛选失败：") + d.value(QStringLiteral("error")).toString()); return; }
    filterAll = d.value(QStringLiteral("items")).toArray();
    if (filterType->count() == 0) {
        QSignalBlocker b1(filterType), b2(filterCollege);
        auto fc = state.value(QStringLiteral("facets")).toObject();
        filterType->addItem(QStringLiteral("全部类型"), QString());
        for (auto v : fc.value(QStringLiteral("types")).toArray()) { auto o = v.toObject(); filterType->addItem(o.value(QStringLiteral("name")).toString() + QStringLiteral(" (%1)").arg(o.value(QStringLiteral("count")).toInt()), o.value(QStringLiteral("name")).toString()); }
        filterCollege->addItem(QStringLiteral("全部学院"), QString());
        for (auto v : fc.value(QStringLiteral("colleges")).toArray()) { auto o = v.toObject(); filterCollege->addItem(o.value(QStringLiteral("name")).toString() + QStringLiteral(" (%1)").arg(o.value(QStringLiteral("count")).toInt()), o.value(QStringLiteral("name")).toString()); }
    }
    renderFilterView();
}

void MainWindow::renderFilterView()
{
    QString kw = filterName->text().trimmed().toLower();
    QString teacher = filterTeacher->text().trimmed().toLower();
    QString seat = filterSeat->currentData().toString();
    QString type = filterType->currentData().toString();
    QString college = filterCollege->currentData().toString();
    int day = filterDay->currentData().toInt();
    bool needRequired = filterRequired->isChecked();
    QVector<int> ids;
    for (int i = 0; i < filterAll.size(); ++i) {
        auto o = filterAll.at(i).toObject();
        QString cn = o.value(QStringLiteral("courseName")).toString();
        QString cc = o.value(QStringLiteral("courseCode")).toString();
        if (!kw.isEmpty() && !cn.toLower().contains(kw) && !cc.toLower().contains(kw)) continue;
        if (!teacher.isEmpty() && !o.value(QStringLiteral("staffName")).toString().toLower().contains(teacher)) continue;
        if (seat == QStringLiteral("eligible") && o.value(QStringLiteral("bucket")).toString() != QStringLiteral("eligible")) continue;
        if (seat == QStringLiteral("pickable") && o.value(QStringLiteral("bucket")).toString() != QStringLiteral("eligible") && o.value(QStringLiteral("bucket")).toString() != QStringLiteral("conflict")) continue;
        if (seat == QStringLiteral("open") && o.value(QStringLiteral("isFull")).toBool()) continue;
        if (seat == QStringLiteral("full") && !o.value(QStringLiteral("isFull")).toBool()) continue;
        if (seat == QStringLiteral("conflict") && o.value(QStringLiteral("bucket")).toString() != QStringLiteral("conflict")) continue;
        if (seat == QStringLiteral("already") && o.value(QStringLiteral("bucket")).toString() != QStringLiteral("already")) continue;
        if (!type.isEmpty() && o.value(QStringLiteral("courseType")).toString() != type) continue;
        if (!college.isEmpty() && o.value(QStringLiteral("collegeName")).toString() != college) continue;
        if (needRequired && !o.value(QStringLiteral("required")).toBool()) continue;
        if (day > 0) {
            bool hit = false;
            for (auto bv : o.value(QStringLiteral("blocks")).toArray()) if (bv.toObject().value(QStringLiteral("day")).toInt() == day) hit = true;
            if (!hit) continue;
        }
        ids.append(i);
    }
    std::sort(ids.begin(), ids.end(), [this](int a, int b) {
        auto x = filterAll.at(a).toObject(), y = filterAll.at(b).toObject();
        int rx = x.value(QStringLiteral("remaining")).isDouble() ? x.value(QStringLiteral("remaining")).toInt() : -1;
        int ry = y.value(QStringLiteral("remaining")).isDouble() ? y.value(QStringLiteral("remaining")).toInt() : -1;
        if (rx != ry) return rx > ry;
        double cx = x.value(QStringLiteral("creditHour")).toDouble(), cy = y.value(QStringLiteral("creditHour")).toDouble();
        if (cx != cy) return cx > cy;
        return x.value(QStringLiteral("courseName")).toString().localeAwareCompare(y.value(QStringLiteral("courseName")).toString()) < 0;
    });
    int shown = qMin(300, ids.size());
    auto st = state.value(QStringLiteral("counts")).toObject().value(QStringLiteral("filter")).toObject();
    filterSummary->setText(QStringLiteral("匹配 %1 条 / 共 %2 条 · 可选 %3 · 已申请 %4 · 冲突 %5 · 已满 %6 · 当前占用 %7 个节次 · 显示前 %8 条")
        .arg(ids.size()).arg(filterAll.size()).arg(st.value(QStringLiteral("eligible")).toInt()).arg(st.value(QStringLiteral("already")).toInt())
        .arg(st.value(QStringLiteral("conflict")).toInt()).arg(st.value(QStringLiteral("full")).toInt()).arg(state.value(QStringLiteral("counts")).toObject().value(QStringLiteral("occupiedSlots")).toInt()).arg(shown));
    filterTable->setRowCount(shown);
    for (int r = 0; r < shown; ++r) {
        auto o = filterAll.at(ids.at(r)).toObject(); auto tid = o.value(QStringLiteral("teachId")).toString();
        QString bucket = o.value(QStringLiteral("bucket")).toString();
        auto *cb = new QCheckBox(); cb->setChecked(pickedIds.contains(tid)); cb->setEnabled(true); if (bucket == QStringLiteral("conflict")) cb->setToolTip(QStringLiteral("与当前课表冲突，可强行勾选")); else if (bucket == QStringLiteral("already")) cb->setToolTip(QStringLiteral("已申请或同课程代码已选，可勾选用于换班排课")); else if (bucket == QStringLiteral("full")) cb->setToolTip(QStringLiteral("已满员，可勾选并尝试抢课"));
        filterTable->setCellWidget(r, 0, cb);
        filterTable->setItem(r, 1, new QTableWidgetItem(tid));
        filterTable->setItem(r, 2, new QTableWidgetItem(o.value(QStringLiteral("courseName")).toString() + (o.value(QStringLiteral("required")).toBool() ? QStringLiteral(" · 必修") : QString())));
        filterTable->setItem(r, 3, new QTableWidgetItem(o.value(QStringLiteral("courseCode")).toString()));
        filterTable->setItem(r, 4, new QTableWidgetItem(teacherLabel(o)));
        filterTable->setItem(r, 5, new QTableWidgetItem(jstr(o.value(QStringLiteral("creditHour")))));
        filterTable->setItem(r, 6, new QTableWidgetItem(o.value(QStringLiteral("courseType")).toString()));
        filterTable->setItem(r, 7, new QTableWidgetItem(o.value(QStringLiteral("classTimePlace")).toString()));
        filterTable->setItem(r, 8, new QTableWidgetItem(o.value(QStringLiteral("remaining")).isNull() ? QStringLiteral("未公布") : QString::number(o.value(QStringLiteral("remaining")).toInt())));
        QString bucketText = bucket == QStringLiteral("eligible") ? QStringLiteral("可选") : bucket == QStringLiteral("already") ? QStringLiteral("已申请") : bucket == QStringLiteral("conflict") ? QStringLiteral("时间冲突 · 可强选") : bucket == QStringLiteral("full") ? QStringLiteral("已满") : bucket;
        filterTable->setItem(r, 9, new QTableWidgetItem(bucketText));
        auto *b = new QPushButton(QStringLiteral("加入队列")); b->setStyleSheet(QStringLiteral("padding:2px 8px; font-size:12px;"));
        connect(b, &QPushButton::clicked, this, [this, tid]() { QJsonArray ids; ids.append(tid); QJsonObject body; body.insert(QStringLiteral("teachIds"), ids); httpJson(QStringLiteral("/api/queue_add"), QStringLiteral("POST"), body); refreshState(); });
        filterTable->setCellWidget(r, 10, b);
        connect(cb, &QCheckBox::toggled, this, [this, tid](bool c) {
            QStringList next = pickedIds;
            if (c) { if (!next.contains(tid)) next.append(tid); } else next.removeAll(tid);
            QJsonArray ids; for (auto &x : next) ids.append(x);
            QJsonObject body; body.insert(QStringLiteral("teachIds"), ids);
            auto rr = httpJson(QStringLiteral("/api/picked"), QStringLiteral("POST"), body);
            if (rr.value(QStringLiteral("ok")).toBool()) {
                pickedIds.clear(); for (auto v : rr.value(QStringLiteral("picked")).toArray()) pickedIds.append(v.toObject().value(QStringLiteral("teachId")).toString());
            } else statusBar()->showMessage(rr.value(QStringLiteral("error")).toString());
            QTimer::singleShot(0, this, [this]() { refreshState(); });
        });
    }
    filterTable->resizeRowsToContents();
}

void MainWindow::syncPickedViews()
{
    pickedIds.clear();
    QStringList names;
    planPickedList->clear();
    for (auto v : state.value(QStringLiteral("picked")).toArray()) {
        auto o = v.toObject(); auto tid = o.value(QStringLiteral("teachId")).toString(); auto cn = o.value(QStringLiteral("courseName")).toString();
        pickedIds.append(tid); if (!names.contains(cn)) names.append(cn);
        auto *it = new QListWidgetItem(QStringLiteral("%1  %2 · %3 · %4").arg(tid, cn, teacherLabel(o), o.value(QStringLiteral("classTimePlace")).toString().replace(QStringLiteral("\n"), QStringLiteral(" / "))));
        it->setData(Qt::UserRole, tid); planPickedList->addItem(it);
    }
    requirements = names;
    filterPickCount->setText(QStringLiteral("已勾选 %1 门").arg(pickedIds.size()));
    planPickedLabel->setText(pickedIds.isEmpty() ? QStringLiteral("已勾选的课（0）：请先到「智能筛选」勾选能选的课。") : QStringLiteral("已勾选的课（%1）：%2").arg(pickedIds.size()).arg(names.join(QStringLiteral("、"))));
    for (int r = 0; r < filterTable->rowCount(); ++r) {
        if (auto *cb = qobject_cast<QCheckBox *>(filterTable->cellWidget(r, 0))) {
            QSignalBlocker b(cb); cb->setChecked(pickedIds.contains(filterTable->item(r, 1)->text()));
        }
    }
}

void MainWindow::renderPlanTimetable()
{
    QJsonArray dashed;
    QJsonArray solid = state.value(QStringLiteral("timetable")).toArray();
    int solIndex = 0;
    if (planPreview >= 0 && planPreview < lastSolutions.size()) {
        auto so = lastSolutions.at(planPreview).toObject();
        solIndex = so.value(QStringLiteral("index")).toInt();
        auto items = so.value(QStringLiteral("items")).toArray();
        QSet<QString> codes;
        for (auto iv : items) codes.insert(iv.toObject().value(QStringLiteral("courseCode")).toString());
        QJsonArray kept;
        for (auto sv : solid) {
            auto o = sv.toObject();
            if (!codes.contains(o.value(QStringLiteral("courseCode")).toString())) kept.append(sv);
        }
        for (auto iv : items) {
            auto io = iv.toObject();
            bool current = io.value(QStringLiteral("hasApplied")).toBool() || io.value(QStringLiteral("hasSelected")).toBool();
            for (auto bv : io.value(QStringLiteral("blocks")).toArray()) {
                auto b = bv.toObject();
                b.insert(QStringLiteral("courseName"), io.value(QStringLiteral("name")));
                b.insert(QStringLiteral("staffName"), io.value(QStringLiteral("staffName")));
                b.insert(QStringLiteral("huoshuiScore"), io.value(QStringLiteral("huoshuiScore")));
                b.insert(QStringLiteral("huoshuiReviews"), io.value(QStringLiteral("huoshuiReviews")));
                b.insert(QStringLiteral("teachId"), io.value(QStringLiteral("teachId")));
                b.insert(QStringLiteral("courseCode"), io.value(QStringLiteral("courseCode")));
                if (current) kept.append(b); else dashed.append(b);
            }
        }
        solid = kept;
    }
    planTimetable->setHtml(timetableHtml(solid, dashed, state.value(QStringLiteral("now")).toString()));
    if (planPreview >= 0 && planPreview < lastSolutions.size()) planTimetableTitle->setText(QStringLiteral("方案 %1 课表预览 · 实线=已选，红色虚线=方案待排").arg(solIndex));
    else planTimetableTitle->setText(QStringLiteral("方案课表预览 · 实线=已选，红色虚线=方案待排"));
    planStepPrev->setEnabled(!lastSolutions.isEmpty() && (planPreview > 0 || planOffset > 0 || planPreview < 0));
    planStepNext->setEnabled(!lastSolutions.isEmpty() && (planPreview < 0 || planPreview + 1 < lastSolutions.size() || planOffset + lastSolutions.size() < planTotal));
}

void MainWindow::loadPlanPage(int offset, int previewIndex)
{
    if (pickedIds.isEmpty()) { QMessageBox::information(this, QStringLiteral("提示"), QStringLiteral("请先到「03 · 智能筛选」页面勾选能选的课。")); return; }
    planResult->setPlainText(QStringLiteral("正在排课…"));
    QJsonObject b;
    b.insert(QStringLiteral("requirements"), QJsonArray::fromStringList(requirements));
    b.insert(QStringLiteral("pageSize"), planLimit);
    b.insert(QStringLiteral("offset"), qMax(0, offset));
    auto d = httpJson(QStringLiteral("/api/plan"), QStringLiteral("POST"), b);
    if (!d.value(QStringLiteral("ok")).toBool()) { planResult->setPlainText(d.value(QStringLiteral("error")).toString()); return; }
    planTotal = d.value(QStringLiteral("total")).toInt();
    planOffset = d.value(QStringLiteral("offset")).toInt();
    planLimit = d.value(QStringLiteral("limit")).toInt(planLimit);
    lastSolutions = d.value(QStringLiteral("solutions")).toArray();
    planChoice->clear(); planAddBtn->setEnabled(false); planPreview = -1;
    QString html = QStringLiteral("<h3 style='color:#101a2c'>%1</h3>").arg(d.value(QStringLiteral("message")).toString().toHtmlEscaped());
    auto cc = d.value(QStringLiteral("candidateCodeCounts")).toObject();
    int candTotal = 0; for (auto v : cc) candTotal += v.toInt();
    if (!cc.isEmpty()) html += QStringLiteral("<p style='color:#52607a'>候选范围：%1 个课程代码 · %2 个已勾选教学班（仅来自已勾选；已剔除满员及与其它已选课程冲突的教学班）</p>").arg(cc.size()).arg(candTotal);
    auto unresolved = d.value(QStringLiteral("unresolved")).toArray();
    if (!unresolved.isEmpty()) {
        QStringList us; for (auto v : unresolved) us << v.toString();
        html += QStringLiteral("<p style='color:#a66a10'>没有可选教学班：%1</p>").arg(us.join(QStringLiteral("、")).toHtmlEscaped());
    }
    for (auto sv : lastSolutions) {
        auto so = sv.toObject(); auto items = so.value(QStringLiteral("items")).toArray();
        html += QStringLiteral("<p><b>方案 %1 · %2 学分</b></p>").arg(so.value(QStringLiteral("index")).toInt()).arg(so.value(QStringLiteral("totalCredit")).toDouble());
        html += QStringLiteral("<table border='0' cellspacing='0' cellpadding='3' width='100%'>");
        for (auto iv : items) {
            auto io = iv.toObject();
            bool current = io.value(QStringLiteral("hasApplied")).toBool() || io.value(QStringLiteral("hasSelected")).toBool();
            QString nm = io.value(QStringLiteral("name")).toString().toHtmlEscaped() + QStringLiteral(" <span style='color:#6b7c93'>") + io.value(QStringLiteral("courseCode")).toString().toHtmlEscaped() + QStringLiteral("</span>");
            QString staff = teacherLabel(io).toHtmlEscaped() + (current ? QStringLiteral(" <span style='color:#1a7f37'>[当前]</span>") : QString());
            html += QStringLiteral("<tr><td><b>%1</b></td><td>%2</td><td>%3</td><td>%4</td><td>%5</td></tr>")
                .arg(nm, io.value(QStringLiteral("teachId")).toString().toHtmlEscaped(), staff, io.value(QStringLiteral("classTimePlace")).toString().toHtmlEscaped(), io.value(QStringLiteral("teachClassName")).toString().toHtmlEscaped());
        }
        html += QStringLiteral("</table>");
        planChoice->addItem(QStringLiteral("方案 %1 · %2 学分").arg(so.value(QStringLiteral("index")).toInt()).arg(so.value(QStringLiteral("totalCredit")).toDouble()));
    }
    planResult->setHtml(html);
    planAddBtn->setEnabled(!lastSolutions.isEmpty());
    if (!lastSolutions.isEmpty()) planChoice->setCurrentIndex(previewIndex < 0 ? lastSolutions.size() - 1 : qMin(previewIndex, lastSolutions.size() - 1));
    planPreview = planChoice->currentIndex();
    if (planTotal > 0 && !lastSolutions.isEmpty()) {
        int pageNo = planOffset / planLimit + 1;
        int totalPages = (planTotal + planLimit - 1) / planLimit;
        planPageInfo->setText(QStringLiteral("第 %1 / %2 页 · 第 %3–%4 套 / 共 %5 套").arg(pageNo).arg(totalPages).arg(planOffset + 1).arg(planOffset + lastSolutions.size()).arg(planTotal));
    } else {
        planPageInfo->setText(QStringLiteral("共 0 套方案"));
    }
    planPrevBtn->setEnabled(planOffset > 0 && !lastSolutions.isEmpty());
    planNextBtn->setEnabled(!lastSolutions.isEmpty() && planOffset + lastSolutions.size() < planTotal);
    renderPlanTimetable();
}

void MainWindow::loadPlanNames()
{
    syncPickedViews();
}

void MainWindow::saveSettings(bool includeCookie)
{
    QJsonObject b;
    b.insert(QStringLiteral("threads"), spinThreads->value()); b.insert(QStringLiteral("delay_min_ms"), spinDelayMin->value());
    b.insert(QStringLiteral("delay_max_ms"), spinDelayMax->value()); b.insert(QStringLiteral("duration_sec"), spinDuration->value());
    b.insert(QStringLiteral("ignore_time_conflict"), chkIgnore->isChecked()); b.insert(QStringLiteral("stop_on_all_success"), chkStopAll->isChecked());
    if (includeCookie) b.insert(QStringLiteral("cookie"), cookieEdit->toPlainText().trimmed());
    auto d = httpJson(QStringLiteral("/api/settings"), QStringLiteral("POST"), b);
    bool ok = d.value(QStringLiteral("ok")).toBool();
    settingsMsg->setText(ok ? QStringLiteral("已保存") : d.value(QStringLiteral("error")).toString());
    statusBar()->showMessage(ok ? QStringLiteral("设置已保存") : QStringLiteral("设置保存失败：") + d.value(QStringLiteral("error")).toString());
    refreshState();
}

void MainWindow::startGrab()
{
    auto ans = QMessageBox::question(this, QStringLiteral("确认开始抢课"),
        QStringLiteral("将按当前线程数、延迟和队列，向选课系统发送真实选课请求。\n\n线程数：%1　延迟：%2–%3 ms\n\n确认开始吗？").arg(spinThreads->value()).arg(spinDelayMin->value()).arg(spinDelayMax->value()),
        QMessageBox::Yes | QMessageBox::No, QMessageBox::No);
    if (ans != QMessageBox::Yes) return;
    QJsonObject b;
    b.insert(QStringLiteral("threads"), spinThreads->value()); b.insert(QStringLiteral("delay_min_ms"), spinDelayMin->value()); b.insert(QStringLiteral("delay_max_ms"), spinDelayMax->value());
    b.insert(QStringLiteral("duration_sec"), spinDuration->value()); b.insert(QStringLiteral("ignore_time_conflict"), chkIgnore->isChecked()); b.insert(QStringLiteral("stop_on_all_success"), chkStopAll->isChecked());
    auto d = httpJson(QStringLiteral("/api/grab_start"), QStringLiteral("POST"), b);
    statusBar()->showMessage(d.value(QStringLiteral("ok")).toBool() ? QStringLiteral("抢课任务已开始") : d.value(QStringLiteral("error")).toString());
    refreshState();
}

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);
    QCoreApplication::setOrganizationName(QStringLiteral("auto_class"));
    QCoreApplication::setApplicationName(QStringLiteral("AutoClassQt"));
    app.setStyle(QStringLiteral("Fusion"));
    QFont f(QStringLiteral("Microsoft YaHei UI")); f.setPointSize(10); app.setFont(f);
    app.setStyleSheet(QString::fromUtf8(APP_QSS));

    QCommandLineParser parser;
    parser.setApplicationDescription(QStringLiteral("交大抢课台 Qt 桌面版"));
    parser.addHelpOption();
    parser.addOption(QCommandLineOption(QStringList{QStringLiteral("api")}, QStringLiteral("本地服务地址"), QStringLiteral("url"), QStringLiteral("http://127.0.0.1:8767")));
    parser.addOption(QCommandLineOption(QStringList{QStringLiteral("screenshot")}, QStringLiteral("截图保存路径（自检用）"), QStringLiteral("path")));
    parser.addOption(QCommandLineOption(QStringList{QStringLiteral("tab")}, QStringLiteral("启动后显示的标签页序号 0-6"), QStringLiteral("n"), QStringLiteral("0")));
    parser.addOption(QCommandLineOption(QStringList{QStringLiteral("auto-plan")}, QStringLiteral("截图前自动点击开始智能排课（自检用）")));
    parser.addOption(QCommandLineOption(QStringList{QStringLiteral("auto-step")}, QStringLiteral("自检：排课完成后点击下一个方案")));
    parser.addOption(QCommandLineOption(QStringList{QStringLiteral("demo-conflict")}, QStringLiteral("自检：筛选计算机组成并勾选第一个冲突课")));
    parser.process(app);

    MainWindow w(parser.value(QStringLiteral("api")), parser.isSet(QStringLiteral("api")));
    if (!w.ensureBackend()) w.statusBar()->showMessage(QStringLiteral("本地服务未连接：请确认程序目录可写、Python 3.10+ 在 PATH，或指定 --api 地址"));
    w.autoTour = !parser.isSet(QStringLiteral("screenshot"));
    w.loadAllInitial();
    QString shot = parser.value(QStringLiteral("screenshot"));
    if (!shot.isEmpty()) w.setFixedSize(1440, 940);
    w.show();
    w.goTab(parser.value(QStringLiteral("tab")).toInt());
    if (!shot.isEmpty()) w.setFixedSize(1440, 940);
    if (parser.isSet(QStringLiteral("auto-plan"))) {
        QTimer::singleShot(400, &w, [&w]() {
            if (auto *b = w.findChild<QPushButton *>(QStringLiteral("PlanRunButton"))) b->click();
        });
    }
    if (parser.isSet(QStringLiteral("auto-step"))) {
        QTimer::singleShot(1100, &w, [&w]() {
            if (auto *b = w.findChild<QPushButton *>(QStringLiteral("PlanStepNextButton"))) if (b->isEnabled()) b->click();
        });
    }
    if (parser.isSet(QStringLiteral("demo-conflict"))) {
        QTimer::singleShot(300, &w, [&w]() { w.setFilterForShot(QStringLiteral("计算机组成"), QStringLiteral("all")); w.pickFirstConflictForShot(); });
    }
    if (!shot.isEmpty()) {
        QTimer::singleShot(1800, &w, [&w, shot]() { w.grab().save(shot); QApplication::quit(); });
    }
    return app.exec();
}
