# Hy-MT 翻译服务部署文档

基于 [Hy-MT1.5-1.8B-2bit](https://huggingface.co/tencent/Hy-MT1.5-1.8B-2bit) 模型的本地翻译服务，提供 `POST /translate` 专业翻译接口。

> **重要提示**：该模型架构为 `hunyuan-dense`，**不兼容 llama.cpp**。本项目使用 **vLLM** 作为推理引擎，原生支持 PyTorch 格式的模型权重。

---

## 环境要求

| 组件 | 版本/要求 | 说明 |
|------|-----------|------|
| Docker | 20.10+ | 容器运行时 |
| Docker Compose | 2.0+ | 编排工具 |
| NVIDIA Driver | 470+ | GPU 加速（强烈推荐） |
| NVIDIA Container Toolkit | 已安装 | GPU 透传（强烈推荐） |
| 磁盘空间 | 15GB+ | 模型 3.4GB + vLLM 镜像 8GB+ |

> **CPU 也可运行**：但 1.8B 模型 PyTorch 权重约 3.4GB，CPU 推理速度慢，仅适合测试。
> **强烈推荐使用 GPU 机器部署**。

---

## 模型架构兼容性说明

| 版本 | 格式 | 兼容 llama.cpp | 兼容 vLLM | 推荐 |
|------|------|----------------|-----------|------|
| `tencent/Hy-MT1.5-1.8B-2bit` | PyTorch (safetensors) | ❌ 否 | ✅ 是 | ✅ 是 |
| `AngelSlim/Hy-MT1.5-1.8B-2bit-GGUF` | GGUF | ❌ 否 | ❌ 否 | ❌ 否 |

> 经实际验证，两个版本均无法在 llama.cpp 中加载，因为 `hunyuan-dense` 架构不被支持。
> 本项目已切换为 **vLLM 方案**，直接加载 PyTorch 格式权重。

---

## 目录结构

```
hy-mt-deploy/
├── docker-compose.yml          # 服务编排
├── vllm/
│   ├── Dockerfile              # vLLM 镜像构建
│   └── entrypoint.sh           # 动态 GPU 检测入口
├── gateway/
│   ├── Dockerfile              # FastAPI 网关镜像构建
│   ├── main.py                 # 翻译网关服务
│   └── requirements.txt        # Python 依赖
└── README.md                   # 本文档
```

> 无需手动下载模型。vLLM 服务启动时会自动从 HuggingFace 拉取 `tencent/Hy-MT1.5-1.8B-2bit`。

---

## 快速开始

### 1. 设置 HuggingFace Token（可选但推荐）

如果模型需要授权下载：

```bash
export HF_TOKEN=your_huggingface_token
```

### 2. 启动服务

```bash
cd hy-mt-deploy
docker compose up -d --build
```

> 首次启动会自动下载模型文件（约 3.4GB），请确保网络稳定。

### 3. 查看日志

```bash
# 查看模型加载进度
docker compose logs -f hy-mt-api

# 查看网关日志
docker compose logs -f translate-gateway
```

当看到 `Uvicorn running` 和模型加载完成提示时，服务已就绪。

### 4. 测试翻译

```bash
# 中译英
curl -X POST http://localhost:8000/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"今天天气很好","source_lang":"zh","target_lang":"en"}'

# 英译中
curl -X POST http://localhost:8000/translate \
  -H "Content-Type: application/json" \
  -d '{"text":"The weather is nice today.","source_lang":"en","target_lang":"zh"}'
```

---

## 配置说明

### vLLM 服务 (`hy-mt-api`)

通过环境变量配置：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `MODEL_ID` | `/models/Hy-MT1.5-1.8B-2bit` | 模型标识或本地路径 |
| `DTYPE` | `bfloat16` | 数据类型：`bfloat16`、`float16`、`auto` |
| `MAX_MODEL_LEN` | `4096` | 最大上下文长度 |
| `TENSOR_PARALLEL_SIZE` | `1` | 张量并行数 |
| `GPU_MEMORY_UTILIZATION` | `0.85` | GPU 显存利用率上限 |
| `EXTRA_ARGS` | `""` | 额外启动参数 |

GPU 检测由 `entrypoint.sh` **自动处理**。

### 网关服务 (`translate-gateway`)

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `LLAMA_URL` | `http://hy-mt-api:8000/v1/chat/completions` | vLLM 后端地址 |

---

## API 文档

### POST /translate

翻译接口。

**请求体：**

```json
{
  "text": "今天天气很好",
  "source_lang": "zh",
  "target_lang": "en"
}
```

| 字段 | 类型 | 必填 | 可选值 | 说明 |
|------|------|------|--------|------|
| `text` | string | 是 | - | 待翻译文本 |
| `source_lang` | string | 否 | `auto`, `zh`, `en` | 源语言，默认 `auto` |
| `target_lang` | string | 是 | `zh`, `en` | 目标语言 |

**响应体：**

```json
{
  "translation": "The weather is nice today.",
  "source_lang": "zh",
  "target_lang": "en"
}
```

### GET /health

健康检查，同时探测上游 vLLM 可用性。

**正常响应：**

```json
{
  "status": "ok",
  "upstream": "reachable"
}
```

### GET /docs

FastAPI 自动生成的交互式 API 文档（Swagger UI）。

---

## 日志管理

```bash
# 查看全部服务日志
docker compose logs -f

# 查看指定服务日志
docker compose logs -f hy-mt-api
docker compose logs -f translate-gateway

# 查看最近 100 行
docker compose logs --tail 100 hy-mt-api
```

日志默认启用 JSON 格式轮转，单文件上限 10MB，保留 3 个历史文件。

---

## 故障排查

| 现象 | 排查步骤 |
|------|----------|
| 模型下载失败 | 检查网络连接；确认 HuggingFace 可访问；如需代理设置 `HTTPS_PROXY` |
| `hy-mt-api` 反复重启 | 查看 `docker compose logs hy-mt-api`，检查显存/内存是否充足 |
| GPU 未生效 | 确认 NVIDIA Container Toolkit 已安装；运行 `docker run --rm --gpus all nvidia/cuda:12.0-base nvidia-smi` 测试 |
| 网关返回 503 | vLLM 服务尚未就绪，等待模型加载完成 |
| 翻译质量差 | 确认 system prompt 已生效；降低 `temperature` 至 0 |
| OOM 错误 | 减小 `MAX_MODEL_LEN` 或 `GPU_MEMORY_UTILIZATION` |

---

## GPU 动态检测逻辑

- 容器启动时运行 `entrypoint.sh`
- 检测 `nvidia-smi` 是否存在
- 读取 GPU 显存大小
- 自动配置 vLLM GPU 参数
- 无 GPU 时自动降级为 CPU 推理

---

## 更新维护

### 更新模型

```bash
# 停止服务
docker compose down

# 删除旧模型缓存（如需）
rm -rf ~/.cache/huggingface/hub/models--tencent--Hy-MT1.5-1.8B-2bit

# 重启
docker compose up -d
```

### 更新服务代码

```bash
# 重新构建镜像
docker compose up -d --build
```

### 停止服务

```bash
docker compose down
```

---

## 注意事项

- 服务端口默认绑定 `127.0.0.1`，仅本机可访问。如需外网访问，修改 `docker-compose.yml` 端口映射为 `"8000:8000"`。
- vLLM 首次启动会自动下载模型文件（约 3.4GB），建议提前下载好挂载到容器内。
- 生产环境建议在前置反向代理（Nginx/Caddy）上配置 HTTPS。
- 由于模型架构为 `hunyuan-dense`，**请勿使用 llama.cpp 方案**，无法加载。

---

## 安全部署

### API 认证

网关支持通过环境变量 `API_KEY` 启用 API Key 认证：

```bash
# .env
API_KEY=your-secret-api-key
```

未设置 `API_KEY` 时接口开放（仅建议本地开发使用）。启用后，每次请求需携带 Header：

```bash
curl -X POST http://localhost:8000/translate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-secret-api-key" \
  -d '{"text":"hello","source_lang":"en","target_lang":"zh"}'
```

### 生产环境建议

1. **使用 `.env` 文件管理密钥**，不要直接写入 `docker-compose.yml`
2. **端口绑定**：默认仅监听 `127.0.0.1`，如需外网访问务必前置 HTTPS 代理
3. **反向代理配置**（Nginx 示例）：

```nginx
server {
    listen 443 ssl http2;
    server_name translate.yourdomain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

4. **防火墙**：仅开放 443 端口，关闭 8000/8080 外部访问
5. **日志审查**：定期检查翻译网关日志，监控异常调用
