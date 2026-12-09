// middleware.go: gzip 压缩与请求日志中间件.
package media

import (
	"compress/gzip"
	"io"
	"log"
	"net/http"
	"strconv"
	"strings"
	"time"
)

// acceptsGzip 严格解析 Accept-Encoding: 按逗号分 token,
// 只认 token 恰好是 "gzip" (x-gzip 不算), 且 q=0 表示拒绝.
// "*" 通配符在 q>0 时也接受 gzip.
func acceptsGzip(r *http.Request) bool {
	for _, part := range strings.Split(r.Header.Get("Accept-Encoding"), ",") {
		part = strings.TrimSpace(part)
		if part == "" {
			continue
		}
		token := part
		q := 1.0
		if i := strings.IndexByte(part, ';'); i >= 0 {
			token = strings.TrimSpace(part[:i])
			for _, param := range strings.Split(part[i+1:], ";") {
				param = strings.TrimSpace(param)
				if v, ok := strings.CutPrefix(param, "q="); ok {
					if f, err := strconv.ParseFloat(v, 64); err == nil {
						q = f
					}
				}
			}
		}
		if q == 0 {
			continue
		}
		if token == "gzip" || token == "*" {
			return true
		}
	}
	return false
}

// isCompressibleType: 只压缩文本类 Content-Type. 视频/图片/字体等
// 已压缩格式不在此列, 不做二次压缩. 按 Content-Type 判断,
// 而不是按 URL 后缀 (后缀表永远列不全).
func isCompressibleType(contentType string) bool {
	mediaType := strings.ToLower(strings.TrimSpace(strings.SplitN(contentType, ";", 2)[0]))
	if strings.HasPrefix(mediaType, "text/") {
		return true
	}
	if strings.HasSuffix(mediaType, "+json") || strings.HasSuffix(mediaType, "+xml") {
		return true
	}
	switch mediaType {
	case "application/json", "application/javascript", "application/xml":
		return true
	}
	return false
}

// gzipResponseWriter 惰性 gzip: 是否压缩在 WriteHeader 时才决定,
// 因为 Content-Type 与状态码只有 handler 跑完才知道.
// - 206/416/304/204: 不压缩 (Range 分片与条件请求必须原样回传,
//   否则 Content-Length 与分片边界全错).
// - Content-Type 不可压缩: 不压缩.
// - 压缩时删掉 handler 已设的 Content-Length (gzip 后长度未知),
//   再设 Content-Encoding: gzip.
type gzipResponseWriter struct {
	http.ResponseWriter
	writer      *gzip.Writer
	gzipping    bool
	wroteHeader bool
}

func (w *gzipResponseWriter) WriteHeader(code int) {
	if w.wroteHeader {
		return
	}
	w.wroteHeader = true
	switch code {
	case http.StatusNoContent, http.StatusNotModified,
		http.StatusPartialContent, http.StatusRequestedRangeNotSatisfiable:
		w.ResponseWriter.WriteHeader(code)
		return
	}
	if !isCompressibleType(w.Header().Get("Content-Type")) {
		w.ResponseWriter.WriteHeader(code)
		return
	}
	w.Header().Set("Content-Encoding", "gzip")
	w.Header().Add("Vary", "Accept-Encoding")
	w.Header().Del("Content-Length")
	w.writer = gzip.NewWriter(w.ResponseWriter)
	w.gzipping = true
	w.ResponseWriter.WriteHeader(code)
}

func (w *gzipResponseWriter) Write(b []byte) (int, error) {
	if !w.wroteHeader {
		w.WriteHeader(http.StatusOK)
	}
	if w.gzipping {
		return w.writer.Write(b)
	}
	return w.ResponseWriter.Write(b)
}

// Flush 把 gzip 流刷到底层, 再刷底层 (ServeContent 不用,
// 但 handler 若显式 Flush, 行为必须与直通一致).
func (w *gzipResponseWriter) Flush() {
	if w.gzipping {
		_ = w.writer.Flush()
	}
	if f, ok := w.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
}

// ReadFrom: 未压缩时透传到底层 (零拷贝路径不断);
// 压缩时经 Write 走 gzip, 不能直接把原文交给底层.
func (w *gzipResponseWriter) ReadFrom(src io.Reader) (int64, error) {
	if w.gzipping {
		return io.Copy(w, src)
	}
	if rf, ok := w.ResponseWriter.(io.ReaderFrom); ok {
		return rf.ReadFrom(src)
	}
	return io.Copy(w.ResponseWriter, src)
}

// close 结束 gzip 流 (只在真正压缩过时调用).
func (w *gzipResponseWriter) close() error {
	if w.gzipping {
		return w.writer.Close()
	}
	return nil
}

// gzipMiddleware 对可压缩类型启用 gzip.
// 以下情况一律直通, 不压缩:
// - 客户端不接受 gzip (严格解析 Accept-Encoding, 见 acceptsGzip);
// - HEAD 请求 (无 body, 压缩会让 Content-Length 对不上);
// - 带 Range 头的请求 (206 分片 + gzip 会损坏分片与 Content-Length).
func gzipMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodHead || r.Header.Get("Range") != "" || !acceptsGzip(r) {
			next.ServeHTTP(w, r)
			return
		}
		gw := &gzipResponseWriter{ResponseWriter: w}
		next.ServeHTTP(gw, r)
		_ = gw.close()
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

// Flush/ReadFrom 透传: 让 gzip 层与 ServeContent 的零拷贝路径不断.
func (r *statusRecorder) Flush() {
	if f, ok := r.ResponseWriter.(http.Flusher); ok {
		f.Flush()
	}
}

func (r *statusRecorder) ReadFrom(src io.Reader) (int64, error) {
	if rf, ok := r.ResponseWriter.(io.ReaderFrom); ok {
		return rf.ReadFrom(src)
	}
	return io.Copy(r.ResponseWriter, src)
}

func loggingMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		rec := &statusRecorder{ResponseWriter: w, status: http.StatusOK}
		next.ServeHTTP(rec, r)
		// %q 转义路径: 防止路径里的控制字符 (如换行) 注入日志.
		log.Printf("%s %q %d %s", r.Method, r.URL.Path, rec.status, time.Since(start))
	})
}
