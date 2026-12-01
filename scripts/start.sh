#!/bin/sh
# 从脚本位置定位后端及其项目虚拟环境。
set -eu
cd "$(dirname "$0")/../backend"
exec .venv/bin/python -m app
