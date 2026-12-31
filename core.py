# -*- coding: utf-8 -*-
"""交大抢课台核心模块：教务接口、课表解析、智能筛选、智能排课、多线程抢课引擎。

全部基于 Python 标准库，无第三方依赖。
"""

from __future__ import annotations

import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from datetime import datetime
from functools import lru_cache
from typing import Any, Callable, Iterable


BASE_URL = "https://yhxt.swjtu.edu.cn/yethan"
SELECTION_URL = "https://yhxt.swjtu.edu.cn/study/teach/selection/index"
HUOSHUI_BASE_URL = "https://api.huoshui.org"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
REQUEST_TIMEOUT = 20
MAX_CAPACITY_BATCH = 100
_JSON_LOCK = threading.Lock()


class ApiError(RuntimeError):
    """接口请求或业务返回异常。"""


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---------------------------------------------------------------------------
# 教务 HTTP 客户端
# ---------------------------------------------------------------------------


def parse_cookie_text(text: str) -> dict[str, str]:
    """把浏览器复制的 Cookie 文本拆成字典（兼容分号、换行、Cookie: 前缀）。"""
    text = (text or "").strip().strip('"').strip("'")
    text = re.sub(r"^\s*cookie\s*:\s*", "", text, flags=re.IGNORECASE)
    if text and "=" not in text and text.count(".") >= 2:
        return {"ytoken": text}
    cookies: dict[str, str] = {}
    for part in re.split(r"[;\n\r]+", text):
        part = part.strip()
        if "=" in part:
            key, value = part.split("=", 1)
            cookies[key.strip()] = value.strip()
    return cookies


