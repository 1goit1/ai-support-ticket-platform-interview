# API 路由清单

统一返回包裹格式：

```json
{
  "code": 0,
  "message": "success",
  "data": {}
}
```

除 `/health` 和 `/api/v1/auth/login` 外，其余接口都要求：

```text
Authorization: Bearer <token>
```

## 1. 健康检查

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/health` | 无 | `{"status":"ok"}` | 否 | 服务存活探针 |

## 2. 认证

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `POST` | `/api/v1/auth/login` | `username`, `password` | `access_token`, `token_type`, `role`, `username` | 否 | 登录并换取 JWT |
| `GET` | `/api/v1/auth/me` | 无 | `id`, `username`, `role` | 是 | 获取当前用户 |

## 3. 知识库

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `POST` | `/api/v1/documents/upload` | `multipart/form-data`：`file`, `title`, `doc_type` | 文档元数据 | 管理员 | 上传知识文档并触发解析、切分、入库 |
| `GET` | `/api/v1/documents` | 无 | 文档列表 | 管理员 | 查看文档与索引状态 |

## 4. 智能问答

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `POST` | `/api/v1/chat` | `question` | `conversation_id`, `answer`, `confidence`, `need_ticket`, `ticket_id`, `latency_ms`, `sources[]`, `guardrail` | 是 | 执行 RAG 问答、动态防护栏校验、必要时自动转人工 |

`guardrail` 结构：

```json
{
  "stage": "retrieval",
  "passed": false,
  "risk_level": "high",
  "action": "fallback_to_ticket",
  "reason": "retrieval_score_too_low",
  "message": "当前检索置信度较低，系统不会直接给出无依据结论，建议优先转人工处理。"
}
```

## 5. 用户反馈

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `POST` | `/api/v1/feedback` | `conversation_id`, `resolved`, `comment` | `feedback_id`, `ticket_id` | 是 | 记录“已解决/未解决”，未解决时创建或复用工单 |

## 6. 工单

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/v1/tickets/my` | 无 | 当前用户工单列表 | 是 | 普通用户查看自己的工单 |
| `GET` | `/api/v1/tickets` | 无 | 全部工单列表 | 管理员 | 管理员查看所有工单 |
| `GET` | `/api/v1/tickets/{ticket_id}` | `ticket_id` | 单个工单 | 是 | 查看工单详情 |
| `PATCH` | `/api/v1/tickets/{ticket_id}` | `status`, `priority`, `category` | 更新后的工单 | 管理员 | 修改工单状态、优先级、分类 |
| `POST` | `/api/v1/tickets/{ticket_id}/reply` | `reply`, `status` | 更新后的工单 | 管理员 | 人工回复并同步更新状态 |

## 7. 指标

| 方法 | 路径 | 参数 | 返回值 | 登录要求 | 业务作用 |
| --- | --- | --- | --- | --- | --- |
| `GET` | `/api/v1/metrics/overview` | 无 | `total_conversations`, `total_tickets`, `resolved_tickets`, `ai_resolve_rate`, `transfer_rate`, `ticket_resolve_rate`, `knowledge_hit_rate`, `avg_latency_ms` | 管理员 | 查看 AI 闭环运营指标 |
