// Package main 是 fuyuxi 的 Go 媒体服务, 必选后端组件 (与 Python Flask 并列).
//
// 职责: 以 gzip + Cache-Control/ETag + HTTP Range (视频拖放) 高效 serving
// web/assets 下的静态媒体, 并提供 GET /healthz 健康检查.
// 后端 = Go + Python: 页面路由与 JSON 接口由 Python (backend/) 提供,
// 媒体服务由 Go 提供; main.py 启动时必建必起, Go 缺失或不健康时主程序
// 直接退出, 绝不只跑 Flask.
//
// 作者: Xi (占位)
// 日期: 2026-12-08
package main

import (
	"compress/gzip"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// 命名常量: 默认端口、缓存时间、超时, 不散落魔法数字.
const (
	defaultPort        = 8081
	defaultMediaDir    = "web/assets"
	cacheMaxAgeSeconds = 86400 // 静态媒体缓存 1 天
	serverReadTimeout  = 15 * time.Second
	serverWriteTimeout = 60 * time.Second // 视频 Range 传输需要较长写超时
	maxAssetBytes      = 64 << 20         // 单文件上限 64 MiB, 超限拒绝
)

// gzipResponseWriter 为响应加 gzip 压缩 (仅文本类, 视频/图片已压缩, 跳过).
type gzipResponseWriter struct {
	http.ResponseWriter
	writer *gzip.Writer
}

func (w *gzipResponseWriter) Write(b []byte) (int, error) {
	return w.writer.Write(b)
}

// gzipMiddleware 对可压缩类型启用 gzip, 对视频/图片原样透传.
func gzipMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !strings.Contains(r.Header.Get("Accept-Encoding"), "gzip") {
			next.ServeHTTP(w, r)
			return
		}
		ext := strings.ToLower(filepath.Ext(r.URL.Path))
		switch ext {
		case ".mp4", ".webm", ".png", ".jpg", ".jpeg", ".webp", ".gif":
			next.ServeHTTP(w, r) // 已压缩媒体不再二次压缩
			return
		}
		w.Header().Set("Content-Encoding", "gzip")
		w.Header().Add("Vary", "Accept-Encoding")
		gz := gzip.NewWriter(w)
		defer gz.Close()
		next.ServeHTTP(&gzipResponseWriter{ResponseWriter: w, writer: gz}, r)
	})
}

// loggingMiddleware 记录每个请求的方法、路径、状态与耗时.
type statusRecorder struct {
	http.ResponseWriter
	status int
}

func (r *statusRecorder) WriteHeader(code int) {
	r.status = code
	r.ResponseWriter.WriteHeader(code)
}

func loggingMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		rec := &statusRecorder{ResponseWriter: w, status: http.StatusOK}
		next.ServeHTTP(rec, r)
		log.Printf("%s %s %d %s", r.Method, r.URL.Path, rec.status, time.Since(start))
	})
}

// mediaHandler: 只允许 GET/HEAD, 拒绝目录穿越, 设置缓存与 ETag.
// http.ServeContent 自带 Range 支持与 Last-Modified/ETag 处理, 视频可拖放.
func mediaHandler(mediaDir string) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			http.Error(w, `{"code":405,"message":"Method not allowed"}`, http.StatusMethodNotAllowed)
			return
		}
		clean := filepath.Clean("/" + r.URL.Path)
		if strings.Contains(clean, "..") {
			http.Error(w, `{"code":400,"message":"Bad path"}`, http.StatusBadRequest)
			return
		}
		full := filepath.Join(mediaDir, clean)
		info, err := os.Stat(full)
		if err != nil || info.IsDir() {
			http.Error(w, `{"code":404,"message":"Not found"}`, http.StatusNotFound)
			return
		}
		if info.Size() > maxAssetBytes {
			http.Error(w, `{"code":413,"message":"File too large"}`, http.StatusRequestEntityTooLarge)
			return
		}
		w.Header().Set("Cache-Control", "public, max-age="+strconv.Itoa(cacheMaxAgeSeconds))
		f, err := os.Open(full)
		if err != nil {
			http.Error(w, `{"code":500,"message":"Internal server error"}`, http.StatusInternalServerError)
			return
		}
		defer f.Close()
		http.ServeContent(w, r, info.Name(), info.ModTime(), f)
	})
}

func main() {
	port := os.Getenv("GO_MEDIA_PORT")
	if port == "" {
		port = strconv.Itoa(defaultPort)
	}
	mediaDir := os.Getenv("GO_MEDIA_DIR")
	if mediaDir == "" {
		mediaDir = defaultMediaDir
	}
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"status":"ok"}`))
	})
	mux.Handle("/", loggingMiddleware(gzipMiddleware(mediaHandler(mediaDir))))
	server := &http.Server{
		Addr:         ":" + port,
		Handler:      mux,
		ReadTimeout:  serverReadTimeout,
		WriteTimeout: serverWriteTimeout,
	}
	log.Printf("fuyuxi media server listening on :%s, serving %s", port, mediaDir)
	if err := server.ListenAndServe(); err != nil {
		log.Fatalf("media server failed: %v", err)
	}
}