class SwjtuAPI:
    """西南交通大学（yhxt.swjtu.edu.cn）选课系统客户端。"""

    def __init__(self, cookie_text: str = ""):
        self.cookie_text = ""
        self.cookies: dict[str, str] = {}
        self.token = ""
        self.set_cookie(cookie_text)

    def set_cookie(self, cookie_text: str) -> None:
        self.cookie_text = (cookie_text or "").strip()
        self.cookies = parse_cookie_text(self.cookie_text)
        self.token = self.cookies.get("ytoken", "")

    def _request(self, method: str, path: str, params: dict | None = None,
                 json_body: dict | None = None) -> dict:
        url = BASE_URL + path
        if params:
            clean = {k: v for k, v in params.items() if v is not None}
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(clean)
        data = None
        if method.upper() == "POST":
            data = json.dumps(json_body or {}, ensure_ascii=False).encode("utf-8")
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": SELECTION_URL,
            "Origin": "https://yhxt.swjtu.edu.cn",
            "Content-Type": "application/json",
        }
        if self.token:
            headers["ytoken"] = self.token
        if self.cookie_text:
            cookie_line = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
            headers["Cookie"] = cookie_line
        req = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:200]
            raise ApiError(f"HTTP {exc.code}: {body}") from exc
        except Exception as exc:  # URLError / 超时
            raise ApiError(f"网络请求失败: {exc}") from exc
        try:
            payload = json.loads(raw)
        except Exception as exc:
            raise ApiError("接口返回不是 JSON: " + raw[:200]) from exc
        if not isinstance(payload, dict):
            raise ApiError("接口返回格式异常: " + str(payload)[:200])
        return payload

    @staticmethod
    def _ok(payload: dict) -> bool:
        return str(payload.get("code", "")) in ("00000", "0", "200", "")

    @staticmethod
    def _err_message(payload: dict) -> str:
        return str(payload.get("message") or payload.get("msg") or payload.get("errorMessage") or "未知错误")

    # ---- 基础查询 ----
    def get_parameters(self) -> dict:
        resp = self._request("GET", "/register/course-choose-overview/getParameters")
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        return resp.get("data") or {}

    def get_student_info(self) -> dict:
        resp = self._request("GET", "/register/student-course/info")
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        return resp.get("data") or {}

    def check_choose_time(self) -> Any:
        resp = self._request("GET", "/register/student-course/check-choose-time")
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        return resp.get("data")

    def get_login_code(self) -> dict:
        """获取登录图形验证码：img 为 data URL，uuid/salt 用于提交登录。"""
        resp = self._request("GET", "/code")
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        data = resp.get("data") or {}
        if not isinstance(data, dict) or not data.get("img") or not data.get("uuid"):
            raise ApiError("验证码接口返回异常")
        return data

    def login_password(self, username: str, password: str, code: str,
                       uuid: str, salt: str) -> dict:
        """用学号、密码和图形验证码登录，返回包含 ytoken 的用户信息。"""
        resp = self._request(
            "POST", "/login", params={"code": code, "uuid": uuid},
            json_body={"username": username, "password": password, "code": code,
                       "uuid": uuid, "salt": salt, "from": "web"},
        )
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        data = resp.get("data") or {}
        if not isinstance(data, dict) or not data.get("token"):
            raise ApiError("登录接口未返回 ytoken")
        return data

    def get_my_courses(self, term_id: str) -> list:
        resp = self._request("GET", "/register/student-course-list/my-courses",
                             params={"termId": term_id, "courseSelectionClient": "web"})
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        data = resp.get("data")
        return data if isinstance(data, list) else (data or {}).get("list", []) if isinstance(data, dict) else []

    def get_student_schedule(self, term: str = "nextTerm") -> list:
        """查询当前登录用户已选上的课程；term=nextTerm 返回下学期课表。"""
        resp = self._request("GET", "/common/course-schedule/student-course-schedule",
                             params={"term": term})
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        data = resp.get("data")
        rows = data if isinstance(data, list) else (data or {}).get("list", []) if isinstance(data, dict) else []
        out = []
        for raw in rows:
            row = dict(raw)
            if not row.get("classTimePlace"):
                parts = []
                for i in range(1, 41):
                    t = str(row.get(f"classTime{i}") or "").strip()
                    if not t:
                        continue
                    p = str(row.get(f"classPlace{i}") or "").strip()
                    parts.append(t + ("\n" + p if p else ""))
                row["classTimePlace"] = "\n".join(parts)
            row["scheduleTime"] = row.get("scheduleTime") or row.get("classTimePlace") or ""
            row["hasSelected"] = True
            row["hasApplied"] = False
            row["status"] = "已选"
            out.append(row)
        return out

    def get_preferred(self, term_id: str, page_size: int = 200) -> list:
        resp = self._request("GET", "/register/student-course/preferred-list",
                             params={"termId": term_id, "pageNum": 1, "pageSize": page_size,
                                     "courseSelectionClient": "web"})
        if not self._ok(resp):
            raise ApiError(self._err_message(resp))
        data = resp.get("data")
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            return data.get("list") or data.get("records") or data.get("rows") or []
        return []

    def get_course_page(self, term_id: str, page_num: int, page_size: int = 100) -> dict:
        """返回 {total, data:[...], code, msg, pageNum, pageSize}。"""
        return self._request(
            "GET", "/register/student-course-list/non-preferred-page",
            params={"termId": term_id, "pageNum": page_num, "pageSize": page_size,
                    "courseSelectionClient": "web"},
        )

    def fetch_all_courses(self, term_id: str, page_size: int = 100,
                          progress: Callable[[int, int], None] | None = None,
                          stop_event: threading.Event | None = None) -> tuple[int, list]:
        """并发无关地顺序拉取全校课表（47 页左右，带限流退避）。

        返回 (total, 全部课程数组)。
        """
        first = self.get_course_page(term_id, 1, page_size)
        if not self._ok(first):
            raise ApiError(self._err_message(first))
        total = int(first.get("total") or 0)
        rows = list(first.get("data") or [])
        if progress:
            progress(len(rows), total)
        pages = (total + page_size - 1) // page_size
        for page in range(2, pages + 1):
            if stop_event is not None and stop_event.is_set():
                break
            attempt = 0
            while True:
                resp = self.get_course_page(term_id, page, page_size)
                if self._ok(resp):
                    break
                if is_rate_limited(resp) and attempt < 5:
                    attempt += 1
                    time.sleep(2 ** attempt)
                    continue
                raise ApiError(self._err_message(resp))
            rows.extend(resp.get("data") or [])
            if progress:
                progress(len(rows), total)
            time.sleep(random.uniform(0.12, 0.25))
        return total, rows

    def get_capacity(self, teach_ids: Iterable[str]) -> dict:
        """批量查容量，单个请求最多 100 个 teachId（实测 200 会“请求参数错误”）。"""
        ids = list(dict.fromkeys(str(x) for x in teach_ids if x))
        out: dict[str, dict] = {}
        for i in range(0, len(ids), MAX_CAPACITY_BATCH):
            chunk = ids[i:i + MAX_CAPACITY_BATCH]
            attempt = 0
            while True:
                resp = self._request(
                    "GET", "/register/student-course-list/course-capacity",
                    params={"teachIds": ",".join(chunk), "courseSelectionClient": "web"},
                )
                if self._ok(resp):
                    break
                if is_rate_limited(resp) and attempt < 5:
                    attempt += 1
                    time.sleep(2 ** attempt)
                    continue
                raise ApiError(self._err_message(resp))
            for item in resp.get("data") or []:
                out[item.get("teachId", "")] = item
            time.sleep(0.6)
        return out

    # ---- 选课动作 ----
    def apply_course(self, teach_id: str, choose_score: int = 0,
                     ignore_time_conflict: bool = False) -> dict:
        """申请选课模式（courseMode=2）：提交选课申请。"""
        return self._request(
            "POST", "/register/student-course/apply",
            params={"teachId": teach_id, "applyAction": "add", "chooseScore": choose_score,
                    "ignoreTimeConflict": "true" if ignore_time_conflict else "false",
                    "courseSelectionClient": "web"},
        )

    def select_course(self, term_id: str, teach_id: str,
                      ignore_time_conflict: bool = False) -> dict:
        """实时选课模式（courseMode=1）：直接选课。"""
        return self._request(
            "POST", "/register/course-selection/select",
            params={"termId": term_id, "teachId": teach_id,
                    "ignoreTimeConflict": "true" if ignore_time_conflict else "false",
                    "courseSelectionClient": "web"},
        )

    def cancel_application(self, teach_id: str) -> dict:
        """申请选课模式（courseMode=2）：取消已提交的选课申请。"""
        return self._request(
            "DELETE", "/register/student-course/apply/" + urllib.parse.quote(str(teach_id), safe=""),
            params={"applyAction": "add", "courseSelectionClient": "web"},
        )

    def drop_course(self, term_id: str, teach_id: str) -> dict:
        """实时选课模式（courseMode=1）：退掉已选课程。"""
        return self._request(
            "POST", "/register/course-selection/drop",
            params={"termId": term_id, "teachId": teach_id, "courseSelectionClient": "web"},
        )


