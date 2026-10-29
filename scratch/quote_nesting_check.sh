#!/usr/bin/env bash
# 判据：内联 bash 引号嵌套报错，是「传递层被吃引号」还是「脚本本体语法错」
#
# 决定性变量是报错前缀：
#   bash: -c: line N: ...      → 内联传递，脚本本体合法，写 .sh 可修复
#   xxx.sh: line N: ...        → 文件执行，本体语法真错，写 .sh 无用
#
# 用法: bash scratch/quote_nesting_check.sh
set +e

echo "=== 1. 内联传递失败：前缀 -c: ==="
bash -c 'echo "unclosed' 2>&1 | sed 's/^/    /'

echo
echo "=== 2. 文件执行失败：前缀是文件名 ==="
printf 'echo "unclosed\n' > /tmp/qnc_pfx.sh
bash /tmp/qnc_pfx.sh 2>&1 | sed 's/^/    /'

echo
echo "=== 3. 复刻 11 行报错（用户原始症状） ==="
bash -c "echo 1
echo 2
echo 3
echo 4
echo 5
echo 6
echo 7
echo 8
echo 9
echo 10
echo it's line11" 2>&1 | sed 's/^/    /'

echo
echo "=== 4. 同内容写文件 → 恢复 ==="
cat > /tmp/qnc_fix.sh <<'INNER'
echo 1
echo 2
echo 3
echo 4
echo 5
echo 6
echo 7
echo 8
echo 9
echo 10
echo "it's line11"
INNER
bash /tmp/qnc_fix.sh 2>&1 | tail -1 | sed 's/^/    /'

echo
echo "=== 5. 但 B 类（本体语法错）写文件也救不了 ==="
printf "echo 1\necho don't\n" > /tmp/qnc_b.sh
bash /tmp/qnc_b.sh 2>&1 | sed 's/^/    /'
echo "    ↑ 前缀是文件名 → 属 B 类，只能改内容"

echo
echo "=== 6. 三种正确写法 ==="
bash -c 'echo "法1 拼接: don'"'"'t"' 2>&1 | sed 's/^/    /'
bash -c "echo \"法2 双引号转义: don't\"" 2>&1 | sed 's/^/    /'
cat > /tmp/qnc_h.sh <<'EOF'
echo "法3 heredoc: don't panic"
EOF
bash /tmp/qnc_h.sh 2>&1 | sed 's/^/    /'
