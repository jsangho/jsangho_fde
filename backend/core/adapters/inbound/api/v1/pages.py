"""화면 파일을 내주는 라우트. 화면은 frontend/out/(Next.js 정적 내보내기 결과)에 있고, 이 라우터는 파일을 돌려줄 뿐이다.

- `/event/analysis` → `out/event/analysis/index.html` (내보내기는 경로마다 index.html을 만든다)
- `/my/...` 아래는 모두 손님 화면(`out/my/index.html`)을 준다. 손님 화면이 주소를 보고 할 일을 정한다.
- `/api/...`는 이 라우터가 받지 않는다. API 라우트가 먼저 등록되어 있어야 한다.
"""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse


def build_pages_router(*, out: Path) -> APIRouter:
    router = APIRouter()
    out_root = out.resolve()

    def resolve(rel: str) -> Path | None:
        rel = rel.strip("/")
        candidates = ["index.html"] if not rel else [rel, f"{rel}/index.html", f"{rel}.html"]
        for c in candidates:
            p = (out_root / c).resolve()
            try:
                p.relative_to(out_root)  # 폴더 밖으로 나가는 경로는 거절한다
            except ValueError:
                return None
            if p.is_file():
                return p
        return None

    def not_built():
        return HTMLResponse("화면이 아직 만들어지지 않았습니다. frontend에서 npm run build를 실행하세요.", status_code=503)

    @router.get("/event/calendar")
    def calendar_redirect():
        return RedirectResponse("/event/schedule/?view=calendar")

    @router.get("/event/venues")
    def venues_redirect():
        return RedirectResponse("/event/schedule/?view=venues")

    @router.get("/{rest:path}", include_in_schema=False)
    def screen(rest: str):
        if rest == "api" or rest.startswith("api/"):
            return HTMLResponse("Not Found", status_code=404)
        if not out_root.is_dir():
            return not_built()
        found = resolve(rest)
        if found is None and (rest == "my" or rest.startswith("my/")):
            found = resolve("my")  # 손님 화면의 하위 주소는 모두 같은 화면으로 연다
        if found is None:
            not_found = out_root / "404.html"
            if not_found.is_file():
                return FileResponse(not_found, status_code=404)
            return HTMLResponse("Not Found", status_code=404)
        return FileResponse(found)

    return router
