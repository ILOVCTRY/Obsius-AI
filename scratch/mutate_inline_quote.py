"""内联引号诊断的变异测试（2026-10-30）。

判据：每撤掉一层修复，对应护栏必须变红。全绿才算这套护栏有效。
带 subprocess timeout：挂住即判失败（踩过「撤护栏后真发请求挂 22 分钟」）。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "core" / "agent" / "tools.py"
LOOP = ROOT / "core" / "agent" / "loop.py"
REG = ROOT / "core" / "agent" / "tool_registry.py"
TESTS = "tests/test_inline_quote_diagnostic.py"
TIMEOUT = 180

MUTANTS = [
    # 判据正则放宽成恒真 → 不误报的护栏必须红
    ("m1 正则恒真（任何失败都挂诊断）", TOOLS,
     'r"-c: line \\d+: unexpected EOF while looking for matching")',
     'r"")'),
    # 只认单引号 → 双引号/变体用例必须红
    ("m2 只认单引号", TOOLS,
     'r"-c: line \\d+: unexpected EOF while looking for matching")',
     'r"-c: line \\d+: unexpected EOF while looking for matching `\'\'")'),
    # 不读 stdout → stdout 合并用例必须红
    ("m3 只看 stderr", TOOLS,
     'text = (getattr(result, "stderr", "") or "") + (getattr(result, "stdout", "") or "")',
     'text = (getattr(result, "stderr", "") or "")'),
    # 去掉「行号误导」这句 → 对应护栏必须红
    ("m4 不说行号误导", TOOLS,
     "所以行号指向最后一行（本命令共 %d 行）而不是病根。**不要照行号改那一行，",
     "本命令共 %d 行。"),
    # 去掉修法里的 heredoc 引号定界符 → 对应护栏必须红
    ("m5 修法漏掉 heredoc 定界符", TOOLS,
     "`<<'EOF'`，保证零展开），再 `bash x.sh` 执行；需要传参就 `bash x.sh 参数`，",
     "），再 `bash x.sh` 执行；"),
    # 回执不接诊断 → 链路用例必须红
    ("m6 回执不接入诊断", TOOLS,
     "        receipt += self._inline_quote_diagnostic(cmd, r)\n", ""),
    # 系统提示删掉这条纪律 → 提示词护栏必须红
    ("m7 系统提示无此纪律", LOOP,
     "   **多行/含引号命令一律「先写脚本文件，再 bash 文件执行」**（bash -c 内联会引号嵌套\n"
     "   炸掉）：正文写进相对路径（如 `x.sh`，heredoc 用**带引号的定界符** `<<'EOF'` 保证零\n"
     "   展开），再 `bash x.sh`。**判据**：报错 `bash: -c: line N: unexpected EOF while looking\n"
     "   for matching '` 时，N 指向脚本**末行**而非病根——不要照行号改那一行。根因是外层包裹\n"
     "   把正文里的引号吃掉了，单引号（`don't`/`it's`）、`awk '{print}'`、中文引号都会触发。\n"
     "   **内联的第二个代价**：外层用双引号时 `$1`/`$VAR`/反引号会被提前展开，即使不报错参数\n"
     "   也已丢失。单行简单命令（`ls -la`、`grep -n x f`）继续内联，不必为它多写一个文件。\n",
     ""),
    # 工具描述删掉规则 → 描述护栏必须红
    ("m8 工具描述无此规则", REG,
     "'**多行命令或含引号的命令（单引号/awk/sed 表达式/$变量）请先写成 .sh 文件再 '\n"
     "        '`bash x.sh` 执行**——内联传入会被外层包裹吃掉引号，报 `bash: -c: line N: '\n"
     "        'unexpected EOF`，且 N 指向末行不是病根。单行简单命令直接传即可。'\n",
     ""),
]


def _summary(out: str) -> tuple[str, bool]:
    """返回 (末行摘要, 是否有效变红)。语法/收集错误不算有效变红。"""
    lines = [ln for ln in out.splitlines() if ln.strip()]
    last = lines[-1][:100] if lines else ""
    broken = any(k in out for k in ("SyntaxError", "IndentationError",
                                    "ERROR collecting", "errors during collection"))
    failed = "failed" in out
    return last, failed and not broken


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
                r = subprocess.run(
                    [sys.executable, "-m", "pytest", TESTS, "-q",
                     "-p", "no:cacheprovider"],
                    cwd=ROOT, capture_output=True, text=True, timeout=TIMEOUT)
                out = (r.stdout or "") + (r.stderr or "")
                last, effective = _summary(out)
                if effective:
                    print(f"[变红]   {label}  ({last})")
                else:
                    print(f"[未变红] {label}  ← 护栏缺口 ({last})")
                    bad += 1
            except subprocess.TimeoutExpired:
                print(f"[挂住]   {label}  > {TIMEOUT}s ← 判失败")
                bad += 1
            finally:
                path.write_text(src, encoding="utf-8")
    finally:
        for path, src in originals.items():
            path.write_text(src, encoding="utf-8")
    print(f"\n{len(MUTANTS) - bad}/{len(MUTANTS)} 个变异被拦住")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run())
