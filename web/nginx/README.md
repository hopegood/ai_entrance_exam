## 用 Nginx 跑起前端（Windows）

本目录的 `default.conf` 已包含 SPA 的 `try_files` 回退，避免刷新路由 404。

### 方式 A（推荐）：Docker + Nginx

1. 先把 Docker Desktop 启动起来（确保 Linux engine 可用）。
2. 在 `d:/cursor/ai_look/web` 执行：

```bash
npm run build
docker run --rm -p 8080:80 ^
  -v "%CD%/dist:/usr/share/nginx/html:ro" ^
  -v "%CD%/nginx/default.conf:/etc/nginx/conf.d/default.conf:ro" ^
  nginx:alpine
```

然后访问 `http://localhost:8080`。

### 方式 B：本机安装 Nginx

你可以用 `scoop` 或 `choco` 安装 Nginx，然后把 `web/dist` 指向 Nginx 的 `html`，并将本目录的 `default.conf` 放到 Nginx 的 `conf.d/` 里。

