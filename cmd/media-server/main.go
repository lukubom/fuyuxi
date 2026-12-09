// Package main 是 fuyuxi 的 Go 媒体服务, 必选后端组件 (与 Python Flask 并列).
//
// 职责: 以 gzip + Cache-Control/ETag + HTTP Range (视频拖放) 高效 serving
// web/assets 下的静态媒体, 并提供 GET /healthz 健康检查.
// 后端 = Go + Python: 页面路由与 JSON 接口由 Python (backend/) 提供,
// 媒体服务由 Go 提供; main.py 启动时必建必起, Go 缺失或不健康时主程序
// 直接退出, 绝不只跑 Flask.
//
// 文件分工 (标准 Go 布局): 本文件只做启动组装 (读环境变量、建 server、监听);
// server.go / handlers.go / middleware.go 在 internal/media 包:
// server 管 HTTP 服务与路由, handlers 管媒体与健康检查处理,
// middleware 管 gzip 与请求日志.
// 作者: Xi (占位)
// 日期: 2026-12-08
package main

import (
	"context"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"syscall"
	"time"

	"github.com/lukubom/fuyuxi/internal/media"
)

// 命名常量: 默认端口与默认媒体目录, 不散落魔法数字.
const (
	defaultPort     = 8081
	defaultMediaDir = "web/assets"
	// 优雅停机最长等待: 进行中的请求有 10 秒写完, 超时强制退出.
	shutdownTimeout = 10 * time.Second
)

func main() {
	// GO_MEDIA_PORT 必须为 1-65535 的整数, 否则报错并退出码 1,
	// 不静默用默认值 (静默会让排障时找不到服务到底在哪个端口).
	port := defaultPort
	if portStr := os.Getenv("GO_MEDIA_PORT"); portStr != "" {
		n, err := strconv.Atoi(portStr)
		if err != nil || n < 1 || n > 65535 {
			fmt.Fprintf(os.Stderr, "GO_MEDIA_PORT invalid: %q (want an integer 1-65535)\n", portStr)
			os.Exit(1)
		}
		port = n
	}
	mediaDir := os.Getenv("GO_MEDIA_DIR")
	if mediaDir == "" {
		mediaDir = defaultMediaDir
	}
	server := media.NewServer(port, mediaDir)
	log.Printf("fuyuxi media server listening on 127.0.0.1:%d, serving %s", port, mediaDir)

	// 优雅停机: SIGINT/SIGTERM 到达时停止接新请求, 等进行中的
	// 请求写完 (最多 shutdownTimeout), 再退出.
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	go func() {
		if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatalf("media server failed: %v", err)
		}
	}()
	<-ctx.Done()
	shutdownCtx, cancel := context.WithTimeout(context.Background(), shutdownTimeout)
	defer cancel()
	if err := server.Shutdown(shutdownCtx); err != nil {
		log.Printf("media server shutdown failed: %v", err)
		os.Exit(1)
	}
	log.Println("media server stopped")
}
