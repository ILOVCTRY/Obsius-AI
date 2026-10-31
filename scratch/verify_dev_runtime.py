"""验证 run-cmd-dev-host：dev 轨 run_cmd 省略 runtime 回填 host，非 dev 轨报错。"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.blackboard.store import Blackboard
from core.agent.tools import ToolDispatcher


class FakeGateway:
    def __init__(self):
        self.calls = []
    def run(self, cmd, runtime, **kw):
        self.calls.append(runtime)
        from types import SimpleNamespace
        r = SimpleNamespace()
        r.stdout = "hi"; r.stderr = ""; r.exit_code = 0; r.runtime = runtime
        r.brief = lambda n: "hi"
        r.environment_error = None
        r.timed_out = False
        r.duration_s = 0.1
        return r


def make(track):
    db = os.path.join(tempfile.mkdtemp(prefix="cs-runtest-"), "t.db")
    bb = Blackboard(db)
    pid = bb.create_project("t", track, ["web"])["id"]
    gw = FakeGateway()
    d = ToolDispatcher(bb, gw, project_id=pid, session_id="sess-x",
                       author="sess-x", track=track)
    return d, gw

# dev：省略 runtime → 回填 host 并继续执行
d, gw = make("dev")
r = d._dispatch_once("run_cmd", {"cmd": "echo hi", "threat_class": "trusted"})
print("dev result head:", (r or "")[:120])
assert gw.calls == ["host"], gw.calls
print("dev 轨省略 runtime → 回填 host ✅", r[:60])

# pentest：省略 runtime → 报错
d2, gw2 = make("pentest")
r2 = d2._dispatch_once("run_cmd", {"cmd": "echo hi", "threat_class": "trusted"})
assert gw2.calls == [], gw2.calls
assert "runtime" in r2, r2
print("pentest 轨省略 runtime → 仍报错 ✅")

print("RUNTIME_DEV_HOST_OK")
