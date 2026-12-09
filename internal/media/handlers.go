// handlers.go: 媒体文件处理与健康检查处理.
package media

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
)

// 命名常量: 缓存时间与单文件上限, 不散落魔法数字.
const (
	cacheMaxAgeSeconds = 86400    // 静态媒体缓存 1 天
	maxAssetBytes      = 64 << 20 // 单文件上限 64 MiB, 超限拒绝
)

// uuid 文件名 (后台上传图由 uuid 重命名, 见 backend/admin.py):
// 带连字符的 uuid4 或 32 位 hex, 两种都认. 这类文件内容永不改变,
// 可加 immutable 让浏览器长期缓存.
var uuidNamePattern = regexp.MustCompile(`^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32})\.`)

// errorEnvelope 与 Flask 后端统一: 所有错误都返回 JSON 信封,
// 而不是 http.Error 的 text/plain.
type errorEnvelope struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
	Data    any    `json:"data"` // 恒为 null
}

// writeJSONError 写 JSON 错误信封 (Content-Type: application/json).
func writeJSONError(w http.ResponseWriter, code int, message string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(errorEnvelope{Code: code, Message: message, Data: nil})
}

// healthHandler: GET/HEAD /healthz, 供 main.py 启动时轮询.
// 其他方法返回 405 JSON, 并带 Allow: GET, HEAD.
func healthHandler(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet && r.Method != http.MethodHead {
		w.Header().Set("Allow", "GET, HEAD")
		writeJSONError(w, http.StatusMethodNotAllowed, "Method not allowed")
		return
	}
	w.Header().Set("Content-Type", "application/json")
	_, _ = w.Write([]byte(`{"status":"ok"}`))
}

// errContainment: 解析后路径落在媒体目录之外 (符号链接逃逸等).
var errContainment = fmt.Errorf("path escapes media directory")

// resolveMediaPath 把 URL 路径解析为媒体目录下的真实路径.
// 先把媒体目录本身解析为绝对路径并解符号链接, 再 Join + 解符号链接,
// 最后用 filepath.Rel 断言结果仍在目录内. 任何一步失败都返回错误:
// 不存在的文件返回 os.ErrNotExist 类错误 (调用方判 404),
// 逃逸返回 errContainment.
func resolveMediaPath(mediaDir, urlPath string) (string, error) {
	absDir, err := filepath.Abs(mediaDir)
	if err != nil {
		return "", err
	}
	absDir, err = filepath.EvalSymlinks(absDir)
	if err != nil {
		return "", err
	}
	// Clean 去掉 ".." 段; Join 后的前缀断言 (不是字符串 Contains "..")
	// 才是真正的穿越检查.
	joined := filepath.Join(absDir, filepath.Clean("/"+urlPath))
	resolved, err := filepath.EvalSymlinks(joined)
	if err != nil {
		return "", err
	}
	rel, err := filepath.Rel(absDir, resolved)
	if err != nil {
		return "", err
	}
	if rel == ".." || strings.HasPrefix(rel, ".."+string(os.PathSeparator)) {
		return "", errContainment
	}
	return resolved, nil
}

// parseByteRange 解析单段 "start-end" / "start-" / "-suffix".
// 返回 (start, length, ok); ok=false 表示语法错误, 调用方应忽略
// Range 头 (按 ServeContent 的行为回 200 全文).
func parseByteRange(spec string, size int64) (start, length int64, ok bool) {
	if spec == "" {
		return 0, 0, false
	}
	i := strings.IndexByte(spec, '-')
	if i < 0 {
		return 0, 0, false
	}
	startStr, endStr := spec[:i], spec[i+1:]
	if startStr == "" {
		// "-suffix": 取最后 suffix 字节.
		suffix, err := strconv.ParseInt(endStr, 10, 64)
		if err != nil || suffix < 0 {
			return 0, 0, false
		}
		if suffix > size {
			suffix = size
		}
		return size - suffix, suffix, true
	}
	start, err := strconv.ParseInt(startStr, 10, 64)
	if err != nil || start < 0 {
		return 0, 0, false
	}
	if endStr == "" {
		return start, size - start, true
	}
	end, err := strconv.ParseInt(endStr, 10, 64)
	if err != nil {
		return 0, 0, false
	}
	if end < start {
		// end < start 语法有效但无解: 按 ServeContent 的行为判 416,
		// 所以返回有效但长度为 0 的段 (调用方据此判不可满足)。
		return start, 0, true
	}
	if end >= size {
		end = size - 1
	}
	return start, end - start + 1, true
}

