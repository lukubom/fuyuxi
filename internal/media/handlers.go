// handlers.go: 媒体文件处理与健康检查处理.
package media

import (
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
)

// 命名常量: 缓存时间与单文件上限, 不散落魔法数字.
const (
	cacheMaxAgeSeconds = 86400    // 静态媒体缓存 1 天
	maxAssetBytes      = 64 << 20 // 单文件上限 64 MiB, 超限拒绝
)

// healthHandler: GET /healthz, 供 main.py 启动时轮询.
func healthHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "application/json")
	_, _ = w.Write([]byte(`{"status":"ok"}`))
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
