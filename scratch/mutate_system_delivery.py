"""system_delivery 变异测试：每个变异都必须让 tests/test_system_delivery.py 变红。

纪律（本仓）：修复在、护栏缺 = 下次重构静默回退。所以对每处实现逐条「撤掉」，
看护栏有没有真的响。用法：

    E:/Miniconda3/python.exe scratch/mutate_system_delivery.py

注意：跑的时候**不要重启 serve**——脚本会临时改文件，serve 会加载到变异版。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SD = ROOT / "core" / "llm" / "system_delivery.py"
PV = ROOT / "core" / "llm" / "providers.py"
AP = ROOT / "core" / "api" / "app.py"
TESTS = "tests/test_system_delivery.py"

MUTANTS = [
    ("m1 判定不看指纹（换通道后沿用旧结论）", SD,
     'if verdict in ("field", "inline") \\\n'
     '                and p.get("system_delivery_verdict_for") == fingerprint(p):',
     'if verdict in ("field", "inline"):'),
    ("m2 无判定回落 field（丢掉安全侧）", SD,
     '        # 未判定 / 判定过期 / 判定为 unknown → 安全侧\n        return "inline"',
     '        return "field"'),
    ("m3 save() 不保留顶层附加键", PV,
     '                extra = {k: v for k, v in prev_data.items()\n'
     '                         if k not in ("providers", "default_provider")}',
     '                extra = {}'),
    ("m4 save() 不回填判定三元组", PV,
     '            if prev and delivery.fingerprint(prev) == delivery.fingerprint(p):\n'
     '                for k in ("system_delivery_verdict", "system_delivery_verdict_for",\n'
     '                          "system_delivery_checked_at"):\n'
     '                    if prev.get(k):\n'
     '                        p.setdefault(k, prev[k])',
     '            if False:\n                pass'),
    ("m5 _validate 白名单漏掉判定三元组", PV,
     '        if verdict in delivery.VERDICTS:',
     '        if False:'),
    ("m6 显式档位也照样探测", PV,
     '        if mode != "auto":\n            return False',
     '        if mode != "auto":\n            return True'),
    ("m7 探测不回落 inline", SD,
     '    for mode in ("field", "inline"):',
     '    for mode in ("field",):'),
    ("m13 探针不做硬墙钟（对不可解析域名会挂死）", SD,
     '    if th.is_alive():\n        raise TimeoutError(f"探针 {timeout}s 未返回")',
     '    if th.is_alive():\n        return True'),
    ("m8 忽略历史 system_in_user", SD,
     '        legacy = p.get("system_in_user")\n'
     '        if legacy is True:\n'
     '            return "inline"\n'
     '        if legacy is False:\n'
     '            return "field"',
     '        legacy = None'),
    ("m9 build 恒用原生字段（结论不落实例）", PV,
     '                                    system_in_user=(\n'
     '                                        self.resolve_delivery(p) == "inline"),',
     '                                    system_in_user=False,'),
    # --- API 层（第二道白名单：pydantic 请求模型 / 探测开关） ---
    ("m10 请求模型漏声明 system_delivery（保存即抹掉）", AP,
     '    system_delivery: str | None = None\n'
     '    system_in_user: bool | None = None    # 历史兼容开关（等价 inline/field）',
     '    _unused_a: str | None = None\n    _unused_b: bool | None = None'),
    ("m11 请求模型漏声明全局 system_delivery_default", AP,
     '    system_delivery_default: str | None = None',
     '    delivery_default_unused: str | None = None'),
    ("m12 保存后不认 delivery_probe 开关（测试也真发请求）", AP,
     '        if not getattr(app.state, "delivery_probe", True):\n            return []',
     '        if False:\n            return []'),
]


def _summary(out: str) -> tuple[str, bool]:
    """返回 (一句话结果, 是否「有效变红」)。

    有效变红 = pytest 真的跑完了且有测试失败（出现 `N failed`）。三种假红都要挡住：
    语法错、收集错、**命令行用法错**（本仓没装 pytest-timeout，传 `--timeout`
    会 `rc=4` 且输出含 error —— 那样「9/9 全红」其实一条都没跑）。
    """
    lines = [ln for ln in out.splitlines() if ln.strip()]
    last = lines[-1][:100] if lines else ""
    fake = any(k in out for k in (
        "SyntaxError", "IndentationError", "ERROR collecting",
        "errors during collection", "unrecognized arguments", "usage: python -m pytest",
    ))
    ran = re.search(r"\b\d+ (failed|error)", out) is not None
    return last, ran and not fake


def run() -> int:
    originals: dict[Path, str] = {}
    bad = 0
    try:
        for label, path, old, new in MUTANTS:
            src = originals.setdefault(path, path.read_text(encoding="utf-8"))
            if src.count(old) != 1:
                print(f"[锚点失效] {label}: 命中 {src.count(old)} 次")
                bad += 1
                continue
            path.write_text(src.replace(old, new, 1), encoding="utf-8")
            try:
                # 单个变异最多等 180s：变异若把「不触网」的护栏撤掉，pytest 可能
                # 卡在真实网络请求上（m12 实测挂过 22 分钟），必须自己兜时间。
                try:
                    r = subprocess.run(
                        [sys.executable, "-m", "pytest", TESTS, "-q",
                         "-p", "no:cacheprovider"],
                        cwd=ROOT, capture_output=True, text=True, timeout=180)
                except subprocess.TimeoutExpired:
                    print(f"[挂住  ] {label}  ← 180s 未返回（护栏撤掉后真的会卡死）")
                    bad += 1
                    continue
                out = (r.stdout or "") + (r.stderr or "")
                last, ok = _summary(out)
                if r.returncode == 0:
                    print(f"[未变红] {label}  ← 护栏缺口")
                    bad += 1
                elif not ok:
                    print(f"[假红  ] {label}  变异把文件写坏了，不算：{last}")
                    bad += 1
                else:
                    print(f"[变红]   {label}  ({last})")
            finally:
                path.write_text(src, encoding="utf-8")
    finally:
        for path, src in originals.items():
            path.write_text(src, encoding="utf-8")
    print(f"\n{len(MUTANTS) - bad}/{len(MUTANTS)} 个变异被有效拦住")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run())
