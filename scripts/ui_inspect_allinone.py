"""All-in-one UI 巡检：在同一进程内启动服务→等待就绪→跑浏览器巡检→清理。

用法：
    python scripts/ui_inspect_allinone.py [student|teacher|admin|all]

每次工具调用是独立会话，后台服务会被清理；本脚本把服务生命周期与巡检
绑定在同一进程内，确保巡检时服务存活，结束后自动 terminate。
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
LOG = ROOT / "logs" / "ui-inspect"
LOG.mkdir(parents=True, exist_ok=True)

RUNTIME_DB = ROOT / "artifacts" / "local-start-20261019" / "runtime.sqlite"

SERVICES = [
    ("user", 8001, "services.user_service.app.main:app"),
    ("agent", 8002, "services.agent_service.app.main:app"),
    ("resource", 8003, "services.resource_service.app.main:app"),
    ("evaluation", 8004, "services.evaluation_service.app.main:app"),
    ("teacher", 8005, "services.teacher_service.app.main:app"),
    ("system", 8006, "services.system_service.app.main:app"),
    ("qa-compat", 8007, "services.agent_service.app.main:app"),
]


def build_env() -> dict[str, str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = "sqlite+pysqlite:///" + str(RUNTIME_DB).replace("\\", "/")
    env["ASSISTANT_TASK_EXECUTION_MODE"] = "worker"
    env["LLM_PREWARM_ENABLED"] = "false"
    env["GRAPH_LLM_ENRICH_ENABLED"] = "false"
    # 折叠大小写重复的代理变量，避免 .NET/httpx 冲突；loopback 直连
    for key in ("http_proxy", "https_proxy", "no_proxy"):
        env.pop(key, None)
    env["NO_PROXY"] = "127.0.0.1,localhost,::1"
    # 透传巡检诊断开关（不影响服务）
    for key in ("ONLY_ROUTE", "DWELL_MS"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def port_open(port: int) -> bool:
    s = socket.socket()
    s.settimeout(0.3)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def http_ok(port: int, path: str = "/health") -> bool:
    """真实就绪检查：端口监听 + HTTP 200（应用 lifespan 完成）。"""
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def wait_port(port: int, timeout: int = 90, health: bool = True) -> bool:
    deadline = time.time() + timeout
    check = (lambda: http_ok(port)) if health else (lambda: port_open(port))
    while time.time() < deadline:
        if check():
            # 额外稳定等待，避免 lifespan 中 DB 初始化竞态
            time.sleep(1)
            if check():
                return True
        time.sleep(1)
    return False


def main() -> int:
    role = sys.argv[1] if len(sys.argv) > 1 else "all"
    env = build_env()
    procs: list[subprocess.Popen] = []

    # 只启动未监听的服务
    for name, port, app in SERVICES:
        if port_open(port):
            print(f"reuse  {name} on {port}")
            continue
        out = open(LOG / f"{name}.out.log", "w", encoding="utf-8")
        err = open(LOG / f"{name}.err.log", "w", encoding="utf-8")
        p = subprocess.Popen(
            [PY, "-m", "uvicorn", app, "--host", "127.0.0.1", "--port", str(port)],
            cwd=ROOT, env=env, stdout=out, stderr=err,
        )
        procs.append(p)
        print(f"start  {name} on {port} (pid {p.pid})")

    if not port_open(5175):
        out = open(LOG / "web.out.log", "w", encoding="utf-8")
        err = open(LOG / "web.err.log", "w", encoding="utf-8")
        # 直接启动 Vite 的 node 入口，不用 npm.cmd + shell=True：
        # 后者退出后 Vite 孙进程会变孤儿残留占用 5175，terminate() 杀不到。
        vite = ROOT / "web-app" / "node_modules" / "vite" / "bin" / "vite.js"
        p = subprocess.Popen(
            ["node", str(vite)], cwd=ROOT / "web-app", env=env,
            stdout=out, stderr=err,
        )
        procs.append(p)
        print(f"start  web-app on 5175 (pid {p.pid})")
    else:
        print("reuse  web-app on 5175")

    print("waiting for services (health)...")
    status = {p: wait_port(p, health=True) for p in [8001, 8002, 8003, 8004, 8005, 8006, 8007]}
    status[5175] = wait_port(5175, health=False)
    print("ports:", " ".join(f"{k}={'OK' if v else 'FAIL'}" for k, v in status.items()))
    if not all(status.values()):
        print("WARN: some ports not ready; inspect may report errors")

    try:
        result = subprocess.run(
            ["node", str(ROOT / "scripts" / "ui_inspect.cjs"), role],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=600,
        )
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr[:2000])
        code = result.returncode
    finally:
        print("cleaning up services...")
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
        print("done.")
    return code


if __name__ == "__main__":
    sys.exit(main())
