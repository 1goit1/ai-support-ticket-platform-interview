# 数据库结构说明

当前项目使用 PostgreSQL，核心表共 7 张。`Base.metadata.create_all()` 负责建表，`backend/app/db/schema_sync.py` 负责对旧库做轻量字段补齐。

## 表关系概览

```text
users 1 --- n conversations
users 1 --- n tickets
documents 1 --- n knowledge_chunks
conversations 1 --- n retrieval_logs
conversations 1 --- n feedback_logs
conversations 1 --- 0..1 tickets
```

## 1. users

作用：保存普通用户和管理员账号。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 用户主键 |
| `username` | varchar(64), unique | 登录名 |
| `password_hash` | varchar(255) | 密码哈希 |
| `role` | varchar(16) | `user` / `admin` |
| `created_at` | datetime | 创建时间 |

## 2. documents

作用：保存知识文档元数据。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 文档主键 |
| `title` | varchar(255) | 文档标题 |
| `file_name` | varchar(255) | 原始文件名 |
| `file_path` | varchar(500) | 文件存储路径 |
| `doc_type` | varchar(32) | `faq` / `manual` / `policy` / `repair` |
| `status` | varchar(32) | `pending` / `indexed` / `failed` |
| `uploaded_by` | integer | 上传人 ID |
| `created_at` | datetime | 创建时间 |

## 3. knowledge_chunks

作用：保存切分后的知识片段及对应向量 ID。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 片段主键 |
| `document_id` | integer, FK | 所属文档 |
| `content` | text | 片段正文 |
| `vector_id` | varchar(80), unique | Chroma 向量 ID |
| `chunk_index` | integer | 在原文中的切分顺序 |
| `created_at` | datetime | 创建时间 |

## 4. conversations

作用：保存一次问答请求的主记录，同时承载动态防护栏的审计结果。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 会话主键 |
| `user_id` | integer, FK | 提问用户 |
| `question` | text | 用户问题 |
| `ai_answer` | text | AI 答复 |
| `confidence` | numeric(5,4) | 当前回答的最高相似度 |
| `latency_ms` | integer | 后端处理耗时 |
| `guardrail_stage` | varchar(32) | 命中的防护栏阶段，如 `input` / `retrieval` / `output` / `ticket` |
| `guardrail_action` | varchar(32) | 防护栏动作，如 `allow` / `caution` / `fallback_to_ticket` |
| `guardrail_reason` | varchar(64) | 命中原因，如 `retrieval_score_too_low` |
| `guardrail_risk_level` | varchar(16) | `low` / `medium` / `high` |
| `created_at` | datetime | 创建时间 |

## 5. retrieval_logs

作用：记录一次问答命中的知识片段和检索上下文。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 日志主键 |
| `conversation_id` | integer, FK | 所属会话 |
| `chunk_id` | integer, FK | 当前命中的知识片段 |
| `query` | text | 原始问题 |
| `top_k` | integer | 当前检索的召回数量 |
| `source_ids` | text | 命中片段 ID 列表，JSON 字符串 |
| `scores` | text | 命中分数列表，JSON 字符串 |
| `embedding_provider` | varchar(32) | 实际使用的 embedding provider，如 `dashscope` / `hash_fallback` |
| `latency_ms` | integer | 本次问答整体耗时 |
| `score` | numeric(6,4) | 当前片段相似度 |
| `rank` | integer | 当前片段排名 |
| `created_at` | datetime | 创建时间 |

## 6. feedback_logs

作用：记录用户对 AI 回答“已解决 / 未解决”的反馈。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 反馈主键 |
| `conversation_id` | integer, FK | 对应会话 |
| `user_id` | integer, FK | 反馈用户 |
| `resolved` | boolean | 是否已解决 |
| `comment` | text, nullable | 补充说明 |
| `created_at` | datetime | 创建时间 |

## 7. tickets

作用：保存转人工后的售后工单。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | integer, PK | 工单主键 |
| `user_id` | integer, FK | 提单用户 |
| `conversation_id` | integer, FK | 来源会话 |
| `title` | varchar(255) | 工单标题，默认取问题前 60 个字符 |
| `description` | text | 工单描述 |
| `ai_answer` | text | AI 初始答复快照 |
| `category` | varchar(32) | 如 `wifi` / `charging` / `water` / `warranty` |
| `priority` | varchar(16) | `low` / `medium` / `high` |
| `status` | varchar(32) | `pending` / `processing` / `resolved` / `closed` |
| `admin_reply` | text, nullable | 管理员回复 |
| `created_at` | datetime | 创建时间 |
| `updated_at` | datetime | 更新时间 |
