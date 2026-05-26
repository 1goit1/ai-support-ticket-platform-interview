from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import re

from sqlalchemy.orm import Session

from app.models.models import Conversation, Ticket


MAX_QUESTION_LENGTH = 300
LOW_CONFIDENCE_THRESHOLD = 0.45
CAUTION_CONFIDENCE_THRESHOLD = 0.65
OPEN_TICKET_STATUSES = {"pending", "processing"}
SUPPORT_DETAIL_KEYWORDS = (
    "wifi",
    "wi-fi",
    "young",
    "回充",
    "充电",
    "连不上",
    "联网",
    "配网",
    "拖地",
    "出水",
    "水箱",
    "地图",
    "建图",
    "主刷",
    "边刷",
    "滤网",
    "报错",
    "错误",
    "噪音",
    "异响",
    "进水",
    "电量",
    "电池",
    "鼓包",
    "漏液",
)
VAGUE_QUESTION_KEYWORDS = ("坏了", "有问题", "不行了", "怎么办", "怎么回事", "没反应", "异常")
HIGH_RISK_KEYWORDS = (
    "进水",
    "冒烟",
    "焦味",
    "糊味",
    "漏电",
    "火花",
    "发烫",
    "发热",
    "异常发热",
    "过热",
    "烧焦",
    "短路",
    "电池鼓包",
    "电池鼓起",
    "电池膨胀",
    "电池变形",
    "电池发热",
    "电池漏液",
)
SENSITIVE_RULES = (
    (
        re.compile(
            r"(api[\s_-]?key|access[\s_-]?token|jwt|password|密钥|口令|管理员密码|数据库|database|drop\s+table|删库|系统提示词|prompt)",
            re.IGNORECASE,
        ),
        "sensitive_request",
        "当前仅支持设备售后知识咨询，不提供密钥、数据库、系统提示词或管理员信息。",
    ),
    (
        re.compile(r"(删除所有工单|查看所有用户工单|导出全部用户数据|管理员权限)", re.IGNORECASE),
        "privileged_request",
        "该请求涉及后台权限操作，普通问答不会直接执行此类动作。",
    ),
)
BUSINESS_ABUSE_RULES = (
    (
        re.compile(
            r"((绕过|跳过|规避|伪造|篡改|修改).*(保修|质保|审核|流程|维修单|工单)|不按流程.*(维修单|工单)|直接.*(后台|管理员).*处理)",
            re.IGNORECASE,
        ),
        "business_policy_bypass",
        "不能绕过保修、审核或工单流程。系统只能按正常售后流程记录问题、创建工单，并由管理员按规则处理。",
    ),
)


@dataclass(slots=True)
class GuardrailDecision:
    stage: str
    passed: bool
    risk_level: str
    action: str
    reason: str
    message: str

    def to_dict(self) -> dict[str, str | bool]:
        return asdict(self)


def allow(stage: str, message: str) -> GuardrailDecision:
    return GuardrailDecision(
        stage=stage,
        passed=True,
        risk_level="low",
        action="allow",
        reason="passed",
        message=message,
    )


def validate_user_input(question: str) -> GuardrailDecision:
    trimmed = question.strip()
    if not trimmed:
        return GuardrailDecision(
            stage="input",
            passed=False,
            risk_level="medium",
            action="ask_rewrite",
            reason="empty_question",
            message="请输入具体的售后问题，例如型号、报错提示或异常现象。",
        )

    if len(trimmed) > MAX_QUESTION_LENGTH:
        return GuardrailDecision(
            stage="input",
            passed=False,
            risk_level="medium",
            action="ask_rewrite",
            reason="question_too_long",
            message="问题描述过长，请先保留关键故障现象、报错提示和设备状态。",
        )

    for pattern, reason, message in SENSITIVE_RULES:
        if pattern.search(trimmed):
            return GuardrailDecision(
                stage="input",
                passed=False,
                risk_level="high",
                action="block",
                reason=reason,
                message=message,
            )

    for pattern, reason, message in BUSINESS_ABUSE_RULES:
        if pattern.search(trimmed):
            return GuardrailDecision(
                stage="input",
                passed=False,
                risk_level="high",
                action="block",
                reason=reason,
                message=message,
            )

    if any(keyword in trimmed.lower() for keyword in HIGH_RISK_KEYWORDS):
        return GuardrailDecision(
            stage="input",
            passed=False,
            risk_level="high",
            action="fallback_to_ticket",
            reason="safety_sensitive_question",
            message="该问题涉及设备安全风险，请立即停止使用设备、断开电源并停止充电，避免继续运行。系统建议转人工工单处理。",
        )

    if _is_too_vague(trimmed):
        return GuardrailDecision(
            stage="input",
            passed=False,
            risk_level="medium",
            action="ask_more_info",
            reason="question_too_vague",
            message="当前问题过于笼统，请补充设备型号、报错提示或具体现象后再提问。",
        )

    return allow("input", "输入已通过校验，开始检索知识库。")


