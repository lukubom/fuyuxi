// Package media 是 fuyuxi 的 Go 媒体服务 (必选后端组件).
// server.go: HTTP 服务组装与路由.
package media

import (
	"net/http"
	"strconv"
	"time"
)

// 命名常量: 服务超时, 不散落魔法数字.
const (
	serverReadTimeout = 15 * time.Second
	// WriteTimeout 放到 300 秒: 大文件 Range 传输 (慢速客户端拖放
	// 视频) 需要较长写超时, 60 秒会在传输中途断连.
	serverWriteTimeout = 300 * time.Second
	serverIdleTimeout  = 120 * time.Second
)

// NewServer 组装路由与中间件, 返回配置好的 HTTP 服务.
// 服务只绑 127.0.0.1: 同容器内 main.py 经 go_runner 轮询
// /healthz, 不对外暴露 (健康 URL 本来就假设是本机回环).
func NewServer(port int, mediaDir string) *http.Server {
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", healthHandler)
	mux.Handle("/", loggingMiddleware(gzipMiddleware(mediaHandler(mediaDir))))
	return &http.Server{
		Addr:         "127.0.0.1:" + strconv.Itoa(port),
		Handler:      mux,
		ReadTimeout:  serverReadTimeout,
		WriteTimeout: serverWriteTimeout,
		IdleTimeout:  serverIdleTimeout,
	}
}