def is_rate_limited(resp: dict) -> bool:
    msg = str(resp.get("message") or resp.get("msg") or "")
    return "频繁" in msg or "稍后" in msg or "稍候" in msg


# ---------------------------------------------------------------------------
# 课表解析 / 冲突判断
# ---------------------------------------------------------------------------

_WEEKDAY = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7}
_TIME_RE = re.compile(
    r"(?:第\s*)?([0-9]+(?:\s*[、,，\-–—~至]\s*[0-9]+)*)\s*周\s*(?:星期|周)\s*([一二三四五六日天])\s*"
    r"(\d+)\s*[\-–—~至]\s*(\d+)\s*节"
)


def parse_weeks(expr: str) -> list[int]:
    weeks: set[int] = set()
    for token in re.split(r"[、,，]", expr):
        token = token.strip()
        m = re.match(r"^(\d+)\s*[\-–—~至]\s*(\d+)$", token)
        if m:
            a, b = int(m.group(1)), int(m.group(2))
            if a <= b <= 60:
                weeks.update(range(a, b + 1))
        elif token.isdigit():
            weeks.add(int(token))
    return sorted(weeks)


def parse_time_blocks(text: str) -> list[dict]:
    """把 classTimePlace / scheduleTime 文本解析成时间块列表。

    文本通常是「1-17周 星期三 3-5节\\nX4155(犀浦)」这样的成对行，
    多段之间直接换行相连；也兼容缺教室行、只有周次等残片。
    """
    lines = [ln.strip() for ln in (text or "").replace("\r", "\n").split("\n") if ln.strip()]
    blocks: list[dict] = []
    i = 0
    while i < len(lines):
        m = _TIME_RE.search(lines[i])
        if not m:
            i += 1
            continue
        weeks = parse_weeks(m.group(1))
        day = _WEEKDAY[m.group(2)]
        start, end = int(m.group(3)), int(m.group(4))
        j = i + 1
        rooms = []
        while j < len(lines) and not _TIME_RE.search(lines[j]):
            rooms.append(lines[j])
            j += 1
        blocks.append({
            "weeks": weeks, "day": day, "start": start, "end": end,
            "room": " / ".join(rooms), "text": lines[i],
        })
        i = j
    return blocks


@lru_cache(maxsize=8192)
def slots_of(text: str) -> frozenset:
    """时间文本 → 占用格子集合 {(周, 星期, 节次), ...}。"""
    out: set[tuple[int, int, int]] = set()
    for b in parse_time_blocks(text):
        for w in b["weeks"]:
            for p in range(b["start"], b["end"] + 1):
                out.add((w, b["day"], p))
    return frozenset(out)


def conflict_with(text: str, occupied: frozenset) -> bool:
    return bool(slots_of(text or "") & occupied)


def occupied_slots(preferred: list, my_courses: list) -> frozenset:
    """当前已选课表（已申请/已选/已选上的课）占用的全部格子。"""
    out: set[tuple[int, int, int]] = set()
    for row in preferred or []:
        if row.get("hasApplied") or row.get("hasSelected") or row.get("status") in ("已申请", "已选", "已选上"):
            out |= set(slots_of(row.get("scheduleTime") or row.get("classTimePlace") or ""))
    for row in my_courses or []:
        out |= set(slots_of(row.get("classTimePlace") or row.get("scheduleTime") or ""))
    return frozenset(out)


