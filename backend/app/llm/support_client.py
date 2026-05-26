import logging
import re
from http import HTTPStatus

from app.core.config import settings
from app.rag.vector_store import tokenize_text


logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是扫地机器人售后客服助手。请只基于给定知识库内容回答。
回答要直接、可执行，必要时提示用户转人工工单。
如果知识库内容不足，请明确说明暂时无法确认，不要编造维修政策或硬件结论。"""

FALLBACK_STOP_TOKENS = {
    "young",
    "机器人",
    "扫地",
    "扫拖",
    "可以",
    "能用",
    "用于",
    "是否",
    "什么",
    "怎么",
    "如何",
    "为什么",
    "怎么办",
}


class SupportAnswerClient:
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
                api_key=settings.dashscope_api_key,
                model=_generation_model_name(),
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"用户问题：{question}\n\n知识库内容：\n{context_text}\n\n请生成售后答复。",
                    },
                ],
                result_format="message",
            )
            if getattr(response, "status_code", HTTPStatus.OK) != HTTPStatus.OK:
                logger.warning(
                    "DashScope call failed: code=%s message=%s",
                    getattr(response, "code", ""),
                    getattr(response, "message", ""),
                )
                return self._fallback_answer(question, contexts)

            content = _extract_response_content(response)
            if content:
                return content

            logger.warning("DashScope returned an empty response")
            return self._fallback_answer(question, contexts)
        except Exception as exc:
            logger.warning("DashScope call raised an exception: %s", exc)
            return self._fallback_answer(question, contexts)

    @staticmethod
    def _fallback_answer(question: str, contexts: list[str]) -> str:
        direct_answer = _direct_scope_answer(question, contexts)
        if direct_answer:
            return direct_answer

        ranked_units: list[tuple[float, str]] = []
        for context in contexts:
            for unit in _split_knowledge_units(context):
                score = _relevance_score(question, unit)
                if score > 0:
                    ranked_units.append((score, unit))

        if not ranked_units:
            preview = contexts[0][:220].strip()
            return (
                f"根据知识库，与你的问题“{question}”最相关的资料是：{preview}。"
                "如果按以上信息仍无法判断，建议反馈未解决并创建工单。"
            )

        ranked_units.sort(key=lambda item: item[0], reverse=True)
        selected: list[str] = []
        total_length = 0
        for _, unit in ranked_units:
            if unit in selected:
                continue
            next_length = total_length + len(unit)
            if selected and next_length > 360:
                break
            selected.append(unit)
            total_length = next_length
            if len(selected) >= 3:
                break

        answer = " ".join(_normalize_sentence(unit) for unit in selected)
        return f"根据知识库，{answer} 如果实际情况与描述不一致，建议反馈未解决并创建工单。"


def _generation_model_name() -> str:
    if settings.qwen_model.startswith("qwen3.5"):
        logger.warning(
            "QWEN_MODEL=%s is not used with Generation.call in this demo; falling back to qwen-plus",
            settings.qwen_model,
        )
        return "qwen-plus"
    return settings.qwen_model


def _extract_response_content(response) -> str:
    try:
        return response.output.choices[0].message.content.strip()
    except Exception:
        return ""


def _direct_scope_answer(question: str, contexts: list[str]) -> str:
    if "户外" not in question:
        return ""

    units = [unit for context in contexts for unit in _split_knowledge_units(context)]
    for unit in units:
        if "户外" in unit and any(marker in unit for marker in ("不适用", "不适合", "不建议")):
            return (
                f"根据知识库，不建议将 Young 用于户外。{_normalize_sentence(unit)}"
                "如果已经在户外使用后出现异常，建议停止使用并创建工单。"
            )

    for unit in units:
        if "户外" in unit and ("非家庭用途" in unit or "导致故障" in unit):
            return (
                "根据知识库，不建议将 Young 用于户外。Young 面向家庭室内地面，"
                "户外环境或非家庭用途可能导致故障，且通常不属于免费保修范围。"
                "如果已经在户外使用后出现异常，建议停止使用并创建工单。"
            )

    return ""


def _split_knowledge_units(context: str) -> list[str]:
    text = re.sub(r"(?m)^#{1,6}\s*", "", context)
    parts = re.split(r"(?<=[。！？!?；;])|\n+", text)
    units: list[str] = []
    for part in parts:
        unit = re.sub(r"\s+", " ", part).strip(" #\t\r\n")
        if len(unit) >= 8:
            units.append(unit)
    return units


def _relevance_score(question: str, unit: str) -> float:
    query_tokens = _informative_tokens(question)
    if not query_tokens:
        return 0.0

    unit_tokens = set(tokenize_text(unit))
    overlap = query_tokens & unit_tokens
    exact_hits = sum(1 for token in query_tokens if len(token) >= 2 and token in unit)
    return len(overlap) + exact_hits * 1.5


def _informative_tokens(text: str) -> set[str]:
    return {
        token
        for token in tokenize_text(text)
        if len(token) >= 2 and token not in FALLBACK_STOP_TOKENS
    }


def _normalize_sentence(sentence: str) -> str:
    sentence = sentence.strip()
    if sentence.endswith(("。", "！", "？", "!", "?")):
        return sentence
    return f"{sentence}。"


qwen_client = SupportAnswerClient()
