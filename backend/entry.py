"""SERVICE 환경변수에 적힌 API 만 켜서 실행한다. 여러 개는 쉼표로 묶는다(같은 코드 폴더끼리만).

  python entry.py          서버 실행
  python entry.py health   컨테이너 상태 확인용
"""
import os
import sys
import urllib.request

from services import NEEDS_TOKEN_TABLE, PORTS, SERVICES

names = [n.strip() for n in os.environ.get("SERVICE", "").split(",") if n.strip()]
unknown = [n for n in names if n not in SERVICES]
if not names or unknown:
    sys.exit(f"SERVICE 값을 확인하세요: {unknown or '비어 있음'}")
folders = {SERVICES[n][0] for n in names}
if len(folders) != 1:
    sys.exit("team-api 와 city-api 의 API 는 한 컨테이너에 섞을 수 없습니다.")
folder = folders.pop()
port = PORTS[folder]


def build_app():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), folder))
    import main

    if folder == "team-api":
        from clickstream import router as clickstream
        from routers import analytics, attractions, auth, places, users
        modules = (clickstream, places, attractions, analytics, auth, users)
        candidates = [r for m in modules for r in m.router.routes]
    else:
        candidates = list(main.app.router.routes)
        if not NEEDS_TOKEN_TABLE.intersection(names):
            main.app.router.on_startup.clear()

    selected = []
    for name in names:
        _, method, path = SERVICES[name]
        found = [r for r in candidates
                 if getattr(r, "path", None) == path and method in getattr(r, "methods", set())]
        if len(found) != 1:
            sys.exit(f"{name}: {method} {path} 를 코드에서 찾지 못했습니다.")
        selected += found

    main.app.router.routes[:] = selected
    main.app.add_api_route("/api/health", lambda: {"status": "ok", "service": ",".join(names)}, methods=["GET"])
    return main.app


if __name__ == "__main__":
    if sys.argv[1:] == ["health"]:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=3)
    else:
        import uvicorn
        uvicorn.run(build_app(), host="0.0.0.0", port=port)