def occupied_texts(preferred: list, my_courses: list) -> list[dict]:
    """给筛选页展示用的已占课表条目。"""
    rows: dict[str, dict] = {}
    for row in preferred or []:
        if row.get("hasApplied") or row.get("hasSelected") or row.get("status") in ("已申请", "已选", "已选上"):
            tid = str(row.get("teachId"))
            rows.setdefault(tid, {"teachId": row.get("teachId"), "courseName": row.get("courseName"),
                                  "staffName": row.get("staffName"), "time": row.get("scheduleTime") or row.get("classTimePlace") or "",
                                  "status": row.get("status") or "已申请"})
    for row in my_courses or []:
        tid = str(row.get("teachId"))
        rows[tid] = {"teachId": row.get("teachId"), "courseName": row.get("courseName"),
                     "staffName": row.get("staffName"), "time": row.get("classTimePlace") or "",
                     "status": "已选"}
    return list(rows.values())


def merge_selected_picked(picked: list[str], courses: list) -> list[str]:
    """排课默认勾选当前已选上的教学班，同时保留用户原有的勾选。"""
    selected = [str(c.get("teachId")) for c in courses or [] if c.get("hasSelected") and c.get("teachId")]
    return list(dict.fromkeys(selected + [str(x) for x in picked or []]))


def pre_cancel_ids(target_ids: list[str], courses: list, preferred_ids: set[str]) -> list[str]:
    """抢课前要取消的已申请/已选教学班：同课程代码，或同属优选课且时间冲突。"""
    by_id = {str(c.get("teachId")): c for c in courses or []}
    target_set = {str(x) for x in target_ids}
    applied = {str(c.get("teachId")): c for c in courses or []
               if c.get("hasApplied") or c.get("hasSelected")}
    out = []
    for tid in target_set:
        t = by_id.get(tid)
        if not t:
            continue
        tcode = str(t.get("courseCode") or "")
        tslots = slots_of(t.get("classTimePlace") or t.get("scheduleTime") or "")
        for aid, a in applied.items():
            if aid == tid or aid in target_set:
                continue
            same_code = bool(tcode) and str(a.get("courseCode") or "") == tcode
            both_pref = tid in preferred_ids and aid in preferred_ids
            overlap = bool(slots_of(a.get("classTimePlace") or a.get("scheduleTime") or "") & tslots)
            if (same_code or (both_pref and overlap)) and aid not in out:
                out.append(aid)
    return out


def remaining_seats(c: dict) -> int | None:
    """返回剩余名额；fullNumber<=0 表示未公布容量，返回 None。"""
    full = c.get("fullNumber")
    try:
        full = int(full) if full is not None else 0
    except Exception:
        full = 0
    if full <= 0:
        return None
    used = max(int(c.get("studentNumber") or 0), int(c.get("applyNumber") or 0))
    return max(0, full - used)


def is_full(c: dict) -> bool:
    r = remaining_seats(c)
    return r is not None and r <= 0


def filter_courses(courses: list, preferred: list, my_courses: list) -> dict:
    """根据当前已选课表智能筛选可选课程（无冲突、未申请/未选同代码、未满）。"""
    occ = occupied_slots(preferred, my_courses)
    taken_codes = {
        str(row.get("courseCode") or "")
        for row in list(courses or []) + list(preferred or []) + list(my_courses or [])
        if (row.get("hasApplied") or row.get("hasSelected") or row.get("status") in ("已申请", "已选", "已选上"))
        and row.get("courseCode")
    }
    stats = {"total": len(courses), "already": 0, "conflict": 0, "full": 0, "eligible": 0}
    eligible, conflict_rows = [], []
    for c in courses:
        if (c.get("hasApplied") or c.get("hasSelected") or c.get("status") in ("已申请", "已选")
                or (c.get("courseCode") and str(c.get("courseCode")) in taken_codes)):
            stats["already"] += 1
            continue
        blocked = conflict_with(c.get("classTimePlace") or "", occ)
        if blocked:
            stats["conflict"] += 1
            conflict_rows.append(c)
            continue
        if is_full(c):
            stats["full"] += 1
            continue
        stats["eligible"] += 1
        eligible.append(c)
    # “智能”排序：余量从多到少、学分高优先；无容量数据的排最后。
    eligible.sort(key=lambda c: (-(remaining_seats(c) if remaining_seats(c) is not None else -1),
                                 -float(c.get("creditHour") or 0), c.get("courseName") or ""))
    return {"stats": stats, "eligible": eligible, "occupied": occupied_texts(preferred, my_courses),
            "occupiedSlotCount": len(occ)}


# ---------------------------------------------------------------------------
# 智能排课（多约束回溯）
# ---------------------------------------------------------------------------


