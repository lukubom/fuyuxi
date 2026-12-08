// Package media 是 fuyuxi 的 Go 媒体服务 (必选后端组件).
// server.go: HTTP 服务组装与路由.
package media

import (
	"net/http"
	"time"
)

// 命名常量: 服务超时, 不散落魔法数字.
const (
	serverReadTimeout  = 15 * time.Second
	serverWriteTimeout = 60 * time.Second // 视频 Range 传输需要较长写超时
)

// NewServer 组装路由与中间件, 返回配置好的 HTTP 服务.
func NewServer(port, mediaDir string) *http.Server {
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", healthHandler)
	mux.Handle("/", loggingMiddleware(gzipMiddleware(mediaHandler(mediaDir))))
	return &http.Server{
		Addr:         ":" + port,
		Handler:      mux,
		ReadTimeout:  serverReadTimeout,
		WriteTimeout: serverWriteTimeout,
	}
}
