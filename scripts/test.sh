#!/usr/bin/env bash
# 运行 PIR 2.0 新基线 pytest（不含 legacy 旧模型测试）。
# 供本地提交钩子与手动运行使用；脚本返回 pytest 的退出码。
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/app"

PY="$ROOT/.venv/bin/python"
if [ ! -x "$PY" ]; then
    echo "未找到虚拟环境：$ROOT/.venv（先执行 uv venv --python 3.14 --clear .venv && uv pip install -r app/requirements-dev.txt）" >&2
    exit 2
fi

exec "$PY" -m pytest -q