def plan_schedule(requirements: list[str], courses: list, occupied: frozenset,
                  max_plans: int = 20, offset: int = 0,
                  force_ids: list[str] | None = None,
                  allowed_ids: list[str] | None = None) -> dict:
    """按课程代码枚举所有互不冲突的教学班组合（支持分页）。

    每套方案同一课程代码只选一个教学班。occupied 只应包含需要修课程之外的固定课表，
    这样同代码已申请/已选的教学班仍可换班重排。allowed_ids 非 None 时只考虑这些教学班
    （Web /api/plan 传入已勾选的 teachId，排课不再自动展开同代码其它教学班）。
    force_ids 用于强制放行与 occupied 冲突或已满员的指定教学班。
    先按相同时间掩码分组做 DP 计数，再按全局 offset 顺序枚举当前页，total 始终是全部方案数。
    """
    tokens = list(dict.fromkeys([str(n).strip() for n in requirements if str(n).strip()]))
    by_code: dict[str, list] = {}
    labels: dict[str, str] = {}
    for c in courses:
        code = str(c.get("courseCode") or c.get("courseName") or "").strip()
        if not code:
            continue
        by_code.setdefault(code, []).append(c)
        labels.setdefault(code, str(c.get("courseName") or code))
    codes = []
    for token in tokens:
        if token in by_code:
            codes.append(token)
        else:
            hits = [k for k, v in by_code.items()
                    if any(str(c.get("courseName") or "") == token for c in v)]
            codes.append(hits[0] if len(hits) == 1 else token)
    codes = list(dict.fromkeys(codes))
    forced = {str(x) for x in (force_ids or [])}
    allowed = None if allowed_ids is None else {str(x) for x in allowed_ids}
    limit = max(1, int(max_plans if max_plans is not None else 20))
    offset = max(0, int(offset))

    slot_bits: dict[tuple[int, int, int], int] = {}
    options_by_code: dict[str, list[dict]] = {}
    candidate_count: dict[str, int] = {}
    for code in codes:
        cands = []
        for c in by_code.get(code, []):
            tid = str(c.get("teachId") or "")
            if allowed is not None and tid not in allowed:
                continue
            is_forced = tid in forced
            if not is_forced and conflict_with(c.get("classTimePlace") or "", occupied):
                continue
            if not is_forced and is_full(c):
                continue
            cands.append(c)
        cands.sort(key=lambda c: (-(remaining_seats(c) if remaining_seats(c) is not None else -1),
                                  str(c.get("teachId") or "")))
        candidate_count[code] = len(cands)
        opts_by_key: dict[tuple[int, bool], dict] = {}
        for c in cands:
            mask = 0
            for slot in slots_of(c.get("classTimePlace") or ""):
                bit = slot_bits.get(slot)
                if bit is None:
                    bit = 1 << len(slot_bits)
                    slot_bits[slot] = bit
                mask |= bit
            is_forced = str(c.get("teachId") or "") in forced
            key = (mask, is_forced)
            if key not in opts_by_key:
                opts_by_key[key] = {"mask": mask, "forced": is_forced, "cands": []}
            opts_by_key[key]["cands"].append(c)
        options = list(opts_by_key.values())
        for opt in options:
            opt["weight"] = len(opt["cands"])
        options_by_code[code] = options

    unresolved_codes = [code for code in codes if candidate_count[code] == 0]
    order = sorted([code for code in codes if candidate_count[code] > 0],
                   key=lambda code: candidate_count[code])
    ordered_opts = [options_by_code[code] for code in order]

    @lru_cache(maxsize=None)
    def count(i: int, used: int) -> int:
        if i == len(ordered_opts):
            return 1
        total_here = 0
        for opt in ordered_opts[i]:
            if opt["forced"] or not (opt["mask"] & used):
                total_here += opt["weight"] * count(i + 1, used | opt["mask"])
        return total_here

    total = 0 if (not codes or unresolved_codes) else count(0, 0)
    chosen_sections: list[list[dict]] = []
    remaining = limit

    def walk(i: int, used: int, chosen: list[dict], skip: int) -> int:
        nonlocal remaining
        if remaining <= 0:
            return skip
        if i == len(ordered_opts):
            if skip:
                return skip - 1
            chosen_sections.append(list(chosen))
            remaining -= 1
            return 0
        for opt in ordered_opts[i]:
            if not opt["forced"] and (opt["mask"] & used):
                continue
            per_candidate = count(i + 1, used | opt["mask"])
            block = opt["weight"] * per_candidate
            if skip >= block:
                skip -= block
                continue
            for c in opt["cands"]:
                if skip >= per_candidate:
                    skip -= per_candidate
                    continue
                chosen.append(c)
                skip = walk(i + 1, used | opt["mask"], chosen, skip)
                chosen.pop()
                if remaining <= 0:
                    return skip
        return skip

    if total and offset < total:
        walk(0, 0, [], offset)

    active_index = {code: i for i, code in enumerate(codes)}
    out_solutions = []
    for n, chosen in enumerate(chosen_sections):
        chosen = sorted(chosen, key=lambda c: active_index.get(
            str(c.get("courseCode") or c.get("courseName") or "").strip(), 999))
        out_solutions.append({
            "index": offset + n + 1,
            "items": [{
                "name": c.get("courseName"), "teachId": c.get("teachId"),
                "courseCode": c.get("courseCode"),
                "teachClassName": c.get("teachClassName"), "staffName": c.get("staffName"),
                "creditHour": c.get("creditHour"), "courseType": c.get("courseType"),
                "classTimePlace": c.get("classTimePlace"), "campusName": c.get("campusName"),
                "hasApplied": bool(c.get("hasApplied")), "hasSelected": bool(c.get("hasSelected")),
                "huoshuiScore": c.get("huoshuiScore"), "huoshuiReviews": c.get("huoshuiReviews"),
                "blocks": [{"day": b["day"], "start": b["start"], "end": b["end"],
                           "room": b["room"], "weeks": b["weeks"], "text": b["text"]}
                          for b in parse_time_blocks(c.get("classTimePlace") or "")],
            } for c in chosen],
            "totalCredit": round(sum(float(c.get("creditHour") or 0) for c in chosen), 2),
        })

    returned = len(out_solutions)
    if not codes:
        message = "请先在「智能筛选」勾选需要排的课程"
    elif unresolved_codes:
        message = "有 %d 门课程没有可用的教学班：%s" % (
            len(unresolved_codes), "、".join(labels.get(code, code) for code in unresolved_codes))
    elif total:
        message = "共找到 %d 套可行排课方案（当前显示第 %d–%d 套）" % (
            total, offset + 1, offset + returned) if returned else \
            "共找到 %d 套可行排课方案，当前页超出范围" % total
    else:
        message = "未找到互不冲突的可行组合，可减少课程或放宽条件"
    return {
        "requirements": [labels.get(code, code) for code in codes],
        "requirementCodes": codes,
        "candidateCounts": {labels.get(code, code): candidate_count.get(code, 0) for code in codes},
        "candidateCodeCounts": {code: candidate_count.get(code, 0) for code in codes},
        "solutions": out_solutions,
        "unresolved": [labels.get(code, code) for code in unresolved_codes],
        "unresolvedCodes": unresolved_codes,
        "satisfied": [],
        "satisfiedCodes": [],
        "total": total,
        "offset": offset,
        "limit": limit,
        "returned": returned,
        "truncated": offset + returned < total,
        "timedOut": False,
        "nodes": count.cache_info().currsize,
        "message": message,
    }


