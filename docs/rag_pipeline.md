# RAG 链路说明

本文档描述当前项目从文档上传到 Agent 工具调用、问答生成、来源追溯、动态防护栏和工单流转的完整链路。

## 1. 文档上传与入库

入口接口：`POST /api/v1/documents/upload`

对应实现：

- `backend/app/api/v1/documents.py`
- `backend/app/services/document_service.py`

处理步骤：

1. 管理员上传 `txt / md / markdown / pdf` 文件
2. 后端校验文件后缀是否合法
3. 文件保存到 `UPLOAD_DIR`
4. 创建一条 `documents` 记录，初始状态为 `pending`
5. 调用 `parse_document()` 提取纯文本内容
6. 调用 `split_text()` 将文档切分为多个知识片段
7. 每个片段写入 `knowledge_chunks`，并生成唯一 `vector_id`
8. 调用 `SupportVectorStore.add_chunks()` 生成向量并写入 Chroma
9. 全部成功后将文档状态更新为 `indexed`，失败则标记为 `failed`

## 2. 文本切分

对应实现：`backend/app/rag/splitter.py`

目标：

- 控制 chunk 长度，适合向量检索
- 尽量保持步骤和语义完整，避免关键故障说明被切散

切分后的内容会同时保存到：

- PostgreSQL：`knowledge_chunks.content`
- Chroma：`documents` + `metadatas`

## 3. Embedding 与向量入库

对应实现：`backend/app/rag/vector_store.py`

当前支持两类 provider：

1. `DashScopeEmbeddingProvider`
2. `HashEmbeddingProvider`

默认策略：

- `EMBEDDING_PROVIDER=dashscope` 时，优先使用 DashScope 真实语义向量
- 如果缺少 `DASHSCOPE_API_KEY` 或请求失败，且 `EMBEDDING_FALLBACK_TO_HASH=true`，则退回 hash embedding

入库行为：

- 文档片段使用 `text_type="document"`
- query 使用 `text_type="query"`
- Chroma collection 使用 `cosine` 距离

## 4. 用户提问与 Top-K 检索

入口接口：`POST /api/v1/chat`

对应实现：

- `backend/app/services/chat_service.py`
- `backend/app/agents/support_agent.py`

当前召回策略：

```text
DashScope Embedding / hash fallback
        ↓
LangChain Agent 调用 retrieve_support_knowledge 工具
        ↓
Chroma cosine 相似度检索
        ↓
Top-K = 8
```

处理步骤：

1. 用户提交 `question`
2. 系统先执行输入防护栏校验
3. 通过后进入 `SupportAgent`
4. Agent 通过 LangChain `StructuredTool` 调用 `retrieve_support_knowledge`
5. 工具内部调用 `SupportVectorStore.query(question, top_k=8)`
6. Chroma 返回 `vector_id / score / rank`
7. 后端根据 `vector_id` 回查 `knowledge_chunks`
8. 组装 `sources[]` 和 `contexts[]`

## 5. 动态防护栏

对应实现：`backend/app/services/guardrail_service.py`

当前防护栏分为四层：

### 5.1 输入防护栏

负责拦截：

- 空问题
- 过长问题
- 敏感请求（如 API key、数据库、管理员密码）
- 业务流程绕过请求（如绕过保修流程、跳过审核）
- 高风险安全问题（如电池鼓包、电池漏液）
- 过于模糊的问题（如“它坏了怎么办”）

### 5.2 检索防护栏

负责判断检索结果是否足以支撑回答：

- 未命中知识片段
- 最高相似度过低
- 最高相似度处于边界区间时，切换为谨慎答复

当前阈值：

```text
low_confidence_threshold = 0.45
caution_confidence_threshold = 0.65
```

### 5.3 输出防护栏

负责控制回答内容：

- 回答缺少来源时，不允许给无依据结论
- 对“进水 / 冒烟 / 焦味 / 漏电 / 火花 / 过热 / 电池鼓包”等高风险问题，自动改为保守答复
- 高风险问题默认建议转人工

### 5.4 工单防护栏

负责控制建单行为：

- 同一会话已有工单时，直接复用
- 同一用户短时间内的相似未关闭工单，优先复用
- 避免重复生成多张待处理工单

## 6. Prompt 与答案生成

对应实现：

- `backend/app/agents/support_agent.py`
- `backend/app/llm/support_client.py`

当前生成策略是：

```text
Agent 调用知识库检索工具
        ↓
Top-K 检索结果拼接上下文
        ↓
一次性传给大模型生成答案（stuff 风格）
```

生成规则：

- Agent 负责调用检索工具并组织答案草稿
- 优先走 DashScope Generation
- Prompt 约束模型尽量基于知识来源回答
- 知识不足时不鼓励编造保修结论或维修判断
- 无 Key 或模型失败时，走本地兜底回答
- 低置信度、建单和高风险兜底仍由代码规则控制

## 7. 来源追溯

前端返回的 `sources[]` 每一项包含：

```json
{
  "chunk_id": 12,
  "document_id": 3,
  "document_title": "Young 常见问题解答 v2",
  "score": 0.73,
  "rank": 1,
  "preview": "..."
}
```

作用：

- 让回答可追溯，不是纯黑盒输出
- 便于人工判断是否命中正确资料
- 支撑知识命中率和来源命中率评估

## 8. 检索日志

对应表：`retrieval_logs`

当前记录：

- `query`
- `top_k`
- `source_ids`
- `scores`
- `embedding_provider`
- `latency_ms`
- `chunk_id`
- `score`
- `rank`

用途：

- 复盘为什么这次问答答偏了
- 对比 DashScope Embedding 与 hash fallback 的召回差异
- 支撑低置信度转人工和知识命中率分析

## 9. 低置信度与转人工

当前有两类转人工入口：

1. **系统侧自动触发**
   - 检索置信度低
   - 回答缺少来源
   - 问题属于高风险场景

2. **用户侧手动触发**
   - 用户点击“未解决，创建工单”

当系统自动触发时：

- `need_ticket = true`
- 聊天接口直接返回 `ticket_id`
- 防护栏返回 `fallback_to_ticket`

## 10. 指标沉淀

指标主要来自：

- `conversations`：总会话数、平均响应时间、防护栏命中情况
- `feedback_logs`：AI 自动解决率
- `tickets`：转人工率、工单状态
- `retrieval_logs`：知识命中率、embedding provider 使用情况
