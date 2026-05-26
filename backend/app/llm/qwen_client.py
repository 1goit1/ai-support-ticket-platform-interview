from app.core.config import settings


SYSTEM_PROMPT = """你是扫地机器人售后客服助手。
请只基于给定知识库内容回答。回答要直接、可执行，必要时提示用户转人工工单。
如果知识库内容不足，请明确说明暂无法确认，不要编造维修政策或硬件结论。"""


class QwenClient:
    def generate_answer(self, question: str, contexts: list[str]) -> str:
        if not contexts:
            return "当前知识库没有检索到足够相关的售后资料，建议提交工单由客服进一步处理。"

        context_text = "\n\n".join(f"[资料{i + 1}]\n{item}" for i, item in enumerate(contexts))
        if not settings.dashscope_api_key:
            return self._fallback_answer(question, contexts)

        try:
            import dashscope

            dashscope.api_key = settings.dashscope_api_key
            response = dashscope.Generation.call(
                model=settings.qwen_model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"用户问题：{question}\n\n知识库内容：\n{context_text}\n\n请生成售后答复。",
                    },
                ],
                result_format="message",
            )
            return response.output.choices[0].message.content
        except Exception:
            return self._fallback_answer(question, contexts)

    @staticmethod
    def _fallback_answer(question: str, contexts: list[str]) -> str:
        preview = contexts[0][:260].strip()
        return (
            f"根据知识库，与你的问题“{question}”最相关的处理建议是：{preview}"
            "。如果按以上步骤仍无法解决，请反馈未解决并创建工单。"
        )


qwen_client = QwenClient()

