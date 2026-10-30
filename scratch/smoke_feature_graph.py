"""功能图 v53 冒烟：迁移列 + create/update 树 status + 节点 node_type/path。"""
import sqlite3, tempfile, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.blackboard.schema import SCHEMA_VERSION, init_schema
from core.blackboard.store import Blackboard

db = os.path.join(tempfile.mkdtemp(), "t.db")
conn = sqlite3.connect(db)
init_schema(conn)
conn.close()
assert SCHEMA_VERSION == 53, SCHEMA_VERSION
# 迁移后列存在（对新库 DDL 建表同样生效）
c2 = sqlite3.connect(db)
cols = {r[1] for r in c2.execute("PRAGMA table_info(feature_trees)")}
assert "status" in cols, cols
ncols = {r[1] for r in c2.execute("PRAGMA table_info(feature_tree_nodes)")}
assert {"node_type", "path"} <= ncols, ncols
c2.close()

bb = Blackboard(db)
pid = bb.create_project("t", "dev", ["web"])["id"]
t = bb.create_feature_tree(pid, binary_sha256="login", name="用户登录", status="pending", author="human")
assert t["status"] == "pending", t
t = bb.add_feature_node(pid, t["id"], "登录实现", node_type="folder", path="src/auth", author="human")
t = bb.add_feature_node(pid, t["id"], "login.py", parent_id=t["nodes"][0]["id"], node_type="file",
                        path="src/auth/login.py", author="human")
t = bb.add_feature_node(pid, t["id"], "校验会话", parent_id=t["nodes"][0]["id"], node_type="feature", author="human")
types = {n["name"]: (n["node_type"], n["path"]) for n in t["nodes"]}
assert types["登录实现"] == ("folder", "src/auth"), types
assert types["login.py"] == ("file", "src/auth/login.py"), types
assert types["校验会话"] == ("feature", ""), types
# 非法类型拦截
try:
    bb.add_feature_node(pid, t["id"], "x", node_type="bad", author="human")
    raise SystemExit("node_type 未拦截")
except ValueError as e:
    assert "非法节点类型" in str(e), e
# 图级验收（人类路径）
t2 = bb.update_feature_tree_status(pid, t["id"], status="passed", author="human")
assert t2["status"] == "passed", t2["status"]
lst = bb.list_feature_trees(pid)
assert lst[0]["status"] == "passed" and len(lst[0]["nodes"]) == 3
print("SMOKE_OK", SCHEMA_VERSION)
