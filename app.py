# -*- coding: utf-8 -*-
"""交大抢课台 —— 本地 Web 服务入口。

启动:  python app.py           (默认 http://127.0.0.1:8765 , 自动打开浏览器)
       python app.py --no-browser --port 8765
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import math
import os
import threading
import time
import traceback
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from core import (
    ApiError, SwjtuAPI, GrabEngine, slots_of, conflict_with, occupied_slots,
    filter_courses, plan_schedule, is_rate_limited, json_load, json_dump, now_str, is_full,
    parse_time_blocks, remaining_seats, pre_cancel_ids, classify_result, merge_selected_picked,
    fetch_huoshui_teachers,
)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
WEB = ROOT / "webui"
LOGS = ROOT / "logs"
LOGS.mkdir(exist_ok=True)
DATA.mkdir(exist_ok=True)

LOCK = threading.RLock()

DEFAULT_STATE = {
    "cookie": "",
    "threads": 8,
    "delay_min_ms": 120,
    "delay_max_ms": 420,
    "ignore_time_conflict": False,
    "auto_cancel": True,
    "duration_sec": 0,
    "stop_on_all_success": True,
    "termId": "126",
    "requirements": [],
    "picked": [],
    "pickedSeeded": False,
    "tour_seen": False,
    "queue": [],
    "watch": [],
}

STATE_FILE = DATA / "user_state.json"
STATE = json_load(str(STATE_FILE), None) or dict(DEFAULT_STATE)
for _k, _v in DEFAULT_STATE.items():
    STATE.setdefault(_k, copy.deepcopy(_v))


def _load_json_file(name: str, default=None):
    return json_load(str(DATA / name), default)


COURSES_DOC = _load_json_file("courses_126.json", {}) or {}
OFFLINE_DOC = _load_json_file("course_schedule_126.json", {}) or {}
OFFLINE_COURSES = _load_json_file("all_courses_126.json", []) or []
if COURSES_DOC.get("courses"):
    CATALOG: list = list(COURSES_DOC.get("courses") or [])
    CATALOG_META = {k: COURSES_DOC.get(k) for k in ("termId", "termName", "fetchedAt", "total")}
    CATALOG_META["source"] = "live"
elif OFFLINE_COURSES:
    CATALOG = list(OFFLINE_COURSES)
    CATALOG_META = {
        "termId": str(OFFLINE_DOC.get("termId") or "126"),
        "termName": OFFLINE_DOC.get("termName") or "",
        "fetchedAt": OFFLINE_DOC.get("fetchedAt") or "",
        "total": len(CATALOG), "source": "offline",
    }
else:
    CATALOG = []
    CATALOG_META = {"termId": "126", "termName": "", "fetchedAt": "", "total": 0, "source": "none"}
CAP_DOC = _load_json_file("capacity_126.json", {}) or {}
CAPACITY: dict = dict(CAP_DOC.get("items") or {})
CAP_META = {"fetchedAt": CAP_DOC.get("fetchedAt", "")}
PREF_DOC = _load_json_file("preferred_126.json", {}) or {}
PREFERRED: list = list(PREF_DOC.get("items") or [])
MY_DOC = _load_json_file("my_courses_126.json", {}) or {}
MY_COURSES: list = list(MY_DOC.get("items") or [])
STU_DOC = _load_json_file("student_126.json", {}) or {}
PARAM_DOC = _load_json_file("parameters_126.json", {}) or {}
HUOSHUI_FILE = DATA / "huoshui_teachers.json"
HUOSHUI_DOC = _load_json_file("huoshui_teachers.json", {}) or {}
HUOSHUI_TEACHERS = dict(HUOSHUI_DOC.get("teachers") or {})
HUOSHUI_STATE = {"running": False, "message": "", "ok": None}
ENRICHED: list = []
WATCH_PREV: dict[str, dict] = {}
ALERTS: list[dict] = []
WATCH_SEQ = 0
WATCH_STATE = {"checking": False, "lastCheck": "", "lastError": "", "lastTs": 0.0,
               "interval": 5, "lastResult": ""}


def rebuild_enriched():
    """把容量字段合并进课程表，并用「我的申请」修正 hasApplied 状态。"""
    global ENRICHED
    pref_map = {str(p.get("teachId")): p for p in PREFERRED}
    my_map = {str(m.get("teachId")): m for m in MY_COURSES}
    out = []
    for c in CATALOG:
        d = dict(c)
        cp = CAPACITY.get(str(d.get("teachId")), {})
        if cp:
            for k in ("studentNumber", "applyNumber", "fullNumber", "hasApplied", "hasSelected"):
                d[k] = cp.get(k)
        p = pref_map.get(str(d.get("teachId")))
        if p is not None:
            d["hasApplied"] = bool(p.get("hasApplied"))
            d["hasSelected"] = bool(p.get("hasSelected"))
        m = my_map.get(str(d.get("teachId")))
        if m is not None:
            d["hasSelected"] = True
            d["hasApplied"] = False
            d["status"] = "已选"
            if not d.get("classTimePlace"):
                d["classTimePlace"] = m.get("classTimePlace") or ""
        hs = HUOSHUI_TEACHERS.get(str(d.get("staffName") or "").strip())
        if hs:
            d["huoshuiScore"] = hs.get("score")
            d["huoshuiReviews"] = int(hs.get("reviews") or 0)
        out.append(d)
    ENRICHED = out


def seed_selected_picked():
    merged = merge_selected_picked(STATE.get("picked") or [], ENRICHED)
    if merged != list(STATE.get("picked") or []):
        STATE["picked"] = merged
        json_dump(str(STATE_FILE), STATE)


rebuild_enriched()
for _wid in STATE.get("watch", []):
    _wr = CAPACITY.get(str(_wid))
    if _wr:
        WATCH_PREV[str(_wid)] = {
            "remaining": remaining_seats(_wr),
            "applyNumber": int(_wr.get("applyNumber") or 0),
            "studentNumber": int(_wr.get("studentNumber") or 0),
            "fullNumber": _wr.get("fullNumber") or 0,
        }
REQUIRED_NAMES = {p.get("courseName") for p in PREFERRED if p.get("courseType") == "必修"}
PREFERRED_IDS = {str(p.get("teachId")) for p in PREFERRED}
DEFAULT_PICKED_IDS = [str(p.get("teachId")) for p in PREFERRED
                      if p.get("courseType") == "必修" and "英语" not in str(p.get("courseName") or "")]
DEFAULT_PICKED_NAMES = list(dict.fromkeys(str(p.get("courseName") or "") for p in PREFERRED
                                            if p.get("courseType") == "必修" and "英语" not in str(p.get("courseName") or "")))
if not STATE.get("pickedSeeded"):
    if not STATE.get("picked"):
        STATE["picked"] = list(DEFAULT_PICKED_IDS)
        STATE["requirements"] = list(DEFAULT_PICKED_NAMES)
    STATE["pickedSeeded"] = True
    json_dump(str(STATE_FILE), STATE)
seed_selected_picked()


def get_login():
    st = STU_DOC.get("student") or {}
    params = PARAM_DOC.get("parameters") or {}
    cfg = (params.get("courseSelectionSysConfig") or {}) if isinstance(params, dict) else {}
    if not st or not str(STATE.get("cookie") or "").strip():
        return {"verified": False, "student": None, "term": None, "chooseTime": None}
    choose = STU_DOC.get("checkChooseTime")
    phase, phase_text = "not_started", "选课未开始"
    if choose is True:
        phase, phase_text = "open", "正在选课"
    else:
        begin, end = str(cfg.get("courseBeginTime") or ""), str(cfg.get("courseEndTime") or "")
        now = datetime.now()
        try:
            bt = datetime.strptime(begin[:19], "%Y-%m-%d %H:%M:%S")
        except Exception:
            bt = None
        try:
            et = datetime.strptime(end[:19], "%Y-%m-%d %H:%M:%S")
        except Exception:
            et = None
        if bt and now < bt:
            phase, phase_text = "not_started", "选课未开始"
        elif et and now > et:
            phase, phase_text = "ended", "选课已结束"
        elif bt or et:
            phase, phase_text = "not_open", "当前不在选课时间"
    return {
        "verified": True,
        "at": STU_DOC.get("fetchedAt", ""),
        "student": st,
        "term": {
            "termId": cfg.get("courseTermID") or STATE.get("termId") or "126",
            "termName": cfg.get("courseTermName") or "",
            "courseMode": cfg.get("courseMode") or "",
            "courseModeText": "申请选课模式" if str(cfg.get("courseMode")) == "2" else "实时选课模式",
            "courseBeginTime": cfg.get("courseBeginTime") or "",
            "courseEndTime": cfg.get("courseEndTime") or "",
        },
        "chooseTime": choose,
        "phase": phase,
        "phaseText": phase_text,
    }


def compute_counts():
    occ = occupied_slots(ENRICHED, MY_COURSES)
    stats = filter_courses(ENRICHED, ENRICHED, MY_COURSES)["stats"]
    return {
        "catalog": len(ENRICHED), "capacity": len(CAPACITY),
        "preferred": len(PREFERRED), "my": len(MY_COURSES),
        "applied": sum(1 for x in ENRICHED if x.get("hasApplied")),
        "selected": sum(1 for x in ENRICHED if x.get("hasSelected")),
        "occupiedSlots": len(occ), "filter": stats,
    }


def catalog_facets():
    types, campuses, colleges = {}, {}, {}
    for c in ENRICHED:
        t = c.get("courseType") or "未分类"
        p = c.get("campusName") or "未标注"
        g = c.get("collegeName") or "未标注"
        types[t] = types.get(t, 0) + 1
        campuses[p] = campuses.get(p, 0) + 1
        colleges[g] = colleges.get(g, 0) + 1
    return {
        "types": [{"name": k, "count": v} for k, v in sorted(types.items(), key=lambda kv: (-kv[1], kv[0]))],
        "campuses": [{"name": k, "count": v} for k, v in sorted(campuses.items(), key=lambda kv: (-kv[1], kv[0]))],
        "colleges": [{"name": k, "count": v} for k, v in sorted(colleges.items(), key=lambda kv: (-kv[1], kv[0]))],
    }


def timetable_blocks():
    """当前已申请/已选课表 → 周视图方块（day 1=周一 … 7=周日, period 1..13）。"""
    out, seen = [], set()
    for row in ENRICHED:
        if not (row.get("hasApplied") or row.get("hasSelected") or row.get("status") in ("已申请", "已选")):
            continue
        for b in parse_time_blocks(row.get("scheduleTime") or row.get("classTimePlace") or ""):
            key = (str(row.get("teachId")), b["day"], b["start"], b["end"], tuple(b["weeks"]))
            if key in seen:
                continue
            seen.add(key)
            hs = HUOSHUI_TEACHERS.get(str(row.get("staffName") or "").strip()) or {}
            out.append({"courseName": row.get("courseName"), "courseCode": row.get("courseCode"), "staffName": row.get("staffName"),
                        "huoshuiScore": hs.get("score"), "huoshuiReviews": int(hs.get("reviews") or 0),
                        "day": b["day"], "start": b["start"], "end": b["end"],
                        "room": b["room"], "weeks": b["weeks"], "text": b["text"],
                        "teachId": row.get("teachId"), "courseType": row.get("courseType"),
                        "campusName": row.get("campusName"),
                        "status": "已选" if row.get("hasSelected") else "已申请"})
    for row in MY_COURSES:
        for b in parse_time_blocks(row.get("classTimePlace") or ""):
            key = (str(row.get("teachId")), b["day"], b["start"], b["end"], tuple(b["weeks"]))
            if key in seen:
                continue
            seen.add(key)
            hs = HUOSHUI_TEACHERS.get(str(row.get("staffName") or "").strip()) or {}
            out.append({"courseName": row.get("courseName"), "courseCode": row.get("courseCode"), "staffName": row.get("staffName"),
                        "huoshuiScore": hs.get("score"), "huoshuiReviews": int(hs.get("reviews") or 0),
                        "day": b["day"], "start": b["start"], "end": b["end"],
                        "room": b["room"], "weeks": b["weeks"], "text": b["text"],
                        "teachId": row.get("teachId"), "courseType": row.get("courseType"),
                        "campusName": row.get("campusName"), "status": "已选"})
    return out


# ---------------------------------------------------------------------------
# 后台任务状态：拉取课表 / 刷新容量
# ---------------------------------------------------------------------------

FETCH_STATE = {"running": False, "done": 0, "total": 0, "message": "", "ok": None}
CAPFETCH_STATE = {"running": False, "done": 0, "total": 0, "message": "", "ok": None}
LIVE_SYNC = {"running": False, "lastTs": 0.0, "error": "", "attempts": 0}


def _fetch_courses_worker():
    global CATALOG, CATALOG_META
    try:
        api = SwjtuAPI(STATE.get("cookie", ""))
        def progress(done, total):
            FETCH_STATE["done"], FETCH_STATE["total"] = done, total
        total, rows = api.fetch_all_courses(str(STATE.get("termId") or "126"), 100, progress)
        doc = {"termId": str(STATE.get("termId") or "126"),
               "termName": (PARAM_DOC.get("parameters", {}).get("courseSelectionSysConfig", {}) or {}).get("courseTermName", ""),
               "fetchedAt": now_str(), "total": total, "courses": rows}
        json_dump(str(DATA / "courses_126.json"), doc)
        with LOCK:
            CATALOG = rows
            CATALOG_META = {k: doc.get(k) for k in ("termId", "termName", "fetchedAt", "total")}
            CATALOG_META["source"] = "live"
            rebuild_enriched()
            refresh_occupied()
        FETCH_STATE.update(running=False, done=len(rows), total=total, message="拉取完成", ok=True)
    except Exception as exc:  # noqa: BLE001
        FETCH_STATE.update(running=False, message=str(exc), ok=False)


def _fetch_capacity_worker():
    try:
        ids = [str(c.get("teachId")) for c in CATALOG]
        api = SwjtuAPI(STATE.get("cookie", ""))
        out = {}
        CAPFETCH_STATE["total"] = len(ids)
        for i in range(0, len(ids), 100):
            chunk = ids[i:i + 100]
            part = api.get_capacity(chunk)
            out.update(part)
            CAPFETCH_STATE["done"] = min(len(ids), i + 100)
        doc = {"termId": str(STATE.get("termId") or "126"), "fetchedAt": now_str(), "items": out}
        with LOCK:
            json_dump(str(DATA / "capacity_126.json"), doc)
            CAPACITY.clear(); CAPACITY.update(out); CAP_META["fetchedAt"] = doc["fetchedAt"]
            rebuild_enriched()
            refresh_occupied()
        CAPFETCH_STATE.update(running=False, message="容量刷新完成", ok=True)
    except Exception as exc:  # noqa: BLE001
        CAPFETCH_STATE.update(running=False, message=str(exc), ok=False)


def _huoshui_fetch_worker():
    try:
        doc = fetch_huoshui_teachers()
        with LOCK:
            json_dump(str(HUOSHUI_FILE), doc)
            HUOSHUI_DOC.clear(); HUOSHUI_DOC.update(doc)
            HUOSHUI_TEACHERS.clear(); HUOSHUI_TEACHERS.update(doc.get("teachers") or {})
            rebuild_enriched()
            refresh_occupied()
        HUOSHUI_STATE.update(running=False, message="活水评分已更新", ok=True)
    except Exception as exc:  # noqa: BLE001
        HUOSHUI_STATE.update(running=False, message=str(exc), ok=False)


def _live_sync_worker():
    try:
        api = SwjtuAPI(STATE.get("cookie", ""))
        _refresh_course_mode(api)
        _refresh_selection(api)
        with LOCK:
            run_courses = not FETCH_STATE.get("running")
            if run_courses:
                FETCH_STATE.update(running=True, done=0, total=0, message="选课时间到，正在热读取全校课表…", ok=None)
        if run_courses:
            _fetch_courses_worker()
        with LOCK:
            run_capacity = bool(FETCH_STATE.get("ok") and not CAPFETCH_STATE.get("running"))
            if run_capacity:
                CAPFETCH_STATE.update(running=True, done=0, total=len(CATALOG), message="正在热刷新名额…", ok=None)
        if run_capacity:
            _fetch_capacity_worker()
    except Exception as exc:  # noqa: BLE001
        LIVE_SYNC["error"] = str(exc)
    finally:
        LIVE_SYNC["running"] = False


def _maybe_live_sync(login: dict):
    """离线快照进入选课时间窗后自动热读取；成功后 CATALOG_META.source 变为 live。"""
    if not login.get("verified") or CATALOG_META.get("source") != "offline":
        return
    with LOCK:
        if LIVE_SYNC.get("running") or time.time() - float(LIVE_SYNC.get("lastTs") or 0) < 60:
            return
        cfg = ((PARAM_DOC.get("parameters") or {}).get("courseSelectionSysConfig") or {})
        begin, end = str(cfg.get("courseBeginTime") or ""), str(cfg.get("courseEndTime") or "")
        in_window = False
        try:
            bt = datetime.strptime(begin[:19], "%Y-%m-%d %H:%M:%S")
            et = datetime.strptime(end[:19], "%Y-%m-%d %H:%M:%S")
            in_window = bt <= datetime.now() <= et
        except Exception:
            pass
        if not (login.get("chooseTime") is True or in_window):
            return
        LIVE_SYNC.update(running=True, lastTs=time.time(), error="", attempts=int(LIVE_SYNC.get("attempts") or 0) + 1)
    threading.Thread(target=_live_sync_worker, daemon=True).start()


# ---------------------------------------------------------------------------
# 抢课引擎
# ---------------------------------------------------------------------------


def _mark_queue_success(teach_id: str):
    global WATCH_SEQ
    with LOCK:
        for q in STATE.get("queue", []):
            if q.get("teachId") == teach_id:
                q["success"] = True
                q["successAt"] = now_str()
        by_id = {str(c.get("teachId")): c for c in ENRICHED}
        done = by_id.get(str(teach_id), {})
        code = str(done.get("courseCode") or "")
        removed = [str(x) for x in STATE.get("watch", [])
                   if str(x) == str(teach_id)
                   or (code and str((by_id.get(str(x)) or {}).get("courseCode") or "") == code)]
        if removed:
            STATE["watch"] = [x for x in STATE.get("watch", []) if str(x) not in removed]
            for rid in removed:
                WATCH_PREV.pop(rid, None)
            WATCH_SEQ += 1
            name = str(done.get("courseName") or "")
            staff = str(done.get("staffName") or "")
            ALERTS.insert(0, {
                "id": WATCH_SEQ, "time": now_str(), "teachId": str(teach_id),
                "courseCode": code, "courseName": name, "staffName": staff, "read": False,
                "remaining": remaining_seats(done) if done else None,
                "message": f"已自动选上 {name}（{staff}），并从余量报警移出",
            })
            del ALERTS[200:]
            WATCH_STATE["lastResult"] = f"已自动选上 {name}（{staff}）"
            WATCH_STATE["lastError"] = ""
        json_dump(str(STATE_FILE), STATE)


GRAB = GrabEngine(on_success=_mark_queue_success)


def _grab_send(teach_id: str, ignore_time_conflict: bool) -> dict:
    """发送抢课请求，并以刷新后的课表核对是否真的选上/申请成功。"""
    api = SwjtuAPI(STATE.get("cookie", ""))
    login = get_login()
    mode = str((login.get("term") or {}).get("courseMode") or "2")
    if mode == "1":
        resp = api.select_course(str(STATE.get("termId") or "126"), teach_id, ignore_time_conflict)
    else:
        resp = api.apply_course(teach_id, 0, ignore_time_conflict)
    kind, message = classify_result(resp)
    if kind not in ("success", "duplicate"):
        return resp
    try:
        _refresh_selection(api)
    except Exception as exc:  # noqa: BLE001
        return {"success": False, "code": "500",
                "message": "核对失败：接口返回“%s”，刷新课表出错：%s" % (message or kind, exc)}
    with LOCK:
        row = next((c for c in ENRICHED if str(c.get("teachId")) == str(teach_id)), {})
        if mode == "1":
            confirmed = bool(row.get("hasSelected"))
            expected = "该教学班已选中"
        else:
            confirmed = bool(row.get("hasApplied") or row.get("hasSelected"))
            expected = "该课程申请已提交"
    if confirmed:
        return {"success": True, "code": resp.get("code"), "message": "已核对课表：" + expected}
    return {"success": False, "code": "500",
            "message": "核对失败：接口返回“%s”，刷新后未确认%s" % (message or kind, expected)}


def _refresh_course_mode(api):
    """刷新选课参数；第二阶段切换后 courseMode 会从 2（申请）变为 1（实时）。"""
    global PARAM_DOC
    params = api.get_parameters()
    cfg = (params.get("courseSelectionSysConfig") or {}) if isinstance(params, dict) else {}
    term_id = str(cfg.get("courseTermID") or STATE.get("termId") or "126")
    with LOCK:
        PARAM_DOC = {"fetchedAt": now_str(), "parameters": params}
        STATE["termId"] = term_id
        json_dump(str(DATA / "parameters_126.json"), PARAM_DOC)
        json_dump(str(STATE_FILE), STATE)
    return term_id


def _refresh_selection(api):
    """取消/申请后刷新优选课、我的申请、学生信息与占用课表。"""
    global PREFERRED, MY_COURSES, MY_DOC, STU_DOC
    term_id = str(STATE.get("termId") or "126")
    pref = api.get_preferred(term_id)
    try:
        my = api.get_student_schedule("nextTerm")
    except Exception:
        my = []
    if not my:
        my = api.get_my_courses(term_id)
    info = api.get_student_info()
    chk = api.check_choose_time()
    fetched = now_str()
    with LOCK:
        PREFERRED, MY_COURSES = pref, my
        MY_DOC = {"termId": term_id, "fetchedAt": fetched, "items": my}
        STU_DOC = {"fetchedAt": now_str(), "student": info, "checkChooseTime": chk}
        json_dump(str(DATA / "preferred_126.json"), {"termId": term_id, "fetchedAt": fetched, "items": pref})
        json_dump(str(DATA / "my_courses_126.json"), MY_DOC)
        json_dump(str(DATA / "student_126.json"), STU_DOC)
        rebuild_enriched()
        refresh_occupied()


def _cancel_request(api, teach_id: str) -> dict:
    login = get_login()
    mode = str((login.get("term") or {}).get("courseMode") or "2")
    if mode == "1":
        resp = api.drop_course(str(STATE.get("termId") or "126"), teach_id)
    else:
        resp = api.cancel_application(teach_id)
    if not api._ok(resp):
        raise ApiError(api._err_message(resp))
    return resp


# ---------------------------------------------------------------------------
# 请求处理
# ---------------------------------------------------------------------------


def _queue_view(gs=None):
    if gs is None:
        gs = GRAB.status()
    recs = {r["teachId"]: r for r in gs.get("records") or []}
    with LOCK:
        out = []
        for q in STATE.get("queue", []):
            q2 = dict(q)
            r = recs.get(q["teachId"]) if q.get("state") != "replaced" else None
            if r:
                q2["state"] = r.get("state", "pending")
                q2["attempts"] = r.get("attempts", 0)
                q2["lastMessage"] = r.get("message", "")
            else:
                q2.setdefault("state", "success" if q2.get("success") else "pending")
                q2.setdefault("attempts", 0)
                q2.setdefault("lastMessage", "")
            out.append(q2)
        return out


def state_payload():
    gs = GRAB.status()
    with LOCK:
        settings = {k: STATE.get(k) for k in ("cookie", "threads", "delay_min_ms", "delay_max_ms",
                                                "ignore_time_conflict", "auto_cancel", "duration_sec", "stop_on_all_success",
                                                "termId", "requirements")}
        q = _queue_view(gs)
    _maybe_watch_check()
    login = get_login()
    _maybe_live_sync(login)
    timetable_courses = []
    for row in MY_COURSES:
        item = {k: row.get(k) for k in ("teachId", "courseCode", "courseName", "staffName",
                                         "classTimePlace", "creditHour", "courseType", "campusName")}
        hs = HUOSHUI_TEACHERS.get(str(row.get("staffName") or "").strip()) or {}
        item["huoshuiScore"] = hs.get("score")
        item["huoshuiReviews"] = int(hs.get("reviews") or 0)
        item["status"] = row.get("status") or "已选"
        timetable_courses.append(item)
    return {
        "now": now_str(),
        "settings": settings,
        "queue": q,
        "login": login,
        "counts": compute_counts(),
        "catalogMeta": CATALOG_META,
        "capacityMeta": CAP_META,
        "fetch": FETCH_STATE,
        "capfetch": CAPFETCH_STATE,
        "liveSync": dict(LIVE_SYNC),
        "grab": gs,
        "timetable": timetable_blocks(),
        "timetableCourses": timetable_courses,
        "myMeta": {"fetchedAt": MY_DOC.get("fetchedAt") or "",
                   "studentName": (login.get("student") or {}).get("studentName") or ""},
        "facets": catalog_facets(),
        "picked": picked_view(),
        "tourSeen": bool(STATE.get("tour_seen")),
        "watch": watch_view(),
        "alerts": list(ALERTS[:80]),
        "watchState": dict(WATCH_STATE),
        "huoshui": {
            "fetchedAt": HUOSHUI_DOC.get("fetchedAt") or "",
            "teacherCount": len(HUOSHUI_TEACHERS),
            "totalRows": int(HUOSHUI_DOC.get("totalRows") or 0),
            "running": bool(HUOSHUI_STATE.get("running")),
            "message": HUOSHUI_STATE.get("message") or "",
            "ok": HUOSHUI_STATE.get("ok"),
        },
    }


def taken_course_codes():
    return {str(c.get("courseCode") or "") for c in list(ENRICHED) + list(PREFERRED) + list(MY_COURSES)
            if (c.get("hasApplied") or c.get("hasSelected") or c.get("status") in ("已申请", "已选", "已选上"))
            and c.get("courseCode")}


def picked_view():
    by_id = {str(c.get("teachId")): c for c in ENRICHED}
    taken_codes = taken_course_codes()
    out = []
    for tid in STATE.get("picked") or []:
        c = by_id.get(str(tid))
        if c:
            item = {k: c.get(k) for k in ("teachId", "courseCode", "courseName", "staffName", "classTimePlace",
                                            "creditHour", "courseType", "campusName",
                                            "hasApplied", "hasSelected", "huoshuiScore", "huoshuiReviews")}
            item["blocks"] = parse_time_blocks(c.get("classTimePlace") or "")
            item["bucket"] = ("already" if c.get("hasApplied") or c.get("hasSelected")
                              else "conflict" if conflict_with(c.get("classTimePlace") or "", CURRENT_OCCUPIED)
                              else "full" if is_full(c) else "eligible")
            item["codeTaken"] = str(c.get("courseCode") or "") in taken_codes
            out.append(item)
    return out


def watch_view():
    by_id = {str(c.get("teachId")): c for c in ENRICHED}
    with LOCK:
        ids = [str(x) for x in STATE.get("watch", []) if x]
    out = []
    for tid in ids:
        c = by_id.get(tid, {})
        cap = CAPACITY.get(tid, {})
        d = {k: c.get(k) for k in ("teachId", "courseCode", "courseName", "staffName", "classTimePlace",
                                   "creditHour", "hasApplied", "hasSelected", "huoshuiScore", "huoshuiReviews")}
        d.update({k: cap.get(k) for k in ("studentNumber", "applyNumber", "fullNumber", "hasApplied", "hasSelected")
                  if k in cap})
        d["teachId"] = tid
        d["remaining"] = remaining_seats(cap or c)
        d["isFull"] = is_full(cap or c)
        out.append(d)
    return out


def _watch_snapshot(row: dict) -> dict:
    return {"remaining": remaining_seats(row), "applyNumber": int(row.get("applyNumber") or 0),
            "studentNumber": int(row.get("studentNumber") or 0), "fullNumber": row.get("fullNumber") or 0}


def _watch_auto_grab(api, ids):
    """关注课程出现余量：按抢课队列规则先退旧课，再启动同一个抢课引擎。"""
    if GRAB.running:
        return
    with LOCK:
        by_id = {str(c.get("teachId")): c for c in ENRICHED}
        ready, seen_codes = [], set()
        for tid in ids:
            tid = str(tid)
            c = by_id.get(tid)
            if not c or c.get("hasApplied") or c.get("hasSelected"):
                continue
            if (remaining_seats(c) or 0) <= 0:
                continue
            code = str(c.get("courseCode") or tid)
            if code in seen_codes:
                continue
            seen_codes.add(code)
            ready.append(tid)
        if not ready:
            return
        auto_cancel = bool(STATE.get("auto_cancel", True))
        plan_ids = pre_cancel_ids(ready, ENRICHED, PREFERRED_IDS) if auto_cancel else []
    cancelled = []
    if plan_ids:
        try:
            for cid in plan_ids:
                _cancel_request(api, cid)
                cancelled.append(cid)
            _refresh_selection(api)
        except Exception as exc:  # noqa: BLE001
            if cancelled:
                try:
                    _refresh_selection(api)
                except Exception:
                    pass
            with LOCK:
                for q in STATE.get("queue", []):
                    if q.get("teachId") in cancelled:
                        q["success"] = False
                        q["successAt"] = ""
                        q["enabled"] = False
                        q["state"] = "replaced"
                        q["lastMessage"] = "已自动退课，为新教学班让位"
                json_dump(str(STATE_FILE), STATE)
                WATCH_STATE["lastError"] = "余量自动抢课取消旧课失败：" + str(exc)
            return
        with LOCK:
            for q in STATE.get("queue", []):
                if q.get("teachId") in cancelled:
                    q["success"] = False
                    q["successAt"] = ""
                    q["enabled"] = False
                    q["state"] = "replaced"
                    q["lastMessage"] = "已自动退课，为新教学班让位"
            cancelled_set = set(cancelled)
            STATE["watch"] = [x for x in STATE.get("watch", []) if str(x) not in cancelled_set]
            for cid in cancelled:
                WATCH_PREV.pop(str(cid), None)
            json_dump(str(STATE_FILE), STATE)
    with LOCK:
        by_id = {str(c.get("teachId")): c for c in ENRICHED}
        items = [{"teachId": tid, "courseName": str(by_id.get(tid, {}).get("courseName") or "")}
                 for tid in ready if tid in by_id
                 and not (by_id[tid].get("hasApplied") or by_id[tid].get("hasSelected"))]
        if not items:
            return
        cfg = (STATE["threads"], STATE["delay_min_ms"], STATE["delay_max_ms"],
               STATE["ignore_time_conflict"], STATE["duration_sec"], STATE["stop_on_all_success"])
        WATCH_STATE["lastResult"] = "有余量，开始自动抢课：" + "、".join(it["courseName"] or it["teachId"] for it in items)
        WATCH_STATE["lastError"] = ""
    try:
        GRAB.start(items, _grab_send, threads=cfg[0], delay_min_ms=cfg[1], delay_max_ms=cfg[2],
                   ignore_time_conflict=cfg[3], duration_sec=cfg[4], stop_on_all_success=cfg[5])
    except Exception as exc:  # noqa: BLE001
        with LOCK:
            WATCH_STATE["lastError"] = "余量自动抢课启动失败：" + str(exc)


def _watch_worker(ids):
    global WATCH_SEQ
    ready = []
    try:
        api = SwjtuAPI(STATE.get("cookie", ""))
        rows = api.get_capacity(ids)
        with LOCK:
            by_id = {str(c.get("teachId")): c for c in ENRICHED}
            active = {str(x) for x in STATE.get("watch", [])}
            for tid, row in rows.items():
                tid = str(tid)
                if tid not in active:
                    continue
                prev = WATCH_PREV.get(tid)
                now_snap = _watch_snapshot(row)
                if prev is not None:
                    parts = []
                    old_rem, new_rem = prev.get("remaining"), now_snap.get("remaining")
                    if old_rem is not None and new_rem is not None and new_rem > old_rem:
                        parts.append(f"余量 {old_rem} → {new_rem}")
                    elif old_rem is None and new_rem is not None and new_rem > 0:
                        parts.append(f"余量变为 {new_rem}")
                    old_apply, new_apply = int(prev.get("applyNumber") or 0), now_snap.get("applyNumber") or 0
                    if new_apply < old_apply:
                        parts.append(f"申请人数 {old_apply} → {new_apply}")
                    old_student, new_student = int(prev.get("studentNumber") or 0), now_snap.get("studentNumber") or 0
                    if new_student < old_student:
                        parts.append(f"已选人数 {old_student} → {new_student}")
                    if parts:
                        WATCH_SEQ += 1
                        c = by_id.get(tid, {})
                        name = str(c.get("courseName") or row.get("courseName") or tid)
                        staff = str(c.get("staffName") or row.get("staffName") or "")
                        ALERTS.insert(0, {
                            "id": WATCH_SEQ, "time": now_str(), "teachId": tid,
                            "courseCode": c.get("courseCode") or row.get("courseCode") or "",
                            "courseName": name, "staffName": staff, "read": False,
                            "remainingBefore": old_rem, "remaining": new_rem,
                            "applyBefore": old_apply, "applyNumber": new_apply,
                            "message": f"{name}（{staff}）出现退课名额：" + "，".join(parts),
                        })
                        del ALERTS[200:]
                WATCH_PREV[tid] = now_snap
                oldcap = CAPACITY.get(tid)
                if isinstance(oldcap, dict):
                    oldcap.update(row)
                else:
                    CAPACITY[tid] = dict(row)
            CAP_META["fetchedAt"] = now_str()
            json_dump(str(DATA / "capacity_126.json"),
                      {"termId": STATE.get("termId") or "126", "fetchedAt": CAP_META["fetchedAt"], "items": CAPACITY})
            rebuild_enriched()
            refresh_occupied()
            by_id = {str(c.get("teachId")): c for c in ENRICHED}
            for tid in ids:
                tid = str(tid)
                if tid not in active:
                    continue
                c = by_id.get(tid)
                if c and not (c.get("hasApplied") or c.get("hasSelected")) and (remaining_seats(c) or 0) > 0:
                    ready.append(tid)
            WATCH_STATE["lastCheck"] = now_str()
            WATCH_STATE["lastError"] = ""
        if ready and not GRAB.running:
            _watch_auto_grab(api, ready)
    except Exception as exc:  # noqa: BLE001
        with LOCK:
            WATCH_STATE["lastError"] = str(exc)
    finally:
        with LOCK:
            WATCH_STATE["checking"] = False


def _maybe_watch_check():
    with LOCK:
        ids = [str(x) for x in STATE.get("watch", []) if x]
        if not ids or WATCH_STATE.get("checking"):
            return
        if time.time() - float(WATCH_STATE.get("lastTs") or 0) < float(WATCH_STATE.get("interval") or 5):
            return
        if not get_login().get("verified"):
            WATCH_STATE["lastError"] = "验证登录后开始监控"
            WATCH_STATE["lastTs"] = time.time()
            return
        WATCH_STATE["checking"] = True
        WATCH_STATE["lastTs"] = time.time()
        WATCH_STATE["lastError"] = ""
    threading.Thread(target=_watch_worker, args=(ids,), daemon=True).start()


def _watch_loop():
    while True:
        time.sleep(1.0)
        try:
            _maybe_watch_check()
        except Exception:
            pass


def _catalog_item(c: dict, taken_codes=None) -> dict:
    d = {k: c.get(k) for k in ("teachId", "courseCode", "courseName", "teachClassId", "teachClassName",
                               "creditHour", "courseType", "collegeName", "staffName", "classTimePlace",
                               "campusName", "studentNumber", "applyNumber", "fullNumber",
                               "hasApplied", "hasSelected", "huoshuiScore", "huoshuiReviews")}
    d["remaining"] = remaining_seats(c)
    d["isFull"] = is_full(c)
    d["conflict"] = conflict_with(c.get("classTimePlace") or "", CURRENT_OCCUPIED)
    d["codeTaken"] = str(c.get("courseCode") or "") in (taken_codes or set())
    if c.get("hasApplied") or c.get("hasSelected") or c.get("status") in ("已申请", "已选") or d["codeTaken"]:
        d["bucket"] = "already"
    elif d["conflict"]:
        d["bucket"] = "conflict"
    elif is_full(c):
        d["bucket"] = "full"
    else:
        d["bucket"] = "eligible"
    d["required"] = c.get("courseName") in REQUIRED_NAMES
    d["preferred"] = str(c.get("teachId")) in PREFERRED_IDS
    d["blocks"] = parse_time_blocks(c.get("classTimePlace") or "")
    return d


CURRENT_OCCUPIED = occupied_slots(ENRICHED, MY_COURSES)


def refresh_occupied():
    global CURRENT_OCCUPIED
    CURRENT_OCCUPIED = occupied_slots(ENRICHED, MY_COURSES)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 安静一点
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        compressed = len(body) > 1024 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower()
        if compressed:
            body = gzip.compress(body, compresslevel=6)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if compressed:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _file(self, name, ctype):
        try:
            data = (WEB / name).read_bytes()
        except Exception:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        try:
            if path == "/" or path == "/index.html":
                return self._file("index.html", "text/html; charset=utf-8")
            if path == "/app.js":
                return self._file("app.js", "application/javascript; charset=utf-8")
            if path == "/style.css":
                return self._file("style.css", "text/css; charset=utf-8")
            if path == "/api/state":
                return self._json(state_payload())
            if path == "/api/catalog":
                return self._api_catalog(qs)
            if path == "/api/filter":
                return self._api_filter(qs)
            if path == "/api/course_names":
                return self._api_course_names(qs)
            if path == "/api/ping":
                return self._json({"ok": True, "time": now_str(), "app": "auto_class", "dataDir": str(DATA.resolve())})
            return self._json({"ok": False, "error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"ok": False, "error": str(exc)}, 500)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._body()
        try:
            if path == "/api/login":
                return self._api_login(body)
            if path == "/api/login_code":
                return self._api_login_code()
            if path == "/api/login_password":
                return self._api_login_password(body)
            if path == "/api/settings":
                return self._api_settings(body)
            if path == "/api/picked":
                return self._api_picked(body)
            if path == "/api/courses/fetch":
                return self._api_courses_fetch()
            if path == "/api/capacity/fetch":
                return self._api_capacity_fetch()
            if path == "/api/huoshui/fetch":
                return self._api_huoshui_fetch()
            if path == "/api/plan":
                return self._api_plan(body)
            if path == "/api/queue_add":
                return self._api_queue_add(body)
            if path == "/api/queue_remove":
                return self._api_queue_remove(body)
            if path == "/api/queue_toggle":
                return self._api_queue_toggle(body)
            if path == "/api/queue_clear":
                return self._api_queue_clear()
            if path == "/api/grab_start":
                return self._api_grab_start(body)
            if path == "/api/grab_stop":
                GRAB.stop("user")
                return self._json({"ok": True, "grab": GRAB.status()})
            if path == "/api/cancel":
                return self._api_cancel(body)
            if path == "/api/watch_add":
                return self._api_watch_add(body)
            if path == "/api/watch_remove":
                return self._api_watch_remove(body)
            if path == "/api/alerts_read":
                return self._api_alerts_read()
            if path == "/api/alerts_clear":
                return self._api_alerts_clear()
            if path == "/api/tour_seen":
                return self._api_tour_seen()
            if path == "/api/watch_check":
                return self._api_watch_check()
            return self._json({"ok": False, "error": "not found"}, 404)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"ok": False, "error": str(exc)}, 500)

    # ---- GET handlers ----

    def _api_catalog(self, qs):
        q = (qs.get("q") or [""])[0].strip().lower()
        ctype = (qs.get("courseType") or [""])[0].strip()
        campus = (qs.get("campusName") or [""])[0].strip()
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        page_size = max(1, min(200, int((qs.get("pageSize") or ["50"])[0] or 50)))
        rows = ENRICHED
        if q:
            rows = [c for c in rows if q in (str(c.get("courseName") or "") + str(c.get("teachId") or "") + str(c.get("courseCode") or "") + str(c.get("staffName") or "") + str(c.get("teachClassName") or "")).lower()]
        if ctype:
            rows = [c for c in rows if (c.get("courseType") or "") == ctype]
        if campus:
            rows = [c for c in rows if (c.get("campusName") or "") == campus]
        total = len(rows)
        start = (page - 1) * page_size
        page_rows = rows[start:start + page_size]
        taken_codes = taken_course_codes()
        return self._json({"ok": True, "total": total, "page": page, "pageSize": page_size,
                            "items": [_catalog_item(c, taken_codes) for c in page_rows]})

    def _api_filter(self, qs):
        res = filter_courses(ENRICHED, ENRICHED, MY_COURSES)
        limit = max(1, min(5000, int((qs.get("limit") or ["500"])[0] or 500)))
        scope = (qs.get("scope") or ["eligible"])[0]
        rows = ENRICHED if scope == "all" else res["eligible"]
        taken_codes = taken_course_codes()
        out = [_catalog_item(c, taken_codes) for c in rows[:limit]]
        return self._json({"ok": True, "stats": res["stats"], "occupied": res["occupied"],
                            "occupiedSlotCount": res["occupiedSlotCount"], "totalEligible": res["stats"]["eligible"],
                            "items": out, "limit": limit, "scope": scope, "total": len(rows)})

    def _api_picked(self, body):
        raw = body.get("teachIds")
        if not isinstance(raw, list):
            return self._json({"ok": False, "error": "teachIds 必须是数组"}, 400)
        valid = {str(c.get("teachId")) for c in ENRICHED}
        ids = []
        for x in raw:
            x = str(x)
            if x not in valid:
                return self._json({"ok": False, "error": "课程不在全校课表中：" + x}, 400)
            if x not in ids:
                ids.append(x)
        if len(ids) > 5000:
            return self._json({"ok": False, "error": "已选课程最多 5000 门"}, 400)
        with LOCK:
            STATE["picked"] = ids
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "count": len(STATE["picked"]), "picked": picked_view()})

    def _api_course_names(self, qs):
        q = (qs.get("q") or [""])[0].strip().lower()
        agg = {}
        for c in ENRICHED:
            n = c.get("courseName") or ""
            if q and q not in n.lower():
                continue
            a = agg.setdefault(n, {"name": n, "count": 0, "credit": c.get("creditHour"), "type": c.get("courseType")})
            a["count"] += 1
        names = sorted(agg.values(), key=lambda x: (-x["count"], x["name"]))[:60]
        return self._json({"ok": True, "names": names})

    # ---- POST handlers ----

    def _api_login(self, body):
        global PREFERRED, MY_COURSES, MY_DOC, STU_DOC, PARAM_DOC
        with LOCK:
            cookie = (body.get("cookie") if "cookie" in body else STATE.get("cookie")) or ""
        api = SwjtuAPI(cookie)
        try:
            info = api.get_student_info()
        except Exception as exc:  # noqa: BLE001
            with LOCK:
                if "cookie" in body:
                    STATE["cookie"] = cookie
                    json_dump(str(STATE_FILE), STATE)
                    STU_DOC = {}
                    json_dump(str(DATA / "student_126.json"), STU_DOC)
            return self._json({"ok": False, "error": str(exc)})
        params = {}
        try:
            params = api.get_parameters()
        except Exception:
            pass
        cfg = (params.get("courseSelectionSysConfig") or {}) if isinstance(params, dict) else {}
        term_id = str(cfg.get("courseTermID") or STATE.get("termId") or "126")
        try:
            pref = api.get_preferred(term_id)
        except Exception:
            pref = []
        try:
            my = api.get_student_schedule("nextTerm")
        except Exception:
            my = []
        if not my:
            try:
                my = api.get_my_courses(term_id)
            except Exception:
                my = []
        try:
            chk = api.check_choose_time()
        except Exception:
            chk = False
        fetched = now_str()
        with LOCK:
            PREFERRED, MY_COURSES = pref, my
            MY_DOC = {"termId": term_id, "fetchedAt": fetched, "items": my}
            STU_DOC = {"fetchedAt": fetched, "student": info, "checkChooseTime": chk}
            if params:
                PARAM_DOC = {"fetchedAt": now_str(), "parameters": params}
            STATE["cookie"] = cookie
            STATE["termId"] = term_id
            WATCH_STATE["lastTs"] = 0
            json_dump(str(STATE_FILE), STATE)
            json_dump(str(DATA / "preferred_126.json"), {"termId": term_id, "fetchedAt": fetched, "items": pref})
            json_dump(str(DATA / "my_courses_126.json"), MY_DOC)
            json_dump(str(DATA / "student_126.json"), STU_DOC)
            if params:
                json_dump(str(DATA / "parameters_126.json"), PARAM_DOC)
            rebuild_enriched()
            refresh_occupied()
            seed_selected_picked()
        return self._json({"ok": True, "message": "已验证登录状态：" + str(info.get("studentName", "")),
                            "login": get_login()})

    def _api_login_code(self):
        try:
            data = SwjtuAPI("").get_login_code()
            return self._json({"ok": True, "img": data.get("img"), "uuid": data.get("uuid"), "salt": data.get("salt")})
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "获取验证码失败：" + str(exc)}, 400)

    def _api_login_password(self, body):
        username = str(body.get("username") or "").strip()
        password = str(body.get("password") or "")
        code = str(body.get("code") or "").strip()
        uuid = str(body.get("uuid") or "")
        salt = str(body.get("salt") or "")
        if not username or not password or not code or not uuid or not salt:
            return self._json({"ok": False, "error": "请填写学号、密码和验证码"}, 400)
        try:
            data = SwjtuAPI("").login_password(username, password, code, uuid, salt)
            token = str(data.get("token") or "").strip()
            if not token:
                raise ValueError("登录接口未返回 ytoken")
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "登录失败：" + str(exc)}, 400)
        with LOCK:
            STATE["cookie"] = "ytoken=" + token + "; sidebarStatus=0"
            json_dump(str(STATE_FILE), STATE)
        return self._api_login({})

    def _api_watch_add(self, body):
        raw = str(body.get("teachId") or body.get("query") or "").strip()
        if not raw:
            return self._json({"ok": False, "error": "请输入教学班 ID 或课程名"}, 400)
        q = raw.lower()
        with LOCK:
            rows = list(ENRICHED)
        exact = [c for c in rows if str(c.get("teachId") or "").lower() == q
                 or str(c.get("courseCode") or "").lower() == q]
        if not exact:
            exact = [c for c in rows if str(c.get("courseName") or "").lower() == q]
        if not exact:
            exact = [c for c in rows if q in str(c.get("courseName") or "").lower()
                     or q in str(c.get("courseCode") or "").lower()]
        ids = list(dict.fromkeys(str(c.get("teachId")) for c in exact if c.get("teachId")))
        if not ids:
            return self._json({"ok": False, "error": "没有找到课程：" + raw}, 400)
        if len(ids) > 20:
            return self._json({"ok": False, "error": "匹配到 %d 个教学班，请输入更准确的课程名或教学班 ID" % len(ids)}, 400)
        with LOCK:
            for tid in ids:
                if tid not in STATE["watch"]:
                    STATE["watch"].append(tid)
            WATCH_STATE["lastTs"] = 0
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "watch": watch_view(), "added": len(ids), "message": "已关注 %d 个教学班" % len(ids)})

    def _api_watch_remove(self, body):
        tid = str(body.get("teachId") or "").strip()
        with LOCK:
            STATE["watch"] = [x for x in STATE.get("watch", []) if str(x) != tid]
            WATCH_PREV.pop(tid, None)
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "watch": watch_view()})

    def _api_alerts_read(self):
        with LOCK:
            for a in ALERTS:
                a["read"] = True
        return self._json({"ok": True})

    def _api_alerts_clear(self):
        global WATCH_SEQ
        with LOCK:
            ALERTS.clear()
            WATCH_SEQ = 0
        return self._json({"ok": True})

    def _api_tour_seen(self):
        with LOCK:
            STATE["tour_seen"] = True
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "tourSeen": True})

    def _api_watch_check(self):
        with LOCK:
            WATCH_STATE["lastTs"] = 0
        _maybe_watch_check()
        return self._json({"ok": True, "watchState": dict(WATCH_STATE)})

    def _api_settings(self, body):
        with LOCK:
            for k in ("threads", "delay_min_ms", "delay_max_ms", "duration_sec"):
                if k in body:
                    try:
                        STATE[k] = int(body[k])
                    except Exception:
                        pass
            for k in ("ignore_time_conflict", "stop_on_all_success", "auto_cancel"):
                if k in body:
                    STATE[k] = bool(body[k])
            if "cookie" in body:
                STATE["cookie"] = str(body["cookie"])
            if "requirements" in body and isinstance(body["requirements"], list):
                STATE["requirements"] = [str(x) for x in body["requirements"]]
            STATE["threads"] = max(1, min(64, int(STATE.get("threads") or 1)))
            STATE["delay_min_ms"] = max(0, int(STATE.get("delay_min_ms") or 0))
            STATE["delay_max_ms"] = max(STATE["delay_min_ms"], int(STATE.get("delay_max_ms") or 0))
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "settings": STATE})
    def _api_courses_fetch(self):
        if not get_login().get("verified"):
            return self._json({"ok": False, "error": "请先在「设置」页填写自己的 ytoken 并验证登录"}, 401)
        try:
            api = SwjtuAPI(STATE.get("cookie", ""))
            _refresh_course_mode(api)
            _refresh_selection(api)
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "刷新选课状态失败：" + str(exc)}, 400)
        with LOCK:
            if FETCH_STATE.get("running"):
                return self._json({"ok": True, "fetch": FETCH_STATE, "message": "正在拉取中"})
            FETCH_STATE.update(running=True, done=0, total=0, message="开始拉取全校课表…", ok=None)
        threading.Thread(target=_fetch_courses_worker, daemon=True).start()
        return self._json({"ok": True, "fetch": FETCH_STATE})

    def _api_capacity_fetch(self):
        if not get_login().get("verified"):
            return self._json({"ok": False, "error": "请先在「设置」页填写自己的 ytoken 并验证登录"}, 401)
        try:
            api = SwjtuAPI(STATE.get("cookie", ""))
            _refresh_course_mode(api)
            _refresh_selection(api)
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "刷新选课状态失败：" + str(exc)}, 400)
        with LOCK:
            if CAPFETCH_STATE.get("running"):
                return self._json({"ok": True, "capfetch": CAPFETCH_STATE, "message": "正在刷新容量中"})
            CAPFETCH_STATE.update(running=True, done=0, total=len(CATALOG), message="开始刷新容量…", ok=None)
        threading.Thread(target=_fetch_capacity_worker, daemon=True).start()
        return self._json({"ok": True, "capfetch": CAPFETCH_STATE})

    def _api_huoshui_fetch(self):
        with LOCK:
            if HUOSHUI_STATE.get("running"):
                return self._json({"ok": True, "message": "正在刷新活水评分"})
            HUOSHUI_STATE.update(running=True, message="正在拉取活水老师评分…", ok=None)
        threading.Thread(target=_huoshui_fetch_worker, daemon=True).start()
        return self._json({"ok": True, "message": "开始刷新活水评分"})

    def _api_plan(self, body):
        picked = picked_view()
        picked_ids = list(dict.fromkeys(str(x.get("teachId") or "") for x in picked if x.get("teachId")))
        names = list(dict.fromkeys(str(x.get("courseCode") or x.get("courseName") or "") for x in picked
                                   if (x.get("courseCode") or x.get("courseName"))))
        if not names:
            with LOCK:
                STATE["requirements"] = []
                json_dump(str(STATE_FILE), STATE)
            return self._json({"ok": True, **plan_schedule([], ENRICHED, frozenset())})
        req_codes = set(names)
        fixed = set()
        for c in ENRICHED:
            code = str(c.get("courseCode") or c.get("courseName") or "")
            if code in req_codes:
                continue
            if c.get("hasApplied") or c.get("hasSelected") or c.get("status") in ("已申请", "已选", "已选上"):
                fixed |= set(slots_of(c.get("scheduleTime") or c.get("classTimePlace") or ""))
        for c in MY_COURSES:
            code = str(c.get("courseCode") or c.get("courseName") or "")
            if code in req_codes:
                continue
            fixed |= set(slots_of(c.get("classTimePlace") or c.get("scheduleTime") or ""))
        try:
            page_size = max(1, min(100, int(body.get("pageSize", body.get("maxPlans", 20)))))
        except (TypeError, ValueError):
            page_size = 20
        try:
            offset = max(0, int(body.get("offset") or 0))
        except (TypeError, ValueError):
            offset = 0
        with LOCK:
            STATE["requirements"] = picked_ids
            json_dump(str(STATE_FILE), STATE)
        res = plan_schedule(names, ENRICHED, frozenset(fixed), max_plans=page_size, offset=offset,
                            allowed_ids=picked_ids, force_ids=picked_ids)
        return self._json({"ok": True, **res})

    def _api_queue_add(self, body):
        ids = []
        for x in (body.get("teachIds") or []):
            ids.append(str(x))
        for it in (body.get("items") or []):
            if isinstance(it, dict) and it.get("teachId"):
                ids.append(str(it["teachId"]))
            elif isinstance(it, str):
                ids.append(it)
        cmap = {str(c.get("teachId")): c for c in ENRICHED}
        with LOCK:
            existing = {q.get("teachId") for q in STATE.get("queue", [])}
            added = 0
            for tid in ids:
                if tid in existing:
                    continue
                c = cmap.get(tid, {})
                STATE["queue"].append({"teachId": tid, "courseName": c.get("courseName") or "",
                                        "staffName": c.get("staffName") or "",
                                        "classTimePlace": c.get("classTimePlace") or "",
                                        "enabled": True, "success": False, "addedAt": now_str()})
                existing.add(tid); added += 1
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "added": added, "queue": _queue_view()})

    def _api_queue_remove(self, body):
        ids = set(str(x) for x in (body.get("teachIds") or []))
        if body.get("teachId"):
            ids.add(str(body["teachId"]))
        with LOCK:
            STATE["queue"] = [q for q in STATE.get("queue", []) if q.get("teachId") not in ids]
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "queue": _queue_view()})

    def _api_queue_toggle(self, body):
        tid = str(body.get("teachId") or "")
        with LOCK:
            for q in STATE.get("queue", []):
                if q.get("teachId") == tid:
                    q["enabled"] = bool(body.get("enabled", not q.get("enabled", True)))
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "queue": _queue_view()})

    def _api_queue_clear(self):
        with LOCK:
            STATE["queue"] = []
            json_dump(str(STATE_FILE), STATE)
        return self._json({"ok": True, "queue": _queue_view()})

    def _api_cancel(self, body):
        tid = str(body.get("teachId") or "")
        if not tid:
            return self._json({"ok": False, "error": "teachId 不能为空"}, 400)
        try:
            api = SwjtuAPI(STATE.get("cookie", ""))
            _refresh_course_mode(api)
            resp = _cancel_request(api, tid)
            _refresh_selection(api)
            with LOCK:
                for q in STATE.get("queue", []):
                    if q.get("teachId") == tid:
                        q["success"] = False
                        q["successAt"] = ""
                json_dump(str(STATE_FILE), STATE)
            return self._json({"ok": True, "message": str(resp.get("message") or "取消申请成功"), "login": get_login()})
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "取消申请失败：" + str(exc)}, 400)

    def _api_grab_start(self, body):
        if GRAB.running:
            return self._json({"ok": False, "error": "抢课任务正在运行，请先停止"}, 400)
        with LOCK:
            for k in ("threads", "delay_min_ms", "delay_max_ms"):
                if k in body:
                    try: STATE[k] = int(body[k])
                    except: pass
            for k in ("ignore_time_conflict", "stop_on_all_success", "auto_cancel"):
                if k in body: STATE[k] = bool(body[k])
            if "duration_sec" in body:
                STATE["duration_sec"] = float(body["duration_sec"] or 0)
            json_dump(str(STATE_FILE), STATE)
        api = SwjtuAPI(STATE.get("cookie", ""))
        try:
            _refresh_course_mode(api)
            _refresh_selection(api)
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": "抢课前刷新选课状态失败：" + str(exc)}, 400)
        with LOCK:
            auto_cancel = bool(STATE.get("auto_cancel", True))
            by_id = {str(c.get("teachId")): c for c in ENRICHED}
            for q in STATE.get("queue", []):
                c = by_id.get(str(q.get("teachId")))
                if c and (c.get("hasApplied") or c.get("hasSelected")) and not q.get("success"):
                    q["success"] = True
                    q["successAt"] = now_str()
            json_dump(str(STATE_FILE), STATE)
            items = [{"teachId": q["teachId"], "courseName": q.get("courseName", "")}
                     for q in STATE.get("queue", []) if q.get("enabled", True) and not q.get("success")]
        cancelled = []
        if auto_cancel and items:
            with LOCK:
                plan_ids = pre_cancel_ids([it["teachId"] for it in items], ENRICHED,
                                          {str(p.get("teachId")) for p in PREFERRED})
            if plan_ids:
                try:
                    for cid in plan_ids:
                        _cancel_request(api, cid)
                        cancelled.append(cid)
                    _refresh_selection(api)
                except Exception as exc:  # noqa: BLE001
                    if cancelled:
                        try:
                            _refresh_selection(api)
                        except Exception:
                            pass
                        with LOCK:
                            for q in STATE.get("queue", []):
                                if q.get("teachId") in cancelled:
                                    q["success"] = False
                                    q["successAt"] = ""
                                    q["enabled"] = False
                                    q["state"] = "replaced"
                                    q["lastMessage"] = "已自动退课，为新教学班让位"
                            json_dump(str(STATE_FILE), STATE)
                    return self._json({"ok": False, "error": "抢课前自动取消旧教学班失败：" + str(exc)}, 400)
                with LOCK:
                    for q in STATE.get("queue", []):
                        if q.get("teachId") in cancelled:
                            q["success"] = False
                            q["successAt"] = ""
                            q["enabled"] = False
                            q["state"] = "replaced"
                            q["lastMessage"] = "已自动退课，为新教学班让位"
                    json_dump(str(STATE_FILE), STATE)
        with LOCK:
            by_id = {str(c.get("teachId")): c for c in ENRICHED}
            for q in STATE.get("queue", []):
                if not q.get("enabled", True):
                    continue
                c = by_id.get(str(q.get("teachId")))
                if c and (c.get("hasApplied") or c.get("hasSelected")) and not q.get("success"):
                    q["success"] = True
                    q["successAt"] = now_str()
            json_dump(str(STATE_FILE), STATE)
            items = [{"teachId": q["teachId"], "courseName": q.get("courseName", "")}
                     for q in STATE.get("queue", []) if q.get("enabled", True) and not q.get("success")]
            cfg = (STATE["threads"], STATE["delay_min_ms"], STATE["delay_max_ms"],
                   STATE["ignore_time_conflict"], STATE["duration_sec"], STATE["stop_on_all_success"])
        if not items:
            return self._json({"ok": False, "error": "队列中没有可抢的课程（均已申请、已停用或未勾选）"}, 400)
        try:
            GRAB.start(items, _grab_send, threads=cfg[0], delay_min_ms=cfg[1], delay_max_ms=cfg[2],
                       ignore_time_conflict=cfg[3], duration_sec=cfg[4], stop_on_all_success=cfg[5])
        except Exception as exc:  # noqa: BLE001
            return self._json({"ok": False, "error": str(exc)}, 400)
        return self._json({"ok": True, "grab": GRAB.status(), "cancelled": cancelled})


def main():
    ap = argparse.ArgumentParser(description="交大抢课台本地服务")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    threading.Thread(target=_watch_loop, daemon=True).start()
    url = f"http://{args.host}:{args.port}"
    print("=" * 62)
    print("  交大抢课台 已启动")
    print(f"  打开 {url}")
    print("  按 Ctrl+C 停止")
    print("=" * 62)
    if not args.no_browser:
        threading.Timer(0.9, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