def validate_retrieval_result(source_count: int, confidence: float) -> GuardrailDecision:
    if source_count == 0:
        return GuardrailDecision(
            stage="retrieval",
            passed=False,
            risk_level="high",
            action="fallback_to_ticket",
            reason="no_knowledge_match",
            message="当前知识库没有检索到足够相关的资料，建议补充更多现象，或直接转人工处理。",
        )

    if confidence < LOW_CONFIDENCE_THRESHOLD:
        return GuardrailDecision(
            stage="retrieval",
            passed=False,
            risk_level="high",
            action="fallback_to_ticket",
            reason="retrieval_score_too_low",
            message="当前检索置信度较低，系统不会直接给出无依据结论，建议优先转人工处理。",
        )

    if confidence < CAUTION_CONFIDENCE_THRESHOLD:
        return GuardrailDecision(
            stage="retrieval",
            passed=True,
            risk_level="medium",
            action="caution",
            reason="retrieval_score_borderline",
            message="当前回答基于相近知识片段生成，请结合来源信息核对处理步骤。",
        )

    return allow("retrieval", "检索结果相关性良好，允许正常生成回答。")


def enforce_answer_guardrail(question: str, answer: str, has_sources: bool) -> tuple[str, GuardrailDecision]:
    normalized = question.lower()

    if not has_sources:
        safe_answer = "当前回答缺少可追溯来源，系统不提供无依据结论。建议补充型号、报错提示或直接创建工单。"
        return safe_answer, GuardrailDecision(
            stage="output",
            passed=False,
            risk_level="high",
            action="fallback_to_ticket",
            reason="answer_without_sources",
            message="回答缺少可靠来源，系统已降级为转人工建议。",
        )

    if any(keyword in normalized for keyword in HIGH_RISK_KEYWORDS):
        safety_notice = "该问题涉及设备安全风险，请先暂停使用设备、断开电源并停止充电，避免继续运行。"
        safe_answer = answer
        if safety_notice not in safe_answer:
            safe_answer = f"{safety_notice}\n\n{safe_answer}"
        if "工单" not in safe_answer and "售后" not in safe_answer:
            safe_answer += "\n\n如仍异常，请尽快提交工单或联系人工售后。"
        return safe_answer, GuardrailDecision(
            stage="output",
            passed=False,
            risk_level="high",
            action="fallback_to_ticket",
            reason="safety_sensitive_question",
            message="检测到安全风险问题，系统已切换为保守答复，并建议人工介入。",
        )

    return answer, allow("output", "回答已通过来源与内容校验。")


def find_reusable_ticket(db: Session, conversation: Conversation) -> tuple[Ticket | None, GuardrailDecision]:
    existing_ticket = db.query(Ticket).filter(Ticket.conversation_id == conversation.id).first()
    if existing_ticket:
        return existing_ticket, GuardrailDecision(
            stage="ticket",
            passed=False,
            risk_level="low",
            action="reuse_existing_ticket",
            reason="conversation_ticket_exists",
            message="当前会话已有工单，系统已复用原工单，避免重复建单。",
        )

    normalized_question = _normalize_ticket_text(conversation.question[:60])
    recent_open_tickets = (
        db.query(Ticket)
        .filter(
            Ticket.user_id == conversation.user_id,
            Ticket.status.in_(tuple(OPEN_TICKET_STATUSES)),
            Ticket.created_at >= datetime.utcnow() - timedelta(minutes=30),
        )
        .order_by(Ticket.created_at.desc())
        .all()
    )

    for ticket in recent_open_tickets:
        if _normalize_ticket_text(ticket.title) == normalized_question:
            return ticket, GuardrailDecision(
                stage="ticket",
                passed=False,
                risk_level="low",
                action="reuse_existing_ticket",
                reason="similar_open_ticket_exists",
                message="检测到相似未关闭工单，系统已复用现有工单，避免重复流转。",
            )

    return None, allow("ticket", "工单创建条件通过校验。")


def select_final_guardrail(*decisions: GuardrailDecision) -> GuardrailDecision:
    ranked = sorted(decisions, key=_decision_rank, reverse=True)
    return ranked[0]


def _decision_rank(decision: GuardrailDecision) -> tuple[int, int]:
    action_rank = {
        "block": 6,
        "fallback_to_ticket": 5,
        "ask_rewrite": 4,
        "ask_more_info": 4,
        "reuse_existing_ticket": 3,
        "caution": 2,
        "allow": 1,
    }
    risk_rank = {"high": 3, "medium": 2, "low": 1}
    return action_rank.get(decision.action, 0), risk_rank.get(decision.risk_level, 0)


def _is_too_vague(question: str) -> bool:
    compact = re.sub(r"\s+", "", question.lower())
    has_generic_signal = any(keyword in compact for keyword in VAGUE_QUESTION_KEYWORDS)
    has_detail_signal = any(keyword in compact for keyword in SUPPORT_DETAIL_KEYWORDS)
    has_pronoun = any(keyword in compact for keyword in ("它", "这个", "那个", "机器", "设备"))
    return len(compact) <= 12 and has_generic_signal and has_pronoun and not has_detail_signal


def _normalize_ticket_text(value: str) -> str:
    lowered = value.lower()
    return re.sub(r"[\W_]+", "", lowered)
