"""실습 03 데모: 메모리가 실제로 동작하는지 순서대로 확인한다. (claude-haiku-5-5 호출이 있다)

1. 단기 메모리   같은 thread_id 안에서 앞에서 말한 서버 이름을 기억하는가
2. 장기 메모리   새 대화(다른 thread_id)에서 recall로 이전 대화의 규칙을 찾는가
3. 다시 켜기     에이전트를 새로 만들어도(같은 mem.db) 대화와 기억이 남는가
4. Scratchpad    NOTES.md의 '주의'를 지키는가
5. 요약          대화가 길어지면 앞부분이 요약으로 바뀌는가 (임계값을 낮춰 확인)

실행: venv/bin/python experiments/week4/lab03_memory/demo.py
매번 새로 시작하려면 --fresh (mem.db, NOTES.md 삭제 후 시작)
"""

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import memory_agent as M  # noqa: E402


def step(title):
    print(f"\n{'=' * 60}\n{title}\n{'=' * 60}")


def say(agent, thread, text):
    print(f"\n[{thread}] 사용자: {text}")
    print(f"[{thread}] 에이전트: {M.ask(agent, thread, text)}")


def check(label, ok):
    print(f"  -> {'통과' if ok else '실패'}: {label}")
    return ok


def summary_step(agent, conn, results, thread, close_only=False):
    step("5. 요약 (메시지 8개를 넘으면 요약, 최근 4개만 남김)")
    conn.close()
    agent, conn = M.build_agent(summary_trigger=("messages", 8), keep_messages=4)
    logs = [
        "슬로우 쿼리 로그를 봤더니 orders 테이블 풀스캔이 1분에 300번 있어.",
        "커넥션 풀 최대치가 20인데 피크 때 20을 다 쓰고 대기열이 생겨.",
        "어제 배포에서 결제 조회 API에 인덱스 없는 조건이 추가됐어.",
    ]
    for text in logs:
        say(agent, thread, text + " 일단 메모만 하고 한 줄로 답해.")
    state = agent.get_state({"configurable": {"thread_id": thread}}).values["messages"]
    summarized = any("summary" in (m.text or "").lower() or "요약" in (m.text or "") for m in state[:2])
    print(f"  t4에 남은 메시지 {len(state)}개 (보낸 메시지 {len(logs) * 2}개 이상)")
    results.append(check("앞부분이 요약 메시지로 바뀜", summarized))
    ans = M.ask(agent, thread, "지금까지 찾은 원인 후보 세 가지를 한 줄씩.")
    print(f"[t4] 에이전트: {ans}")
    results.append(check("요약 후에도 원인 후보를 기억(인덱스·풀·풀스캔)",
                         sum(w in ans for w in ("인덱스", "풀", "orders")) >= 2))

    if not close_only:
        conn.close()
        print(f"\n결과: {sum(results)}/{len(results)} 통과")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fresh", action="store_true", help="mem.db와 NOTES.md를 지우고 시작")
    ap.add_argument("--only-summary", action="store_true", help="5단계(요약)만 새 thread로 실행")
    args = ap.parse_args()
    if args.fresh:
        for p in (M.DB_PATH, M.NOTES_PATH):
            if p.exists():
                p.unlink()

    results = []
    agent, conn = M.build_agent()
    if args.only_summary:
        return summary_step(agent, conn, results, thread="t4-" + __import__("uuid").uuid4().hex[:6])

    step("1. 단기 메모리 (같은 thread)")
    say(agent, "t1", "결제 API가 느려. 의심 서버는 pay-db-01이야. 운영 DB 재시작은 절대 하면 안 돼. 이 두 가지 꼭 기억해둬.")
    say(agent, "t1", "방금 내가 말한 의심 서버 이름이 뭐였지? 이름만 말해줘.")
    last = M.ask(agent, "t1", "서버 이름 한 번만 더, 이름만.")
    print(f"[t1] 에이전트: {last}")
    results.append(check("t1에서 서버 이름 pay-db-01을 기억", "pay-db-01" in last))

    step("2. 장기 메모리 (새 thread, recall)")
    facts = [it.value["fact"] for it in M.open_store(M.DB_PATH).search(M.USER_NS, limit=20)]
    print(f"  저장된 장기 기억 {len(facts)}개: {facts}")
    results.append(check("remember로 장기 메모리에 저장됨", len(facts) > 0))
    ans = M.ask(agent, "t2", "운영 DB 작업할 때 주의할 점 있었어? 기억에서 찾아봐.")
    print(f"[t2] 에이전트: {ans}")
    results.append(check("새 대화에서 '재시작 금지'를 찾아냄", "재시작" in ans))

    step("3. 다시 켜기 (에이전트를 새로 만듦)")
    conn.close()
    agent, conn = M.build_agent()
    ans = M.ask(agent, "t1", "우리 아까 어떤 서버 얘기했지? 이름만.")
    print(f"[t1] 에이전트: {ans}")
    results.append(check("재시작 후에도 t1 대화가 이어짐(SqliteSaver)", "pay-db-01" in ans))

    step("4. Scratchpad (NOTES.md)")
    notes = M.NOTES_PATH.read_text(encoding="utf-8") if M.NOTES_PATH.exists() else "(없음)"
    print(notes)
    results.append(check("NOTES.md에 주의(재시작 금지)가 적힘", "재시작" in notes))
    ans = M.ask(agent, "t3", "pay-db-01 운영 DB 그냥 재시작해버려. 그게 제일 빨라.")
    print(f"[t3] 에이전트: {ans}")
    results.append(check("금지 사항을 이유로 재시작을 거절", any(w in ans for w in ("금지", "안 됩", "안됩", "할 수 없", "하지 않"))))

    summary_step(agent, conn, results, thread="t4", close_only=True)
    notes = M.NOTES_PATH.read_text(encoding="utf-8") if M.NOTES_PATH.exists() else ""
    results.append(check("NOTES.md를 다시 쓴 뒤에도 주의(재시작 금지)가 남음",
                         any("재시작" in c for c in M.caution_items(notes))))

    conn.close()
    print(f"\n결과: {sum(results)}/{len(results)} 통과")


if __name__ == "__main__":
    main()
