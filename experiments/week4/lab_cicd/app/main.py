"""4강 실습 05 · Task API (프로젝트 관리 서비스의 Task 일부: 목록 · 생성 · 완료)

3강 실습 06 프로젝트 관리 서비스(API_SPEC.md)의 Task API 중 3개만 떼어 낸 작은 서버.
CI/CD 실습용이라 DB 없이 메모리에 저장한다 (서버를 다시 켜면 처음 상태).

  GET   /api/health        상태 확인 (배포 후 헬스 체크용)
  GET   /api/tasks         Task 목록 (?status=todo 로 거르기)
  POST  /api/tasks         Task 등록 → 201
  PATCH /api/tasks/{id}    Task 수정 · 상태 변경 (status=done 이면 progress=1)

실행:  uvicorn app.main:app --reload   →  http://localhost:8000/docs
"""
import os
import time
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

# 상태 값은 3강 실습 06 API_SPEC.md 와 같다: 대기 · 진행 · 검토 · 완료
Status = Literal["todo", "doing", "review", "done"]

APP_VERSION = os.getenv("APP_VERSION", "dev")  # 배포 때 커밋 해시를 넣어 어떤 버전인지 확인

app = FastAPI(title="Task API · 4강 실습 05", version=APP_VERSION)


class TaskCreate(BaseModel):
    """POST /api/tasks 요청 본문"""
    projectId: str = "p1"
    title: str = Field(min_length=1, max_length=50)  # 필수 · 빈 문자열 불가 · 50자까지 (실패 실습 뒤 고침)
    description: str = ""
    assignee: Optional[str] = None


class TaskUpdate(BaseModel):
    """PATCH /api/tasks/{id} 요청 본문 · 보낸 값만 바꾼다"""
    title: Optional[str] = None
    status: Optional[Status] = None
    assignee: Optional[str] = None


class Task(BaseModel):
    id: str
    projectId: str
    title: str
    description: str = ""
    status: Status = "todo"
    assignee: Optional[str] = None
    progress: float = 0
    createdAt: int


# 메모리 저장소 · 테스트에서는 reset_db() 로 초기화
DB: dict[str, Task] = {}
_seq = 0


def reset_db() -> None:
    """저장소를 시드 데이터 2건으로 되돌린다"""
    global _seq
    DB.clear()
    _seq = 0
    for title in ["요구사항 정리", "API 설계"]:
        _add(TaskCreate(title=title))


def _add(body: TaskCreate) -> Task:
    global _seq
    _seq += 1
    task = Task(id=f"t{_seq}", createdAt=int(time.time() * 1000), **body.model_dump())
    DB[task.id] = task
    return task


reset_db()


@app.get("/api/health")
def health():
    return {"ok": True, "version": APP_VERSION}


@app.get("/api/tasks", response_model=list[Task])
def list_tasks(status: Optional[Status] = Query(default=None)):
    tasks = list(DB.values())
    if status:
        tasks = [t for t in tasks if t.status == status]
    return tasks


@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(body: TaskCreate):
    return _add(body)


@app.patch("/api/tasks/{task_id}", response_model=Task)
def update_task(task_id: str, body: TaskUpdate):
    task = DB.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="존재하지 않는 Task")
    changes = body.model_dump(exclude_none=True)
    task = task.model_copy(update=changes)
    # 완료로 바꾸면 진행률 1 · 다시 열면 0 (3강 실습 06 규칙과 같음)
    if "status" in changes:
        task.progress = 1 if task.status == "done" else 0
    DB[task_id] = task
    return task
