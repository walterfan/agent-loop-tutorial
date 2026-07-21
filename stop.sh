#!/bin/bash
# 停止由 ./start.sh 启动的「内核服务器 + 书网站」。
#
# 用法：
#   ./stop.sh

cd "$(dirname "$0")"

RUN_DIR=".run"
KERNEL_PID_FILE="$RUN_DIR/kernel.pid"
BOOK_PID_FILE="$RUN_DIR/book.pid"

# 优雅停止一个 PID 文件对应的进程树（先 TERM，必要时 KILL）
stop_pidfile() {  # $1 = pid file, $2 = 名称
  local pid_file="$1" name="$2"
  if [ ! -f "$pid_file" ]; then
    echo "· ${name}: 无 PID 文件，跳过。"
    return
  fi
  local pid
  pid="$(cat "$pid_file")"
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "· ${name}: 进程 $pid 已不在，清理 PID 文件。"
    rm -f "$pid_file"
    return
  fi
  echo "▶ 停止 ${name} (PID $pid) ..."
  # 连同子进程一起停（nohup 启动的脚本会派生子进程）
  pkill -TERM -P "$pid" 2>/dev/null || true
  kill -TERM "$pid" 2>/dev/null || true
  for i in $(seq 1 10); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.5
  done
  if kill -0 "$pid" 2>/dev/null; then
    echo "  未响应 TERM，强制 KILL。"
    pkill -KILL -P "$pid" 2>/dev/null || true
    kill -KILL "$pid" 2>/dev/null || true
  fi
  rm -f "$pid_file"
  echo "  已停止 ${name} 。"
}

stop_pidfile "$BOOK_PID_FILE" "书网站"
stop_pidfile "$KERNEL_PID_FILE" "内核服务器"

# 兜底：清理可能残留的 quarto preview / jupyter server（仅本项目端口）
THEBE_PORT="${THEBE_PORT:-8888}"
BOOK_PORT="${BOOK_PORT:-4848}"
pkill -f "jupyter[-_ ]server.*ServerApp.port=${THEBE_PORT}" 2>/dev/null || true
pkill -f "quarto preview.*--port ${BOOK_PORT}" 2>/dev/null || true

echo "✅ 全部停止。"
