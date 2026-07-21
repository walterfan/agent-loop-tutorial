#!/bin/bash
# 启动一个供书页 Thebe 连接的本地 Jupyter 服务器。
#
# 书页由 `quarto preview` 提供（默认 http://localhost:4848），
# 而代码要在这个 Jupyter 内核里执行（http://localhost:8888）。
# 两者跨端口，所以必须放开 CORS，并用固定 token 让页面能连上。
#
# 用法：
#   ./thebe/start-kernel.sh          # 前台启动，读取项目 .env
#   LLM_VERIFY_TLS=0 ./thebe/start-kernel.sh   # 内网自签证书端点
#
# 启动后，另开一个终端跑：
#   QUARTO_PYTHON="$PWD/.venv/bin/python" quarto preview
# 然后在书页点“▶ 让本页代码可运行”。

set -e
cd "$(dirname "$0")/.."

TOKEN="${THEBE_TOKEN:-agentloop}"
PORT="${THEBE_PORT:-8888}"

# 载入 .env，让实验三/五/六能读到 LLM 配置
if [ -f .env ]; then
  set -a; . ./.env; set +a
fi

echo "启动 Jupyter 内核服务器："
echo "  地址 : http://localhost:${PORT}"
echo "  token: ${TOKEN}"
echo "  内核 : agentloop"
echo ""
echo "保持此窗口开着；在另一个终端运行 quarto preview 读书并点“运行”。"
echo ""

exec uv run jupyter server \
  --ServerApp.port="${PORT}" \
  --ServerApp.token="${TOKEN}" \
  --ServerApp.allow_origin='*' \
  --ServerApp.disable_check_xsrf=True \
  --ServerApp.allow_remote_access=True \
  --no-browser
