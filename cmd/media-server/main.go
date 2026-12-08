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
	"log"
	"os"
	"strconv"

	"github.com/lukubom/fuyuxi/internal/media"
)

// 命名常量: 默认端口与默认媒体目录, 不散落魔法数字.
const (
	defaultPort     = 8081
	defaultMediaDir = "web/assets"
)

func main() {
	port := os.Getenv("GO_MEDIA_PORT")
	if port == "" {
		port = strconv.Itoa(defaultPort)
	}
	mediaDir := os.Getenv("GO_MEDIA_DIR")
	if mediaDir == "" {
		mediaDir = defaultMediaDir
	}
	server := media.NewServer(port, mediaDir)
	log.Printf("fuyuxi media server listening on :%s, serving %s", port, mediaDir)
	if err := server.ListenAndServe(); err != nil {
		log.Fatalf("media server failed: %v", err)
	}
}
