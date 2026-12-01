#!/bin/sh
# 使用前端项目依赖将客户端构建到 frontend/dist。
set -eu
cd "$(dirname "$0")/../frontend"
exec npm run build