# ---------------------------------------------------------------------------
# 抢课结果分类 + 多线程抢课引擎
# ---------------------------------------------------------------------------


def get_selection_payload(resp: dict) -> dict:
    """仿前端 getSelectionResultPayload：取 needConfirm 所在的 data 对象。"""
    if not isinstance(resp, dict):
        return {}
    d = resp.get("data")
    if isinstance(d, dict) and d.get("needConfirm"):
        return d
    if isinstance(d, dict) and isinstance(d.get("data"), dict) and d["data"].get("needConfirm"):
        return d["data"]
    return d if isinstance(d, dict) else {}


def classify_result(resp: dict) -> tuple[str, str]:
    """把选课接口返回分成 success / need_confirm / duplicate / rate_limit / error。"""
    if not isinstance(resp, dict):
        return "error", str(resp)[:300]
    if "__exception__" in resp:
        return "error", "请求异常: " + str(resp["__exception__"])[:200]
    payload = get_selection_payload(resp)
    need = bool(payload.get("needConfirm") or resp.get("needConfirm")
                or resp.get("errorCode") == "TIME_CONFLICT_CONFIRM")
    msg = str(resp.get("message") or resp.get("msg") or "")
    if need:
        return "need_confirm", str(payload.get("conflictMessage") or msg or "选课时间冲突")
    if is_rate_limited(resp):
        return "rate_limit", msg
    if resp.get("success") is True or resp.get("status") is True:
        return "success", msg or "选课申请提交成功"
    if "已申请" in msg or "已选" in msg or "重复" in msg:
        return "duplicate", msg
    if "失败" in msg or "错误" in msg:
        return "error", msg
    if str(resp.get("code", "")).strip() in ("00000", "0", "200"):
        return "success", msg or "选课申请提交成功"
    if not msg:
        msg = str(resp.get("errorCode") or resp.get("code") or "未知错误")
    return "error", msg


