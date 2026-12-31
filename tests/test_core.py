# -*- coding: utf-8 -*-
"""核心逻辑单元测试（不访问网络）。"""

import os
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import (GrabEngine, SwjtuAPI, classify_result, conflict_with, filter_courses,
                  fetch_huoshui_teachers, is_rate_limited, occupied_slots, occupied_texts,
                  merge_selected_picked, parse_time_blocks, parse_weeks, plan_schedule, pre_cancel_ids,
                  remaining_seats, slots_of)


class TimeParseTest(unittest.TestCase):
    def test_parse_time_blocks_multi(self):
        text = "1-17周 星期三 3-5节\nX4155(犀浦)\n1-17周 星期二 3-5节\nX1312(犀浦)"
        blocks = parse_time_blocks(text)
        self.assertEqual(len(blocks), 2)
        self.assertEqual((blocks[0]["day"], blocks[0]["start"], blocks[0]["end"]), (3, 3, 5))
        self.assertEqual(blocks[0]["room"], "X4155(犀浦)")
        self.assertEqual(len(blocks[0]["weeks"]), 17)

    def test_slots_and_conflict(self):
        a = slots_of("1-17周 星期三 3-5节\nX4155(犀浦)")
        self.assertEqual(len(a), 51)
        self.assertTrue(conflict_with("1-2周 星期三 4-5节", a))
        self.assertFalse(conflict_with("1-2周 星期四 4-5节", a))
        self.assertEqual(parse_weeks("1-3、5周")[:2], [1, 2])

    def test_occupied_texts_dedupes_selected_course(self):
        preferred = [{"teachId": "B0702", "courseName": "软件能力训练课程设计Ⅰ", "hasSelected": True, "scheduleTime": "1-17周 星期二 9-10节"}]
        mine = [{"teachId": "B0702", "courseName": "软件能力训练课程设计Ⅰ", "classTimePlace": "1-17周 星期二 9-10节"}]
        rows = occupied_texts(preferred, mine)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "已选")


