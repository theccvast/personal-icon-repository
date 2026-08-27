#!/usr/bin/env bash
# 安装本地提交钩子：每次 git commit 运行 scripts/test.sh，但仅提示、不阻断。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HOOK="$(git -C "$ROOT" rev-parse --git-path hooks)/pre-commit"

cat > "$HOOK" <<'EOF'
#!/usr/bin/env bash
# 非阻断测试钩子：只提示测试结果，不阻止任何提交。
TOP="$(git rev-parse --show-toplevel 2>/dev/null || true)"
SCRIPT="$TOP/scripts/test.sh"
if [ ! -x "$SCRIPT" ]; then
    exit 0
fi
if "$SCRIPT"; then
    echo "[pire-hook] 测试通过。"
else
    echo "[pire-hook] 测试未通过（仅提示，未阻断本次提交）。" >&2
fi
exit 0
EOF
chmod +x "$HOOK"
echo "已安装 pre-commit 钩子：$HOOK"