class GrabEngine:
    """多线程队列抢课引擎。

    - 多线程：N 个 worker 各自独立循环发送请求（线程数可配置）
    - 访问延迟：每个 worker 每次请求后随机 sleep [delay_min_ms, delay_max_ms]
    - 成功即把该教学班标为成功；全部成功则自动停止
    """

    def __init__(self, on_success: Callable[[str], None] | None = None):
        self._lock = threading.RLock()
        self.on_success = on_success
        self.running = False
        self.stop_event = threading.Event()
        self.workers: list[threading.Thread] = []
        self.active: list[str] = []
        self.records: dict[str, dict] = {}
        self._notified: set[str] = set()
        self.logs: deque = deque(maxlen=2000)
        self.log_seq = 0
        self.cursor = 0
        self._alive = 0
        self.started_at = 0.0
        self.ended_at = 0.0
        self.stop_reason = ""
        self.config = {}

    def start(self, items: list[dict], send: Callable[[str, bool], dict], threads: int = 8,
              delay_min_ms: int = 100, delay_max_ms: int = 300,
              ignore_time_conflict: bool = False, duration_sec: float = 0,
              stop_on_all_success: bool = True):
        with self._lock:
            if self.running:
                raise RuntimeError("抢课任务已经在运行，请先停止")
            self.active = [it["teachId"] for it in items if it.get("teachId")]
            if not self.active:
                raise RuntimeError("抢课队列为空，先把要抢的课加入队列")
            self.records = {it["teachId"]: {
                "teachId": it["teachId"], "courseName": it.get("courseName") or "",
                "attempts": 0, "success": False, "state": "pending", "message": "",
                "lastAt": 0.0,
            } for it in items}
            self._notified.clear()
            self.logs.clear()
            self.log_seq = 0
            self.cursor = 0
            self.started_at = time.time()
            self.ended_at = 0.0
            self.stop_reason = ""
            self.stop_event.clear()
            n = max(1, min(64, int(threads or 1)))
            self.config = {"threads": n, "delayMinMs": int(delay_min_ms), "delayMaxMs": int(delay_max_ms),
                           "ignoreTimeConflict": bool(ignore_time_conflict),
                           "durationSec": float(duration_sec or 0),
                           "stopOnAllSuccess": bool(stop_on_all_success)}
            self._alive = n
            self.running = True
            for i in range(n):
                th = threading.Thread(target=self._worker, args=(i, send, n, int(delay_min_ms),
                                                                 int(delay_max_ms), bool(ignore_time_conflict),
                                                                 float(duration_sec or 0), bool(stop_on_all_success)),
                                      daemon=True, name=f"grab-{i + 1}")
                self.workers = [w for w in self.workers if w.is_alive()] + [th]
                th.start()

    def stop(self, reason: str = "user"):
        with self._lock:
            if not self.stop_reason:
                self.stop_reason = reason
        self.stop_event.set()

    def _log(self, thread_name: str, teach_id: str, kind: str, message: str, ms: float):
        with self._lock:
            self.log_seq += 1
            self.logs.append({
                "seq": self.log_seq, "time": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                "thread": thread_name, "teachId": teach_id,
                "courseName": self.records.get(teach_id, {}).get("courseName", ""),
                "kind": kind, "ok": kind == "success", "message": message,
                "ms": round(ms, 1),
            })

    def _worker(self, idx: int, send, nthreads: int, dmin: int, dmax: int,
                ignore: bool, duration: float, stop_all: bool):
        name = f"grab-{idx + 1}"
        try:
            while True:
                with self._lock:
                    if self.stop_event.is_set():
                        break
                    if duration > 0 and time.time() - self.started_at >= duration:
                        self.stop_reason = self.stop_reason or "duration"
                        self.stop_event.set()
                        break
                    pending = [t for t in self.active if not self.records[t]["success"]
                               and self.records[t]["state"] != "need_confirm"]
                    if not pending:
                        if stop_all:
                            self.stop_reason = self.stop_reason or "all_success"
                            self.stop_event.set()
                        break
                    tid = pending[self.cursor % len(pending)]
                    self.cursor += 1
                    rec = self.records[tid]
                    rec["attempts"] += 1
                    rec["state"] = "running"
                t0 = time.perf_counter()
                try:
                    resp = send(tid, ignore)
                except Exception as exc:  # noqa: BLE001
                    resp = {"__exception__": str(exc)}
                ms = (time.perf_counter() - t0) * 1000
                kind, message = classify_result(resp if isinstance(resp, dict) else {"message": str(resp)})
                with self._lock:
                    rec = self.records[tid]
                    rec["message"] = message[:300]
                    rec["lastAt"] = time.time()
                    if kind == "success":
                        rec["success"] = True
                        rec["state"] = "success"
                    elif kind == "need_confirm":
                        rec["state"] = "need_confirm"
                    else:
                        rec["state"] = "pending"
                    self._log(name, tid, kind, message[:200], ms)
                    notify = bool(rec["success"] and self.on_success and tid not in self._notified)
                    if notify:
                        self._notified.add(tid)
                if notify:
                    try:
                        self.on_success(tid)
                    except Exception:
                        pass
                # 访问延迟：每个线程自己在每次请求后随机等待
                if dmax > 0:
                    delay = random.uniform(min(dmin, dmax), max(dmin, dmax)) / 1000.0
                    self.stop_event.wait(delay)
                elif dmin > 0:
                    self.stop_event.wait(dmin / 1000.0)
                if kind == "rate_limit":
                    self.stop_event.wait(1.0)
                if stop_all and kind == "success":
                    with self._lock:
                        if all(self.records[t]["success"] for t in self.active):
                            self.stop_reason = self.stop_reason or "all_success"
                            self.stop_event.set()
        finally:
            with self._lock:
                self._alive -= 1
                if self._alive <= 0:
                    self.running = False
                    self.ended_at = time.time()

    def status(self) -> dict:
        with self._lock:
            attempts = sum(r["attempts"] for r in self.records.values())
            succ = sum(1 for r in self.records.values() if r["success"])
            elapsed = (self.ended_at or time.time()) - self.started_at if self.started_at else 0
            recs = [dict(r) for r in self.records.values()]
            return {
                "running": self.running,
                "startedAt": self.started_at,
                "elapsed": round(elapsed, 1),
                "config": dict(self.config),
                "stats": {"attempts": attempts, "success": succ,
                          "errors": attempts - succ,
                          "rate": round(attempts / elapsed, 1) if elapsed > 0 else 0},
                "records": recs,
                "logs": list(self.logs)[-300:],
                "logSeq": self.log_seq,
                "stopReason": self.stop_reason,
            }


