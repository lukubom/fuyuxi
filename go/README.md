# go

## 构建

```bash
go -C go build -o ../bin/media-server .
```

## 运行

```bash
GO_MEDIA_PORT=8081 GO_MEDIA_DIR=web/assets ./bin/media-server
```

## 检查

```bash
curl http://127.0.0.1:8081/healthz
curl -r 0-1023 http://127.0.0.1:8081/home-seg1.mp4 -o /tmp/part.mp4
```

## 验证

```bash
gofmt -l go/
go -C go vet ./...
go -C go test ./...
```
