## Hash -> DashScope 的改造说明

## 背景

项目早期版本使用 `HashEmbeddingFunction` 作为本地演示方案。该方案不依赖外部 API Key，也不需要额外模型服务，能保证文档上传、向量入库、检索问答等主流程先跑通，适合项目启动阶段和本地 Docker 演示。

## 1. 原来为什么用 HashEmbedding

当时的目标不是追求最优召回效果，而是优先保证系统可运行：

- 无需配置真实 Embedding 模型
- 无需额外推理服务
- 本地无 Key 环境也能完整演示上传、问答、工单流转
- 能先把 RAG 业务闭环搭起来

换句话说，`HashEmbeddingFunction` 是一个低依赖、低成本的原型方案。

## 2. HashEmbedding 有什么问题

`HashEmbeddingFunction` 本质上不是正式语义 Embedding，而是把 token 经过哈希映射后投影到固定维度向量空间，更接近“关键词重合增强版”，而不是真正的语义表示。

它的主要问题：

- 对中文近义表达、改写表达、口语问法的召回不稳定
- 更依赖字面重合，容易把“相关但不等价”的片段排得过高
- 更适合流程演示，不适合作为正式 RAG 检索方案

因此它能证明系统流程跑通，但不足以支撑“真实语义检索”这个项目卖点。

## 3. 为什么改成 DashScope Embedding

当前版本接入 `DashScope Embedding` 作为正式向量方案，原因很直接：

- 它是训练过的真实语义向量模型
- 更适合中文售后场景的语义检索
- 对“用户问题”和“知识片段”之间的语义匹配更自然
- 更符合面试中对正式 RAG 系统的预期

当前实现：

- 文档上传或重建索引时，使用 `text_type="document"` 生成知识片段向量
- 用户提问时，使用 `text_type="query"` 生成 query 向量
- 两者都写入 / 查询同一个 Chroma collection

对应代码：
- `backend/app/rag/vector_store.py`

## 4. Fallback 机制

系统并不是强依赖 DashScope 才能运行，而是保留了 fallback：

- 当 `DASHSCOPE_API_KEY` 存在且请求成功时，优先使用 `DashScopeEmbeddingProvider`
- 当 `DASHSCOPE_API_KEY` 不存在，或 DashScope 请求失败时：
  - 如果 `EMBEDDING_FALLBACK_TO_HASH=true`，降级使用 `HashEmbeddingProvider`
  - 如果 `EMBEDDING_FALLBACK_TO_HASH=false`，直接报错，不做静默回退

这样可以同时兼顾：

- 正式演示：优先走真实 Embedding
- 无 Key 本地环境：仍可完整演示业务流程

## 5. 为什么切换后必须重建向量库

旧版 Chroma 中保存的是 `HashEmbedding` 生成的向量；切换到 DashScope 后，如果继续使用旧 collection，检索效果不会真实反映新方案。

因此切换 Embedding 后必须：

1. 清理旧 collection
2. 重新根据数据库中的 `knowledge_chunks` 生成向量
3. 重新写入 Chroma

项目内已提供脚本：

```bash
docker compose exec backend python -m app.scripts.reindex_chroma
```

只要数据库中的文档和片段还在，通常**不需要重新上传文档**；执行 `reindex_chroma` 即可。

## 6. 有 Key 和无 Key 的结果差异

### 有 Key

当 `DASHSCOPE_API_KEY` 可用时，检索走真实语义 Embedding：

- 对近义表达和改写问法的召回更稳
- 中文问题的语义匹配更自然
- 更适合正式评测和项目展示

### 无 Key

当没有 `DASHSCOPE_API_KEY`，且允许 fallback 时：

- 系统依然能上传文档、回答问题和流转工单
- 但检索更依赖关键词重合
- 同义问法、口语问法、跨表述方式的问题更容易召回变差

所以两种模式的区别不是“能不能跑”，而是“检索质量是否达到正式 RAG 水平”。

## 7. 怎么验证现在走的是 DashScope 还是 fallback

### 方法一：看重建日志

执行：

```bash
docker compose exec backend python -m app.scripts.reindex_chroma
```

如果日志出现：

```text
Reindexed ... with provider=dashscope, model=text-embedding-v3, dimension=1024.
```

说明当前配置目标是 DashScope。

如果同时出现：

```text
Falling back to hash embeddings: ...
```

说明 DashScope 调用失败，系统已经退回 hash。

### 方法二：禁止 fallback 做强校验

将 `.env` 配置改为：

```env
EMBEDDING_PROVIDER=dashscope
EMBEDDING_FALLBACK_TO_HASH=false
```

然后重新启动后端并执行 `reindex_chroma`：

- 如果仍然成功，说明当前真实走通了 DashScope Embedding
- 如果直接报 Key / API 错误，说明之前只是 fallback 成功，不是真正走通 DashScope

### 方法三：清空 Key 验证降级

将 `.env` 配置改为：

```env
DASHSCOPE_API_KEY=
EMBEDDING_PROVIDER=dashscope
EMBEDDING_FALLBACK_TO_HASH=true
```

重新执行 `reindex_chroma`：

- 如果成功并打印 fallback 警告，说明无 Key 时确实会退回 hash

### 方法四：跑同题 A/B 对比

对同一批问题分别在：

1. 有 Key、禁 fallback
2. 无 Key、允许 fallback

两种模式下运行评测脚本，对比：

- `keyword_hit_rate_percent`
- `source_hit_rate_percent`
- `avg_backend_latency_ms`
- 同题的 `sources[]` 是否更相关

推荐脚本：

```bash
python scripts/evaluate_rag.py
```

## 8. 当前推荐做法

如果你要把这个项目作为主打简历项目，建议默认使用：

```env
EMBEDDING_PROVIDER=dashscope
EMBEDDING_MODEL=text-embedding-v3
EMBEDDING_FALLBACK_TO_HASH=false
```

这样做的好处是：

- 评测结果更有说服力
- 面试时可以明确说明已接入真实 Embedding
- 不会误把 hash fallback 的结果当成正式检索效果

如果只是本地演示、暂时没有 Key，再把：

```env
EMBEDDING_FALLBACK_TO_HASH=true
```

打开即可。