// rangeUnsatisfiable: Range 头语法有效, 但其中没有任何一段能被
// 满足 (如 start >= 文件大小). 这种情况下 ServeContent 会回 416
// text/plain, 我们提前拦截, 改回 JSON 416.
func rangeUnsatisfiable(rangeHeader string, size int64) bool {
	rest, ok := strings.CutPrefix(rangeHeader, "bytes=")
	if !ok || strings.TrimSpace(rest) == "" {
		return false
	}
	anyValid := false
	for _, spec := range strings.Split(rest, ",") {
		start, length, ok := parseByteRange(strings.TrimSpace(spec), size)
		if !ok {
			continue // 语法错误段: ServeContent 会忽略整个头, 回 200
		}
		anyValid = true
		if start < size && length > 0 {
			return false // 至少一段可满足
		}
	}
	return anyValid
}

// mediaHandler: 只允许 GET/HEAD, 拒绝目录穿越与符号链接逃逸,
// 设置缓存与弱 ETag. http.ServeContent 自带 Range 支持与
// Last-Modified/If-None-Match 处理, 视频可拖放.
// 注意: 错误一律走 JSON 信封; Cache-Control 只在成功路径设置.
func mediaHandler(mediaDir string) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			w.Header().Set("Allow", "GET, HEAD")
			writeJSONError(w, http.StatusMethodNotAllowed, "Method not allowed")
			return
		}
		full, err := resolveMediaPath(mediaDir, r.URL.Path)
		if err != nil {
			if err == errContainment {
				writeJSONError(w, http.StatusBadRequest, "Bad path")
				return
			}
			writeJSONError(w, http.StatusNotFound, "Not found")
			return
		}
		// 先 Open 再 fstat: 用已打开文件的元数据, 避免 Stat/Open
		// 之间的 TOCTOU (文件被替换后 size/modtime 对不上).
		f, err := os.Open(full)
		if err != nil {
			writeJSONError(w, http.StatusNotFound, "Not found")
			return
		}
		defer f.Close()
		info, err := f.Stat()
		if err != nil || info.IsDir() {
			writeJSONError(w, http.StatusNotFound, "Not found")
			return
		}
		if info.Size() > maxAssetBytes {
			writeJSONError(w, http.StatusRequestEntityTooLarge, "File too large")
			return
		}
		// 不可满足的 Range 由我们拦截, 回 JSON 416 (带 Content-Range),
		// 而不是让 ServeContent 回 text/plain 416.
		if rangeHeader := r.Header.Get("Range"); rangeHeader != "" && rangeUnsatisfiable(rangeHeader, info.Size()) {
			w.Header().Set("Content-Range", "bytes */"+strconv.FormatInt(info.Size(), 10))
			writeJSONError(w, http.StatusRequestedRangeNotSatisfiable, "Requested range not satisfiable")
			return
		}
		// 成功路径才设缓存: uuid 命名的上传图内容永不变, 加 immutable.
		cacheControl := "public, max-age=" + strconv.Itoa(cacheMaxAgeSeconds)
		if uuidNamePattern.MatchString(info.Name()) {
			cacheControl += ", immutable"
		}
		w.Header().Set("Cache-Control", cacheControl)
		// 弱 ETag: ServeContent 会用它处理 If-None-Match (回 304).
		w.Header().Set("ETag", fmt.Sprintf("W/\"%x-%x\"", info.Size(), info.ModTime().Unix()))
		http.ServeContent(w, r, info.Name(), info.ModTime(), f)
	})
}
