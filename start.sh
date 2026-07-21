#!/bin/bash
# 一键启动「内核服务器 + 书网站」，供边读边跑（Thebe）。
#
#   - Jupyter 内核服务器：http://localhost:8888  （书页代码块连它执行）
#   - Quarto 书网站      ：http://localhost:4848  （阅读页面）
#
# 用法：
#   ./start.sh                       # 后台启动两个服务
#   LLM_VERIFY_TLS=0 ./start.sh      # 内网自签证书端点
#
# 停止：
#   ./stop.sh
#
# 日志与 PID 存放在 .run/ 目录。

set -e
cd "$(dirname "$0")"

RUN_DIR=".run"
mkdir -p "$RUN_DIR"

KERNEL_PID_FILE="$RUN_DIR/kernel.pid"
BOOK_PID_FILE="$RUN_DIR/book.pid"
KERNEL_LOG="$RUN_DIR/kernel.log"
BOOK_LOG="$RUN_DIR/book.log"

THEBE_TOKEN="${THEBE_TOKEN:-agentloop}"
THEBE_PORT="${THEBE_PORT:-8888}"
BOOK_PORT="${BOOK_PORT:-4848}"

# ---- 前置检查 ----
if ! command -v uv >/dev/null 2>&1; then
  echo "❌ 未找到 uv，请先安装：https://docs.astral.sh/uv/"
  exit 1
fi
if ! command -v quarto >/dev/null 2>&1; then
  echo "❌ 未找到 quarto，请先安装：https://quarto.org/docs/get-started/"
  exit 1
fi
if [ ! -d ".venv" ]; then
  echo "⚠️  未检测到 .venv，正在运行 uv sync ..."
  uv sync
fi

# ---- 判断是否已在运行 ----
is_running() {  # $1 = pid file
  [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null
}

if is_running "$KERNEL_PID_FILE" || is_running "$BOOK_PID_FILE"; then
  echo "⚠️  似乎已在运行（.run/ 里有存活的 PID）。先执行 ./stop.sh 再启动。"
  exit 1
fi

# ---- 启动内核服务器 ----
echo "▶ 启动 Jupyter 内核服务器 (http://localhost:${THEBE_PORT}, token=${THEBE_TOKEN}) ..."
THEBE_TOKEN="$THEBE_TOKEN" THEBE_PORT="$THEBE_PORT" \
  nohup ./thebe/start-kernel.sh > "$KERNEL_LOG" 2>&1 &
echo $! > "$KERNEL_PID_FILE"

# ---- 启动书网站 ----
echo "▶ 启动 Quarto 书网站 (http://localhost:${BOOK_PORT}) ..."
QUARTO_PYTHON="$PWD/.venv/bin/python" \
  nohup quarto preview --port "$BOOK_PORT" --no-browser > "$BOOK_LOG" 2>&1 &
echo $! > "$BOOK_PID_FILE"

# ---- 等待就绪 ----
echo -n "等待服务就绪"
for i in $(seq 1 30); do
  sleep 1; echo -n "."
  if curl -s "http://localhost:${THEBE_PORT}/api/status?token=${THEBE_TOKEN}" >/dev/null 2>&1 \
     && curl -s "http://localhost:${BOOK_PORT}" >/dev/null 2>&1; then
    break
  fi
done
echo ""

# ---- 状态汇报 ----
ok=1
if is_running "$KERNEL_PID_FILE"; then
  echo "✅ 内核服务器  : http://localhost:${THEBE_PORT}  (PID $(cat "$KERNEL_PID_FILE"))"
else
  echo "❌ 内核服务器启动失败，见 $KERNEL_LOG"; ok=0
fi
if is_running "$BOOK_PID_FILE"; then
  echo "✅ 书网站      : http://localhost:${BOOK_PORT}   (PID $(cat "$BOOK_PID_FILE"))"
else
  echo "❌ 书网站启动失败，见 $BOOK_LOG"; ok=0
fi

if [ "$ok" = "1" ]; then
  echo ""
  echo "🎉 就绪！浏览器打开  http://localhost:${BOOK_PORT}"
  echo "   在任意章节页顶部点「▶ 让本页代码可运行」即可就地运行代码。"
  echo "   停止请运行：./stop.sh"
else
  echo ""
  echo "部分服务未起来，请查看上面的日志路径。可先 ./stop.sh 再重试。"
  exit 1
fi
