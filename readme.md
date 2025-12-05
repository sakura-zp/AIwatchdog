[English](readme_en.md) | 中文

# 智能视频监控预警系统

## 项目概览

本系统是一套“实时监控 + 异常预警 + 历史问答”的一体化方案：
- 右侧实时视频画面通过 WebSocket 推送 JPEG 帧渲染
- 左侧预警面板实时接收异常告警并可查看对应“异常视频片段”
- 可选的 RAG 问答支持就“历史监控内容”进行检索式回答

系统以简单可用为目标，支持本地文件与 RTSP 流，提示词可按业务场景自由调整。

## 系统流程

### 1. 视频处理流程
```mermaid
graph LR
    A[视频输入源] --> B[视频处理器]
    B -->|视频帧| C[帧缓冲区]
    C -->|批量帧| D[多模态分析器]
    D -->|分析| E[内容描述生成]
    E -->|描述文本| F[异常行为检测]
    F -->|检测结果| G{异常判断}
```

### 2. 预警服务流程
```mermaid
graph TB
    G{异常判断} -->|是| H[预警服务]
    G -->|否| I[历史记录存储]
    
    H -->|WebSocket| J[客户端推送]
    H -->|触发| K[异常视频保存]
    H -->|触发| L[异常截图保存]
    
    I -->|定期| M[历史内容总结]
```

### 3. RAG系统流程（可选）
```mermaid
graph TB
    E[内容描述生成] -->|文本向量化| V[向量数据库]
    H[预警服务] -->|预警信息| V
    M[历史总结] -->|总结文本| V
    
    X[用户查询] -->|向量化| Y[相似度检索]
    Y -->|结果| Z[智能问答]
```

## 功能与组件

- **实时视频处理**：本地/RTSP 视频源，缓冲滑窗，定时触发分析
- **异常检测与推送**：多模态描述 + 文本模型判定，告警通过 WebSocket 推送
- **异常片段留存**：自动生成 `video_warning/waring_时间戳.mp4` 与截图文件
- **前端大屏**：`index.html` 左侧告警 + 问答，右侧实时画面与异常片段列表
- **RAG 历史问答（可选）**：将“监控描述”向量化入库，按问题检索相关记录并生成答案

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
# 如需启用 RAG（方案A：本地向量库），再安装：
pip install chromadb sentence-transformers
```
- 在 `config.py` 配置 API 地址与密钥（Qwen-VL / 文本模型）
- 根据场景调整 `prompt.py` 提示词

### 2. 启动后端
```bash
python video_server.py --video_source "./测试视频/1.mp4"
# 或 RTSP：python video_server.py --video_source "rtsp://..."
```
- 预警 WebSocket：`ws://localhost:16532/alerts`
- 视频流 WebSocket：`ws://localhost:16532/video_feed`

### 3. 打开前端页面
- 直接双击 `index.html` 或在浏览器输入 `file:///.../index.html`
- 左侧：实时预警 + RAG 问答；右侧：实时画面 + 异常视频片段

### 4. 输出目录
- 异常视频：`video_warning/`
- 历史描述（未启用 RAG 时）：`video_histroy_info.txt`
- 日志：`code.log`

## RAG 工作原理与配置（方案A：本地向量库）

RAG（Retrieval-Augmented Generation）在本项目中的职责：
- 将“每次分析得到的监控描述”写入本地向量库
- 用户提问时，语义检索 Top-K 相关记录，交给文本模型生成答案

### 1) 组件与接口
- 向量库引擎：`rag_engine.py`（ChromaDB + SentenceTransformer）
- 嵌入模型：`paraphrase-multilingual-MiniLM-L12-v2`（轻量中文/多语）
- 写入位置：`MultiModalAnalyzer.analyze()` 在得到 `alert` 后调用 `rag_engine.add_record`
- 问答接口：`POST /api/rag/query`（`video_server.py`）
  - 请求：`{"question":"今天有哪些异常？","top_k":3}`
  - 响应：`{"answer":"...","sources":[{timestamp, similarity, text}],"total_records":N}`

### 2) 启用步骤
- 在 `config.py` 将 `RAGConfig.ENABLE_RAG = True`
- 安装依赖：`pip install chromadb sentence-transformers`
- 启动服务，等待分析触发，终端会出现“✅ 记录已保存到RAG向量库”日志
- 前端 `index.html` 左侧问答框发起提问，后端日志会打印 `[RAG] 收到查询` 与检索条数

### 3) 数据存储位置
- 本地向量库持久化目录：`./chroma_db/`
- 异常视频与截图：`./video_warning/`

---

## 如何更换为“正式向量数据库”和“更强嵌入模型”（生产建议）

以下给出最简替换路径，满足大规模数据与更高检索质量：

### A. 替换向量数据库（Milvus 或 Qdrant）
1. 部署服务（示例以 Milvus 为例）：
   - Docker 快速部署（参考官方文档），启动后获取 `host:port`
2. 安装 Python SDK：
   ```bash
   pip install pymilvus
   ```
3. 修改 `rag_engine.py`：
   - 将 `chromadb.PersistentClient(...)` 替换为 Milvus 客户端连接
   - 使用集合/分区创建，改写 `add_record()` 与 `search()` 逻辑为 Milvus 的 `insert`/`search`
   - 向量维度取决于嵌入模型（例如 768 或 1024），需与集合 schema 一致
4. 迁移数据：
   - 重新向量化历史 `video_histroy_info.txt`，批量写入 Milvus
   - 或从 `chroma_db` 读取文本，批量生成向量后写入

### B. 替换嵌入模型（推荐 bge-m3 或 m3e-base）
1. 安装模型依赖：
   ```bash
   pip install sentence-transformers
   ```
2. 修改 `rag_engine.py`：
   - 将 `SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')`
   - 替换为 `SentenceTransformer('BAAI/bge-m3')` 或 `moka-ai/m3e-base`
3. 重新入库：
   - 不同嵌入模型的向量维度不同，需清理旧向量并用新模型重建索引

### C. 接口保持不变
- 前端与后端的问答接口仍使用 `POST /api/rag/query`
- 仅内部 `rag_engine` 的存储与检索实现发生变化，业务无感知

> 提示：生产环境请关闭热重载（`ServerConfig.RELOAD=False`），并将向量库与异常视频目录从代码监听中剥离。