class FilterPlanTest(unittest.TestCase):
    def test_merge_selected_picked(self):
        rows = [
            {"teachId": "a", "hasSelected": True},
            {"teachId": "b", "hasSelected": False},
            {"teachId": "c", "hasSelected": True},
        ]
        self.assertEqual(merge_selected_picked([], rows), ["a", "c"])
        self.assertEqual(merge_selected_picked(["b", "a"], rows), ["a", "c", "b"])

    def test_filter_courses(self):
        rows = [
            {"teachId": "a", "courseName": "A", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1, "applyNumber": 0, "hasApplied": True},
            {"teachId": "b", "courseName": "B", "classTimePlace": "1-17周 星期三 3-5节", "fullNumber": 50, "studentNumber": 1, "applyNumber": 0, "hasApplied": False},
            {"teachId": "c", "courseName": "C", "classTimePlace": "1-17周 星期四 1-2节", "fullNumber": 1, "studentNumber": 1, "applyNumber": 1, "hasApplied": False},
            {"teachId": "d", "courseName": "D", "classTimePlace": "1-17周 星期五 1-2节", "fullNumber": 50, "studentNumber": 1, "applyNumber": 0, "hasApplied": False},
        ]
        pref = [{"teachId": "p", "hasApplied": True, "scheduleTime": "1-17周 星期三 3-5节"}]
        r = filter_courses(rows, pref, [])
        self.assertEqual(r["stats"], {"total": 4, "already": 1, "conflict": 1, "full": 1, "eligible": 1})
        self.assertEqual(r["eligible"][0]["teachId"], "d")

    def test_filter_courses_same_code_already(self):
        rows = [
            {"teachId": "a1", "courseCode": "A001", "courseName": "A", "classTimePlace": "1-17周 星期一 1-2节", "hasApplied": True},
            {"teachId": "a2", "courseCode": "A001", "courseName": "A", "classTimePlace": "1-17周 星期二 1-2节"},
            {"teachId": "b1", "courseCode": "B001", "courseName": "B", "classTimePlace": "1-17周 星期三 1-2节"},
        ]
        r = filter_courses(rows, rows, [])
        self.assertEqual(r["stats"], {"total": 3, "already": 2, "conflict": 0, "full": 0, "eligible": 1})
        self.assertEqual([c["teachId"] for c in r["eligible"]], ["b1"])

    def test_plan_schedule(self):
        rows = [
            {"teachId": "1", "courseName": "A", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "2", "courseName": "A", "classTimePlace": "1-17周 星期二 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "3", "courseName": "B", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "4", "courseName": "B", "classTimePlace": "1-17周 星期日 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
        ]
        r = plan_schedule(["A", "B"], rows, frozenset())
        self.assertEqual(len(r["solutions"]), 3)
        pairs = {tuple(sorted((i["name"], i["teachId"]) for i in s["items"])) for s in r["solutions"]}
        self.assertIn((("A", "1"), ("B", "4")), pairs)
        self.assertIn((("A", "2"), ("B", "3")), pairs)
        for s in r["solutions"]:
            for item in s["items"]:
                self.assertTrue(item["blocks"])
                self.assertIn(item["blocks"][0]["day"], (1, 2, 7))
        r2 = plan_schedule(["A", "Z"], rows, frozenset())
        self.assertEqual(r2["unresolved"], ["Z"])

    def test_plan_schedule_force_conflict(self):
        rows = [
            {"teachId": "1", "courseName": "A", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1},
            {"teachId": "2", "courseName": "A", "classTimePlace": "1-17周 星期二 1-2节", "fullNumber": 50, "studentNumber": 1},
        ]
        occupied = slots_of("1-17周 星期一 1-2节") | slots_of("1-17周 星期二 1-2节")
        self.assertEqual(plan_schedule(["A"], rows, occupied)["solutions"], [])
        forced = plan_schedule(["A"], rows, occupied, force_ids=["1"])
        self.assertEqual([[i["teachId"] for i in s["items"]] for s in forced["solutions"]], [["1"]])

    def test_plan_schedule_applied_not_skipped(self):
        rows = [
            {"teachId": "1", "courseName": "A", "classTimePlace": "1-17周 星期一 1-2节", "hasApplied": True},
            {"teachId": "2", "courseName": "A", "classTimePlace": "1-17周 星期二 1-2节"},
        ]
        r = plan_schedule(["A"], rows, frozenset())
        self.assertEqual(r["total"], 2)
        self.assertEqual(r["satisfied"], [])
        self.assertEqual([[i["teachId"] for i in s["items"]] for s in r["solutions"]], [["1"], ["2"]])
        self.assertTrue(r["solutions"][0]["items"][0]["hasApplied"])

    def test_plan_schedule_course_code_unique(self):
        rows = [
            {"teachId": "a1", "courseCode": "A001", "courseName": "同名课", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "a2", "courseCode": "A001", "courseName": "同名课", "classTimePlace": "1-17周 星期二 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "b1", "courseCode": "B001", "courseName": "B", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "b2", "courseCode": "B001", "courseName": "B", "classTimePlace": "1-17周 星期日 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
            {"teachId": "c1", "courseCode": "C001", "courseName": "同名课", "classTimePlace": "1-17周 星期六 1-2节", "fullNumber": 50, "studentNumber": 1, "creditHour": 2},
        ]
        r = plan_schedule(["A001", "B001", "C001"], rows, frozenset())
        self.assertTrue(r["solutions"])
        for s in r["solutions"]:
            codes = [i["courseCode"] for i in s["items"]]
            self.assertEqual(sorted(codes), ["A001", "B001", "C001"])
            self.assertEqual(len(codes), len(set(codes)))
        both = plan_schedule(["A001"], rows, frozenset(), force_ids=["a1", "a2"])
        self.assertTrue(both["solutions"])
        for s in both["solutions"]:
            self.assertEqual(len(s["items"]), 1)
            self.assertEqual(s["items"][0]["courseCode"], "A001")
        only = plan_schedule(["A001", "B001", "C001"], rows, frozenset(),
                             force_ids=["a1", "b2", "c1"], allowed_ids=["a1", "b2", "c1"])
        self.assertEqual([[i["teachId"] for i in s["items"]] for s in only["solutions"]],
                         [["a1", "b2", "c1"]])
        self.assertEqual(plan_schedule(["同名课"], rows, frozenset())["unresolved"], ["同名课"])

    def test_plan_schedule_code_already_taken(self):
        rows = [
            {"teachId": "a1", "courseCode": "A001", "courseName": "A", "classTimePlace": "1-17周 星期一 1-2节", "hasApplied": True},
            {"teachId": "a2", "courseCode": "A001", "courseName": "A", "classTimePlace": "1-17周 星期二 1-2节", "fullNumber": 50, "studentNumber": 1},
        ]
        r = plan_schedule(["A001"], rows, frozenset(), force_ids=["a2"])
        self.assertEqual(r["requirementCodes"], ["A001"])
        self.assertEqual(r["total"], 2)
        self.assertEqual({s["items"][0]["teachId"] for s in r["solutions"]}, {"a1", "a2"})

    def test_plan_schedule_enumerates_all_and_pages(self):
        rows = [
            {"teachId": "a1", "courseCode": "A001", "courseName": "A", "staffName": "张", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1},
            {"teachId": "a2", "courseCode": "A001", "courseName": "A", "staffName": "李", "classTimePlace": "1-17周 星期二 1-2节", "fullNumber": 50, "studentNumber": 1},
            {"teachId": "b1", "courseCode": "B001", "courseName": "B", "staffName": "王", "classTimePlace": "1-17周 星期一 1-2节", "fullNumber": 50, "studentNumber": 1},
            {"teachId": "b2", "courseCode": "B001", "courseName": "B", "staffName": "赵", "classTimePlace": "1-17周 星期三 1-2节", "fullNumber": 50, "studentNumber": 1},
            {"teachId": "c1", "courseCode": "C001", "courseName": "C", "staffName": "钱", "classTimePlace": "1-17周 星期二 1-2节", "fullNumber": 50, "studentNumber": 1},
            {"teachId": "c2", "courseCode": "C001", "courseName": "C", "staffName": "孙", "classTimePlace": "1-17周 星期四 1-2节", "fullNumber": 50, "studentNumber": 1},
        ]
        r = plan_schedule(["A001", "B001", "C001"], rows, frozenset())
        self.assertEqual(r["total"], 4)
        self.assertEqual(r["returned"], 4)
        self.assertEqual([s["index"] for s in r["solutions"]], [1, 2, 3, 4])
        keys = [tuple(sorted(i["teachId"] for i in s["items"])) for s in r["solutions"]]
        self.assertEqual(len(set(keys)), 4)
        self.assertIn(("a1", "b2", "c1"), keys)
        self.assertIn(("a1", "b2", "c2"), keys)
        self.assertIn(("a2", "b1", "c2"), keys)
        self.assertIn(("a2", "b2", "c2"), keys)
        p1 = plan_schedule(["A001", "B001", "C001"], rows, frozenset(), max_plans=2)
        p2 = plan_schedule(["A001", "B001", "C001"], rows, frozenset(), max_plans=2, offset=2)
        self.assertEqual(p1["total"], 4)
        self.assertEqual(p2["total"], 4)
        self.assertTrue(p1["truncated"])
        self.assertFalse(p2["truncated"])
        self.assertEqual([s["index"] for s in p1["solutions"]], [1, 2])
        self.assertEqual([s["index"] for s in p2["solutions"]], [3, 4])
        page_keys = [tuple(sorted(i["teachId"] for i in s["items"])) for s in p1["solutions"] + p2["solutions"]]
        self.assertEqual(set(page_keys), set(keys))
        self.assertEqual(plan_schedule(["A001"], rows, frozenset(), max_plans=2, offset=9)["solutions"], [])


class ClassifyTest(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(classify_result({"status": True, "message": "ok"})[0], "success")
        self.assertEqual(classify_result({"success": True})[0], "success")
        self.assertEqual(classify_result({"data": {"needConfirm": True, "conflictMessage": "冲突"}})[0], "need_confirm")
        self.assertEqual(classify_result({"errorCode": "TIME_CONFLICT_CONFIRM"})[0], "need_confirm")
        self.assertEqual(classify_result({"message": "操作过于频繁，请稍后再试"})[0], "rate_limit")
        self.assertEqual(classify_result({"message": "该课程已申请"})[0], "duplicate")
        self.assertEqual(classify_result({"code": "00000", "message": "选课申请成功"})[0], "success")
        self.assertEqual(classify_result({"code": "500", "message": "选课失败"})[0], "error")
        self.assertEqual(classify_result({"message": "爆满"})[0], "error")
        self.assertTrue(is_rate_limited({"msg": "稍后再试"}))

    def test_remaining(self):
        self.assertIsNone(remaining_seats({"fullNumber": 0}))
        self.assertEqual(remaining_seats({"fullNumber": 10, "studentNumber": 3, "applyNumber": 5}), 5)


class CancelTest(unittest.TestCase):
    def test_pre_cancel_same_code_and_preferred_conflict(self):
        rows = [
            {"teachId": "old1", "courseCode": "E1", "classTimePlace": "1-17周 星期五 3-4节", "hasApplied": True},
            {"teachId": "new1", "courseCode": "E1", "classTimePlace": "1-17周 星期二 1-2节"},
            {"teachId": "old2", "courseCode": "E2", "classTimePlace": "1-17周 星期五 3-4节", "hasApplied": True},
            {"teachId": "new2", "courseCode": "E3", "classTimePlace": "1-17周 星期五 3-4节"},
        ]
        self.assertEqual(pre_cancel_ids(["new1"], rows, {"new1"}), ["old1"])
        self.assertEqual(pre_cancel_ids(["new2"], rows, {"new2", "old2"}), ["old2"])
        self.assertEqual(pre_cancel_ids(["new2"], rows, {"new2"}), [])
        self.assertEqual(pre_cancel_ids(["old1"], rows, {"old1", "new1"}), [])

    def test_pre_cancel_includes_selected_same_code(self):
        rows = [
            {"teachId": "old", "courseCode": "E1", "classTimePlace": "1-17周 星期二 9-10节", "hasSelected": True},
            {"teachId": "new", "courseCode": "E1", "classTimePlace": "1-17周 星期一 6-7节"},
        ]
        self.assertEqual(pre_cancel_ids(["new"], rows, {"old", "new"}), ["old"])

    def test_cancel_application_request(self):
        api = SwjtuAPI("ytoken=x")
        seen = {}
        def fake(method, path, params=None, json_body=None):
            seen.update(method=method, path=path, params=params)
            return {"status": True}
        api._request = fake
        api.cancel_application("B1386")
        self.assertEqual(seen["method"], "DELETE")
        self.assertEqual(seen["path"], "/register/student-course/apply/B1386")
        self.assertEqual(seen["params"]["applyAction"], "add")
        self.assertEqual(seen["params"]["courseSelectionClient"], "web")


class LoginTest(unittest.TestCase):
    def test_login_code_request(self):
        api = SwjtuAPI("")
        seen = {}
        def fake(method, path, params=None, json_body=None):
            seen.update(method=method, path=path)
            return {"code": "00000", "data": {"img": "data:image/png;base64,x", "uuid": "u1", "salt": "s1"}}
        api._request = fake
        data = api.get_login_code()
        self.assertEqual(seen["method"], "GET")
        self.assertEqual(seen["path"], "/code")
        self.assertEqual(data["uuid"], "u1")

    def test_login_password_request(self):
        api = SwjtuAPI("")
        seen = {}
        def fake(method, path, params=None, json_body=None):
            seen.update(method=method, path=path, params=params, json_body=json_body)
            return {"code": "00000", "data": {"token": "tok123"}}
        api._request = fake
        data = api.login_password("20250001", "pw", "abcd", "u1", "s1")
        self.assertEqual(seen["method"], "POST")
        self.assertEqual(seen["path"], "/login")
        self.assertEqual(seen["params"], {"code": "abcd", "uuid": "u1"})
        self.assertEqual(seen["json_body"], {"username": "20250001", "password": "pw", "code": "abcd",
                                             "uuid": "u1", "salt": "s1", "from": "web"})
        self.assertEqual(data["token"], "tok123")

    def test_login_password_requires_token(self):
        api = SwjtuAPI("")
        api._request = lambda *a, **k: {"code": "00000", "data": {}}
        with self.assertRaises(Exception):
            api.login_password("20250001", "pw", "abcd", "u1", "s1")


class EngineTest(unittest.TestCase):
    def test_engine_multi_thread(self):
        calls = []
        def send(tid, ignore):
            calls.append(tid)
            return {"status": True, "message": "选课申请提交成功"}

        eng = GrabEngine()
        eng.start([{"teachId": "x", "courseName": "X"}, {"teachId": "y", "courseName": "Y"}],
                  send, threads=4, delay_min_ms=0, delay_max_ms=0, stop_on_all_success=True)
        for _ in range(200):
            if not eng.running:
                break
            time.sleep(0.01)
        st = eng.status()
        self.assertFalse(st["running"])
        self.assertEqual(st["stats"]["success"], 2)
        self.assertEqual(set(calls), {"x", "y"})
        self.assertTrue(all(r["success"] for r in st["records"]))

    def test_duplicate_stays_pending_until_success(self):
        calls = {"n": 0}
        def send(tid, ignore):
            calls["n"] += 1
            if calls["n"] < 2:
                return {"success": False, "msg": "存在重复选课"}
            return {"success": True, "message": "选课成功"}

        eng = GrabEngine()
        eng.start([{"teachId": "x", "courseName": "X"}], send, threads=1,
                  delay_min_ms=0, delay_max_ms=0, stop_on_all_success=True)
        for _ in range(300):
            if not eng.running:
                break
            time.sleep(0.01)
        st = eng.status()
        self.assertFalse(st["running"])
        self.assertEqual(calls["n"], 2)
        self.assertEqual(st["stats"]["success"], 1)
        self.assertTrue(st["records"][0]["success"])
        self.assertFalse(st["logs"][0]["ok"])

    def test_success_callback_runs_outside_engine_lock_and_once(self):
        entered = threading.Event()
        release = threading.Event()
        calls = []

        def on_success(tid):
            calls.append(tid)
            entered.set()
            release.wait(3)

        def send(tid, ignore):
            return {"success": True, "message": "选课成功"}

        eng = GrabEngine(on_success=on_success)
        status_thread = None
        try:
            eng.start([{"teachId": "x", "courseName": "X"}, {"teachId": "y", "courseName": "Y"}],
                      send, threads=4, delay_min_ms=0, delay_max_ms=0, stop_on_all_success=True)
            self.assertTrue(entered.wait(2))
            seen = {}
            status_thread = threading.Thread(target=lambda: seen.update(eng.status()), daemon=True)
            status_thread.start()
            status_thread.join(0.5)
            self.assertFalse(status_thread.is_alive(), "on_success 持有引擎锁，status() 被卡住")
            release.set()
            for _ in range(300):
                if not eng.running:
                    break
                time.sleep(0.01)
            self.assertFalse(eng.running)
            self.assertEqual(sorted(calls), ["x", "y"])
        finally:
            release.set()
            if status_thread is not None:
                status_thread.join(1)


class OfflineScheduleTest(unittest.TestCase):
    def test_student_schedule_normalizes_times(self):
        api = SwjtuAPI("")
        seen = {}

        def fake(method, path, params=None, json_body=None):
            seen.update(method=method, path=path, params=params)
            return {"code": "00000", "data": [{
                "teachId": "B0001", "courseCode": "C001", "courseName": "测试课",
                "classTime1": "1-17周 星期一 3-4节", "classPlace1": "X4155(犀浦)",
                "classTime2": "1-17周 星期三 6-7节", "classPlace2": "",
                "classTimePlace": None, "hasSelected": None,
            }]}

        api._request = fake
        rows = api.get_student_schedule("nextTerm")
        self.assertEqual(seen["path"], "/common/course-schedule/student-course-schedule")
        self.assertEqual(seen["params"], {"term": "nextTerm"})
        self.assertEqual(rows[0]["classTimePlace"], "1-17周 星期一 3-4节\nX4155(犀浦)\n1-17周 星期三 6-7节")
        self.assertTrue(rows[0]["hasSelected"])
        self.assertFalse(rows[0]["hasApplied"])

    def test_live_sync_starts_inside_window(self):
        import app
        from datetime import datetime, timedelta

        now = datetime.now()
        started = []

        class FakeThread:
            def __init__(self, target=None, daemon=None):
                self.target = target

            def start(self):
                started.append(self.target)

        old_thread, old_source, old_live, old_param = (
            app.threading.Thread, app.CATALOG_META.get("source"), dict(app.LIVE_SYNC), app.PARAM_DOC)
        try:
            app.threading.Thread = FakeThread
            app.CATALOG_META["source"] = "offline"
            app.LIVE_SYNC.update(running=False, lastTs=0.0, error="", attempts=0)
            app.PARAM_DOC = {"parameters": {"courseSelectionSysConfig": {
                "courseBeginTime": (now - timedelta(minutes=1)).strftime("%Y-%m-%d %H:%M:%S"),
                "courseEndTime": (now + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S"),
            }}}
            app._maybe_live_sync({"verified": True, "chooseTime": False})
            self.assertEqual(started, [app._live_sync_worker])
            self.assertTrue(app.LIVE_SYNC["running"])
            app._maybe_live_sync({"verified": True, "chooseTime": False})
            self.assertEqual(len(started), 1)
        finally:
            app.threading.Thread = old_thread
            app.CATALOG_META["source"] = old_source
            app.LIVE_SYNC.clear()
            app.LIVE_SYNC.update(old_live)
            app.PARAM_DOC = old_param


class WatchAutoGrabTest(unittest.TestCase):
    def test_watch_auto_grab_pre_cancels_and_starts(self):
        import app
        old_grab, old_cancel, old_refresh = app.GRAB, app._cancel_request, app._refresh_selection
        old_enriched, old_state, old_dump = app.ENRICHED, app.STATE, app.json_dump
        old_ws, old_watch_prev = dict(app.WATCH_STATE), dict(app.WATCH_PREV)

        class FakeGrab:
            def __init__(self):
                self.running = False
                self.started = None

            def start(self, items, send, **kw):
                self.started = (items, send, kw)
                self.running = True

        fake = FakeGrab()
        cancelled = []
        old_row = {"teachId": "old", "courseCode": "C1", "courseName": "旧课", "staffName": "周银",
                   "classTimePlace": "1-17周 星期一 1-2节", "hasSelected": True,
                   "fullNumber": 40, "studentNumber": 20, "applyNumber": 0}
        new_row = {"teachId": "new", "courseCode": "C1", "courseName": "新课", "staffName": "时巧",
                   "classTimePlace": "1-17周 星期二 1-2节", "hasSelected": False,
                   "fullNumber": 40, "studentNumber": 10, "applyNumber": 0}
        app.ENRICHED = [old_row, new_row]
        app.STATE = {"watch": ["new"], "auto_cancel": True, "threads": 2,
                     "delay_min_ms": 10, "delay_max_ms": 20, "ignore_time_conflict": False,
                     "duration_sec": 0, "stop_on_all_success": True, "queue": []}
        app.WATCH_STATE.update(checking=False, lastCheck="", lastError="", lastTs=0.0,
                               interval=5, lastResult="")
        app.WATCH_PREV.clear()
        app.GRAB = fake
        app.json_dump = lambda *a, **k: None
        app._cancel_request = lambda api, tid: cancelled.append(tid) or {"code": "00000"}

        def fake_refresh(api):
            old_row["hasSelected"] = False

        app._refresh_selection = fake_refresh
        try:
            app._watch_auto_grab(object(), ["new"])
            self.assertEqual(cancelled, ["old"])
            self.assertIsNotNone(fake.started)
            self.assertEqual([x["teachId"] for x in fake.started[0]], ["new"])
            self.assertEqual(fake.started[2]["threads"], 2)
            self.assertEqual(app.STATE["watch"], ["new"])
            self.assertEqual(app.WATCH_STATE["interval"], 5)
        finally:
            app.GRAB, app._cancel_request, app._refresh_selection = old_grab, old_cancel, old_refresh
            app.ENRICHED, app.STATE, app.json_dump = old_enriched, old_state, old_dump
            app.WATCH_STATE.clear()
            app.WATCH_STATE.update(old_ws)
            app.WATCH_PREV.clear()
            app.WATCH_PREV.update(old_watch_prev)

    def test_watch_success_removes_same_code_from_watch(self):
        import app
        old_state, old_enriched, old_alerts = app.STATE, app.ENRICHED, app.ALERTS
        old_seq, old_dump = app.WATCH_SEQ, app.json_dump
        old_ws, old_watch_prev = dict(app.WATCH_STATE), dict(app.WATCH_PREV)
        try:
            app.STATE = {"queue": [], "watch": ["new", "other"]}
            app.ENRICHED = [
                {"teachId": "new", "courseCode": "C1", "courseName": "新课", "staffName": "时巧",
                 "hasSelected": True, "fullNumber": 40, "studentNumber": 10, "applyNumber": 0},
                {"teachId": "other", "courseCode": "C2", "courseName": "另一门", "staffName": "老师"},
            ]
            app.ALERTS = []
            app.WATCH_SEQ = 0
            app.json_dump = lambda *a, **k: None
            app._mark_queue_success("new")
            self.assertEqual(app.STATE["watch"], ["other"])
            self.assertEqual(app.ALERTS[0]["id"], 1)
            self.assertIn("已自动选上", app.ALERTS[0]["message"])
        finally:
            app.STATE, app.ENRICHED, app.ALERTS = old_state, old_enriched, old_alerts
            app.WATCH_SEQ, app.json_dump = old_seq, old_dump
            app.WATCH_STATE.clear()
            app.WATCH_STATE.update(old_ws)
            app.WATCH_PREV.clear()
            app.WATCH_PREV.update(old_watch_prev)


class ConcurrencyTest(unittest.TestCase):
    def test_state_payload_reads_grab_status_before_holding_lock(self):
        import app

        seen = []

        class ProbeGrab:
            running = False

            def status(self):
                seen.append(app.LOCK._is_owned())
                return {"records": [], "running": False, "stats": {}, "logs": []}

        old_grab, old_watch, old_live = app.GRAB, app._maybe_watch_check, app._maybe_live_sync
        app.GRAB = ProbeGrab()
        app._maybe_watch_check = lambda: None
        app._maybe_live_sync = lambda login: None
        try:
            res = app.state_payload()
            self.assertEqual(seen, [False])
            self.assertIn("grab", res)
        finally:
            app.GRAB, app._maybe_watch_check, app._maybe_live_sync = old_grab, old_watch, old_live

    def test_json_dump_parallel_writes(self):
        import json
        import tempfile
        from core import json_dump

        errors = []
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "state.json")

            def writer(i):
                try:
                    for j in range(30):
                        json_dump(path, {"writer": i, "n": j})
                except Exception as exc:  # noqa: BLE001
                    errors.append(repr(exc))

            threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
            for th in threads:
                th.start()
            for th in threads:
                th.join()
            self.assertEqual(errors, [])
            with open(path, encoding="utf-8") as f:
                self.assertIn("writer", json.load(f))
            self.assertEqual(os.listdir(td), ["state.json"])


class HuoshuiTest(unittest.TestCase):
    def test_fetch_huoshui_teachers_weighted_scores(self):
        import json

        class FakeResp:
            def __init__(self, payload):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(self.payload, ensure_ascii=False).encode("utf-8")

        payload = {"data": [
            {"profId": 1, "courseId": "c1", "reviewCount": 2, "rateOverall": 4.0,
             "updatedAt": "2026-01-01", "prof": {"id": 1, "name": "张三", "dept": {"name": "信息学院"}}},
            {"profId": 1, "courseId": "c2", "reviewCount": 1, "rateOverall": 5.0,
             "updatedAt": "2026-01-02", "prof": {"id": 1, "name": "张三", "dept": {"name": "信息学院"}}},
            {"profId": 2, "courseId": "c1", "reviewCount": 0, "rateOverall": None,
             "updatedAt": "2026-01-03", "prof": {"id": 2, "name": "李四"}},
        ]}
        with patch("core.urllib.request.urlopen", return_value=FakeResp(payload)):
            doc = fetch_huoshui_teachers()
        self.assertEqual(doc["totalRows"], 3)
        self.assertEqual(doc["ratedProfCount"], 1)
        self.assertEqual(doc["teacherCount"], 1)
        self.assertEqual(doc["teachers"]["张三"]["score"], 4.33)
        self.assertEqual(doc["teachers"]["张三"]["reviews"], 3)


if __name__ == "__main__":
    unittest.main()
