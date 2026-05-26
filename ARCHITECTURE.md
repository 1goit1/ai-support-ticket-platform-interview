# 架构设计文档

## 1. 技术栈选择

| 模块 | 技术 | 选择原因 |
|---|---|---|
| 前端 | React + Vite + TypeScript | 轻量、开发快，比 Streamlit 更接近正式前端项目 |
| UI | Ant Design | 适合后台表格、表单、状态标签，减少样式成本 |
| 后端 | FastAPI | 适合 Python AI 应用，接口文档自动生成 |
| ORM | SQLAlchemy 2.x | Python Web 项目常用，便于维护数据模型 |
| 数据库 | PostgreSQL | 适合保存业务数据，也方便后续扩展 pgvector |
| 向量库 | ChromaDB | 本地持久化简单，适合个人项目 MVP |
| Agent 框架 | LangChain | 将知识库检索封装为工具调用，保留可控的售后业务编排 |
| 大模型 | 通义千问 qwen3.5-plus | 用户已有 API 配置，接入成本低 |
| 鉴权 | JWT | 能满足第一版用户和管理员角色区分 |
| 部署 | Docker Compose | 一键启动前端、后端、数据库，适合演示 |

## 2. 总体架构

```text
React 前端
  ↓ REST API
FastAPI 后端
  ↓
PostgreSQL：用户、文档、会话、工单、反馈、指标
ChromaDB：知识片段向量索引
LangChain Agent：调用知识库检索工具并组织答复
  ↓
DashScope：qwen3.5-plus
```

第一版采用轻量前后端分离单体架构，不拆微服务，不引入 Redis/Celery。

## 3. 项目目录结构

```text
ai-support-ticket-platform/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── agents/
│   │   ├── rag/
│   │   ├── llm/
│   │   └── utils/
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── types/
│   │   └── router/
│   ├── package.json
│   └── Dockerfile
├── data/
│   ├── uploads/
│   └── chroma/
├── README.md
├── PRD.md
├── ARCHITECTURE.md
├── docker-compose.yml
└── .env.example
```

## 4. 核心模块说明

### 4.1 auth

- 用户登录。
- JWT 生成和校验。
- 当前用户信息读取。
- 基础角色判断。

### 4.2 documents

- 上传知识文档。
- 解析 TXT、Markdown、PDF。
- 文本切分。
- 写入 Chroma 向量库。
- 保存文档和知识片段元数据。

### 4.3 chat

- 接收用户问题。
- 先执行输入防护栏，拦截敏感、越权、业务绕过和高风险安全问题。
- 调用 LangChain Agent，通过工具检索知识库。
- 调用通义千问生成答复。
- 执行检索、输出和工单防护栏。
- 保存会话、检索日志和耗时。
- 返回答案、置信度、来源。

### 4.3.1 agents

- 封装 LangChain 工具调用流程。
- `retrieve_support_knowledge` 工具负责基于 Chroma 召回 Top-K 知识片段。
- Agent 负责基于检索证据组织答案草稿。
- 建单、低置信度兜底和高风险拦截仍由 `services/` 中的代码规则控制。

### 4.4 feedback

- 保存用户反馈。
- 未解决时自动创建工单。

### 4.5 tickets

- 用户查看自己的工单。
- 管理员查看全部工单。
- 管理员回复工单。
- 管理员更新工单状态。

### 4.6 metrics

- 汇总会话、工单、反馈和检索日志。
- 输出基础运营指标。

## 5. 数据模型设计

第一版保留 7 张核心表。

### users

```text
id
username
password_hash
role          # user / admin
created_at
```

### documents

```text
id
title
file_name
file_path
doc_type      # faq / manual / policy / repair
status        # pending / indexed / failed
uploaded_by
created_at
```

### knowledge_chunks

```text
id
document_id
content
vector_id
chunk_index
created_at
```

### conversations

```text
id
user_id
question
ai_answer
confidence
latency_ms
created_at
```

### retrieval_logs

```text
id
conversation_id
chunk_id
score
rank
created_at
```

### feedback_logs

```text
id
conversation_id
user_id
resolved
comment
created_at
```

### tickets

```text
id
user_id
conversation_id
title
description
ai_answer
category
priority
status
admin_reply
created_at
updated_at
```

## 6. 代码规范

### 后端

- API 层只处理请求和响应。
- 业务逻辑放在 `services/`。
- 数据模型放在 `models/`。
- 请求和响应结构放在 `schemas/`。
- Agent 工具编排放在 `agents/`。
- RAG 相关逻辑放在 `rag/`。
- 大模型调用封装在 `llm/`。
- 所有配置从环境变量读取。
- 不在代码中硬编码 API Key。
- 接口统一返回：

```json
{
  "code": 0,
  "message": "success",
  "data": {}
}
```

### 前端

- 页面放在 `pages/`。
- 通用组件放在 `components/`。
- API 请求统一封装在 `api/`。
- 类型定义放在 `types/`。
- 管理后台优先使用 Ant Design 的表格、表单、标签和弹窗。
- 页面以业务操作为主，不做营销型首页。

### 文档维护

如果后续调整技术栈、目录结构、数据模型或核心流程，需要同步更新 `README.md`、`PRD.md` 和 `ARCHITECTURE.md`。