# ---------------------------------------------------------------------------
# 活水（api.huoshui.org）老师评分
# ---------------------------------------------------------------------------


def fetch_huoshui_teachers() -> dict:
    """拉取活水全部课程-老师评价并按老师汇总成加权评分（只保留有评价的老师）。"""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json",
               "Origin": "https://app.huoshui.org", "Referer": "https://app.huoshui.org/"}

    def page(cursor):
        params = {"limit": "1000", "sort": "asc"}
        if cursor:
            params.update(cursor)
        url = HUOSHUI_BASE_URL + "/courses/course-prof-stats?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.loads(resp.read().decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            raise ApiError("活水接口请求失败：" + str(exc)) from exc
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list):
            raise ApiError("活水接口返回格式异常：" + str(payload)[:200])
        return data

    rows, cursor, pages = [], None, 0
    while pages < 40:
        data = page(cursor)
        pages += 1
        if not data:
            break
        rows.extend(data)
        last = data[-1]
        nxt = {"updatedAt": last.get("updatedAt"), "courseId": str(last.get("courseId")),
               "profId": str(last.get("profId"))}
        if nxt == cursor:
            break
        cursor = nxt
        if len(data) < 1000:
            break
    if not rows:
        raise ApiError("活水接口返回空数据")

    profs = {}
    for row in rows:
        p = row.get("prof") or {}
        pid = str(row.get("profId") or p.get("id") or "")
        name = str(p.get("name") or "").strip()
        if not pid or not name:
            continue
        cur = profs.setdefault(pid, {"name": name, "reviews": 0, "weighted": 0.0})
        cnt = int(row.get("reviewCount") or 0)
        cur["reviews"] += cnt
        if cnt and row.get("rateOverall") is not None:
            cur["weighted"] += float(row.get("rateOverall")) * cnt
        dept = (p.get("dept") or {}).get("name") or ""
        if dept:
            cur["dept"] = dept

    by_name = {}
    for pid, p in profs.items():
        if p["reviews"] <= 0:
            continue
        item = {"profId": pid, "score": round(p["weighted"] / p["reviews"], 2),
                "reviews": p["reviews"]}
        if p.get("dept"):
            item["dept"] = p["dept"]
        old = by_name.get(p["name"])
        if old is None or item["reviews"] > old["reviews"]:
            by_name[p["name"]] = item
    return {"fetchedAt": now_str(), "source": HUOSHUI_BASE_URL + "/courses/course-prof-stats",
            "totalRows": len(rows), "ratedProfCount": sum(1 for p in profs.values() if p["reviews"] > 0),
            "teacherCount": len(by_name), "teachers": by_name}


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------


def json_load(path: str, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def json_dump(path: str, obj) -> None:
    tmp = f"{path}.{threading.get_ident()}.{time.time_ns()}.tmp"
    with _JSON_LOCK:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
