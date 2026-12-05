import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 后端各服务在本机的端口。前端通过 /api/<service> 前缀做同源反向代理，
// 浏览器只需访问前端一个端口；局域网设备访问前端时也不会因为
// baseURL 写死 127.0.0.1 而把请求发到自己身上，同时天然避开 CORS。
const backendPorts: Record<string, number> = {
  user: 8001,
  agent: 8002,
  resource: 8003,
  evaluation: 8004,
  teacher: 8005,
  system: 8006,
}

const backendProxy = Object.fromEntries(
  Object.entries(backendPorts).map(([name, port]) => [
    `/api/${name}`,
    {
      target: `http://127.0.0.1:${port}`,
      changeOrigin: true,
      // /api/user/users/login -> /users/login（去掉服务前缀后再转发）
      rewrite: (path: string) => path.replace(new RegExp(`^/api/${name}(?=/|$)`), ''),
    },
  ]),
)

export default defineConfig({
  plugins: [vue()],
  server: {
    // 监听所有网卡，局域网设备可用 http://<本机IP>:5175 访问
    host: process.env.FRONTEND_HOST || '0.0.0.0',
    port: Number(process.env.FRONTEND_PORT || 5175),
    // Vite 6.0.9+ 默认拦截非 localhost 的 Host，dev 环境放行以便局域网访问
    allowedHosts: true,
    proxy: backendProxy,
  },
})
