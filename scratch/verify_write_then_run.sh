#!/usr/bin/env bash
# 验证：把含引号的多行命令改为「写 .sh 再执行」后，各 runtime 下的行为差异
# 目的：确认这条纪律对 wsl / docker / host 都成立，而不是只在某一层成立
set +e

WORK=$(mktemp -d)
cd "$WORK" || exit 1

echo "=== 场景：含单引号的多行命令（agent 常写的那种） ==="
echo "--- 写法A：内联 -c 传递（会 EOF） ---"
bash -c "echo step1
echo step2
echo it's step3" 2>&1 | sed 's/^/    /'

echo
echo "--- 写法B：写文件后执行 ---"
cat > task.sh <<'INNER'
echo step1
echo step2
echo "it's step3"
INNER
bash task.sh 2>&1 | sed 's/^/    /'

echo
echo "=== 附带收益：写法B 里 \$1 / \$VAR 不会被提前吃掉 ==="
cat > args.sh <<'INNER'
echo "参数个数: $#"
echo "第一参数: ${1:-<空>}"
echo "变量: ${MYVAR:-<未设>}"
INNER
MYVAR=hello bash args.sh foo bar 2>&1 | sed 's/^/    /'
echo "    ↑ 内联 -c 用双引号包裹时，\$#/\$1 会被外层先展开成空"

echo
echo "=== 附带收益：heredoc 定界符不加引号时才会展开，加了才原样 ==="
cat > lit.sh <<'INNER'
echo '字面: $HOME `date`'
INNER
bash lit.sh 2>&1 | sed 's/^/    /'

rm -rf "$WORK"
