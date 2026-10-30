"""workspace/path 端点回归验证（临时 workspace，隔离真实数据）。
覆盖：设置 → 清除 → 非法目录 422 → 属性错误回归（此前 SamplePackageStore 误用 500）。
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.api.app import create_app
from starlette.testclient import TestClient

ws = tempfile.mkdtemp(prefix="cs-repro-ws-")
app = create_app(
    workspace_root=ws,
    static_dir=None,
    mission_poll_interval=0,
    session_containers=False,
    proxy_maintenance=False,
    delivery_probe=False,
    intel_dir=os.path.join(tempfile.mkdtemp(prefix="cs-repro-intel-"), "intel"),
    providers_config=os.path.join(tempfile.mkdtemp(prefix="cs-repro-cfg-"), "providers.json"),
)
c = TestClient(app)
pid = c.post("/api/projects", json={"name": "wst", "track": "dev", "capabilities": []}).json()["id"]

r = c.post(f"/api/projects/{pid}/workspace/path",
           json={"directory": tempfile.gettempdir()})
assert r.status_code == 200, (r.status_code, r.text)
assert r.json()["exec_workspace"] == tempfile.gettempdir(), r.text

r = c.post(f"/api/projects/{pid}/workspace/path", json={"directory": None})
assert r.status_code == 200, (r.status_code, r.text)
assert r.json()["workspace"] is None, r.text

r = c.post(f"/api/projects/{pid}/workspace/path",
           json={"directory": "Z:\\no-such-dir-xyz"})
assert r.status_code == 422, (r.status_code, r.text)

# 项目级树查询也在 dev 下可用（功能图配套）
r = c.get(f"/api/projects/{pid}/feature-trees")
assert r.status_code == 200, (r.status_code, r.text)
print("WS_REGRESSION_OK")
