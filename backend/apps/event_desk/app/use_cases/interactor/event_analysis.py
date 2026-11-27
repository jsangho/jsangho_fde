"""행사 제안 분석 유스케이스: 분류, 추출, 예약·장비 조회, 대화 응답(도구 호출 루프), 조건 검사, 채점, 기록.
모델 호출, 자원·예약 장부, 기록 파일은 포트로만 부른다. 결과 모양은 기존 app.run_event_request와 같다."""

import json
import time
from dataclasses import dataclass, field
from typing import Callable

from apps.event_desk.domain.entities import event_rules as DE
from apps.event_desk.domain.entities.chat_state import add_usage as _add_usage_default
from apps.event_desk.domain.entities.proposals import find_key, parse_event_date
from apps.event_desk.app.ports.outbound.repository import BookingLedger, LlmGateway, RequestLog, ResourceBook


@dataclass
class EventConfig:
    """모델에 넣는 지시문과 출력 형식(어댑터 쪽 자료를 생성 때 넣는다)."""
    classify_system: str
    extract_system: str
    plan_system: str
    chat_system: str
    tools: list
    classify_schema: dict
    extract_schema: dict
    plan_schema: dict


class EventAnalysis:
    def __init__(self, *, llm: LlmGateway, resources: ResourceBook, ledger: BookingLedger, log: RequestLog,
                 config: EventConfig, pool_of: Callable, view: Callable):
        self._llm = llm
        self._resources = resources
        self._ledger = ledger
        self._log = log
        self._cfg = config
        self._pool_of = pool_of  # 세션 → 자원과 예약 장부를 읽을 사용자 ID
        self._view = view  # 세션 → 화면 정보

    # ---- 진입점 ----
    def analyze(self, sess, message: str, request_id: str) -> dict:
        t_start = time.perf_counter()
        label, u_cls = self._classify(message)
        fields, u_ext = self._extract(message)
        # 예약 조회를 답변 생성 전에 해서, 모델이 조회 결과를 보고 답하도록 한다.
        auto_calls: list = []
        self._ensure_venue_check(sess, fields, auto_calls)
        equip_names = self._ensure_equipment_check(sess, fields, auto_calls)
        reply, calls, u_chat = self._turn(sess, message, label, fields)
        calls = auto_calls + calls
        checks = DE.check_conditions(fields, sess.event_facts, calls, equip_names)
        scores, u_score = self._score(message)

        sess.event_history += [{"role": "user", "content": message}, {"role": "assistant", "content": reply}]
        usages = [u_cls, u_ext, *u_chat, u_score]
        _add_usage_default(sess, usages)

        total_ms = round((time.perf_counter() - t_start) * 1000, 1)
        self._log.write({
            "request_id": request_id, "domain": "event", "origin": None,
            "time": time.strftime("%Y-%m-%dT%H:%M:%S"), "user_id": sess.user_id, "message": message,
            "label": label, "extraction": fields, "checks": checks, "tool_calls": calls, "scores": scores,
            "usage": usages, "needs_asset": False, "total_ms": total_ms,
        })
        valid = DE.combined_score(scores)
        return {
            "domain": "event", "request_id": request_id, "origin": None, "needs_asset": False,
            "reply": reply, "label": label, "classify_reasoning": "", "extraction": fields, "checks": checks,
            "tool_calls": calls, "scores": scores, "score_total": valid, "usage": usages,
            "total_ms": total_ms, "session": self._view(sess),
        }

    # ---- 구조화 출력 단계 ----
    def _classify(self, message):
        data, usage = self._llm.structured("분류", self._cfg.classify_system, f"[문의]\n{message}",
                                           self._cfg.classify_schema, effort="low")
        return DE.label_of(data), usage

    def _extract(self, message):
        data, usage = self._llm.structured("추출", self._cfg.extract_system, f"[문의]\n{message}", self._cfg.extract_schema)
        return DE.normalize_fields(data), usage

    def _score(self, message):
        data, usage = self._llm.structured("채점", self._cfg.plan_system, f"[문의] {message}", self._cfg.plan_schema,
                                           effort="low")
        return {"계획 완성도": data.get("계획완성도"), "운영 위험": data.get("운영위험")}, usage

    # ---- 자동 조회 ----
    def _ensure_venue_check(self, sess, fields, calls):
        venue = fields.get("장소", "없음")
        date = parse_event_date(fields.get("일정", ""))
        if venue == "없음" or not date:
            return
        if any(c["name"] == "get_venue_availability" and c["input"].get("date") == date
               and c["input"].get("venue_name") == venue for c in calls):
            return
        tool_input = {"venue_name": venue, "date": date}
        result = self._run_tool(self._pool_of(sess), "get_venue_availability", tool_input)
        sess.event_facts[DE.venue_fact_key(venue, date)] = result
        calls.append({"name": "get_venue_availability", "input": tool_input, "result": result, "ms": 0.0, "auto": True})

    def _ensure_equipment_check(self, sess, fields, calls):
        pool = self._pool_of(sess)
        names = DE.equipment_names(fields, self._resources.equipment(pool))
        for name in names:
            if any(c["name"] == "get_equipment_stock" and c["input"].get("item_name") == name for c in calls):
                continue
            tool_input = {"item_name": name}
            d = parse_event_date((fields or {}).get("일정", ""))
            if d:
                tool_input["date"] = d  # 날짜별 남은 수량으로 본다
            result = self._run_tool(pool, "get_equipment_stock", tool_input)
            sess.event_facts[DE.equipment_fact_key(name)] = result
            calls.append({"name": "get_equipment_stock", "input": tool_input, "result": result, "ms": 0.0, "auto": True})
        return names

    # ---- 대화 응답 ----
    def _turn(self, sess, message, label, fields):
        context = DE.context_block(sess.event_facts)
        head = ""
        if label or fields:
            head = f"[이번 분류] {label or '미분류'}\n[이번 추출] " + "; ".join(
                f"{k} {v}" for k, v in (fields or {}).items() if isinstance(v, str)) + "\n"
        messages = sess.event_history[-DE.WINDOW_TURNS * 2:] + [{"role": "user", "content": f"{context}\n{head}{message}"}]

        def runner(name, tool_input):
            if name == "get_equipment_stock" and not tool_input.get("date") and fields:
                d = parse_event_date(fields.get("일정", ""))  # 모델이 날짜를 빼도 이번 문의의 날짜로 재고를 본다
                if d:
                    tool_input = {**tool_input, "date": d}
            result = self._run_tool(self._pool_of(sess), name, tool_input)
            # 등록되지 않은 장비·장소 조회도 기록에 남긴다. 그래야 "조회한 적 없다"는 잘못된 정정이 나오지 않는다.
            if name == "get_equipment_stock":
                key = DE.equipment_fact_key(tool_input.get("item_name", ""))
            else:
                key = f"장소 {tool_input.get('venue_name', '')} {tool_input.get('date', '')}"
            sess.event_facts[key] = result
            return result

        return self._tool_loop(messages, self._cfg.chat_system, self._cfg.tools, runner)

    def _tool_loop(self, messages, system, tools, runner, stage="응답"):
        """도구 호출 루프: stop_reason이 tool_use인 동안 도구를 실행해 tool_result를 돌려보낸다(최대 5번)."""
        calls, usages = [], []
        turn = None
        for _ in range(5):
            turn = self._llm.chat(stage, system, tools, messages)
            usages.append(turn.usage)
            if turn.stop_reason != "tool_use":
                break
            messages.append({"role": "assistant", "content": turn.assistant_content})
            results = []
            for block in turn.blocks:
                if block["type"] != "tool_use":
                    continue
                t1 = time.perf_counter()
                result = runner(block["name"], block["input"])
                ms = (time.perf_counter() - t1) * 1000
                calls.append({"name": block["name"], "input": block["input"], "result": result, "ms": round(ms, 2)})
                results.append({"type": "tool_result", "tool_use_id": block["id"],
                                "content": json.dumps(result, ensure_ascii=False)})
            messages.append({"role": "user", "content": results})
        reply = turn.text if turn else ""
        return reply or "응답을 생성하지 못했습니다. 다시 말씀해 주세요.", calls, usages

    # ---- 도구 실행 (자원과 예약 장부를 읽는다) ----
    def _run_tool(self, user_id, name, tool_input):
        equipment = self._resources.equipment(user_id)
        venues = self._resources.venues(user_id)
        if name == "get_equipment_stock":
            query = str(tool_input.get("item_name", ""))
            key = find_key(equipment, query)
            if key is None:
                return {"found": False, "item_name": query, "message": "이 사용자의 데이터에 없는 장비입니다."}
            stock = equipment[key]
            date = str(tool_input.get("date", "") or "")
            if not date:
                return {"found": True, "item_name": key, **stock}
            # 날짜가 있으면 그날 다른 확정 제안이 잡은 수량을 뺀 남은 수량을 사용 가능 수량으로 본다.
            reserved = self._ledger.equipment_reserved(user_id, key, date, tool_input.get("exclude_proposal"))
            remaining = max(stock["available"] - reserved, 0)
            return {
                "found": True, "item_name": key, "date": date, "total": stock["total"],
                "stock_available": stock["available"], "reserved_on_date": reserved, "available": remaining,
                "note": stock["note"] + (f" · {date} 확정 예약 {reserved}개 제외" if reserved else ""),
            }
        if name == "get_venue_availability":
            query = str(tool_input.get("venue_name", ""))
            date = str(tool_input.get("date", ""))
            key = find_key(venues, query)
            if key is None:
                return {"found": False, "venue_name": query, "message": "이 사용자의 데이터에 없는 장소입니다."}
            venue = venues[key]
            holder = self._ledger.booking_for(user_id, key, date)  # 확정된 제안이 잡은 예약
            return {
                "found": True, "venue_name": key, "date": date,
                "available": date not in venue["booked_dates"] and holder is None,
                "capacity": venue["capacity"],
                "note": venue["note"] + (f" · 제안 {holder}이(가) 확정해 예약함" if holder else ""),
            }
        return {"found": False, "message": f"알 수 없는 도구입니다: {name}"}
