from __future__ import annotations

import re
from collections import Counter

from support_ticket_agent.models import Category, Priority, Sentiment, Ticket, TicketDecision


CATEGORY_KEYWORDS: dict[Category, tuple[str, ...]] = {
    Category.BILLING: ("invoice", "bill", "billing", "charge", "payment", "扣费", "付款", "账单", "发票", "支付"),
    Category.LOGIN_ACCESS: ("login", "password", "account", "2fa", "mfa", "access", "登录", "密码", "账号", "验证码", "无法访问"),
    Category.BUG: ("bug", "error", "crash", "broken", "exception", "失败", "报错", "崩溃", "异常", "故障"),
    Category.SHIPPING: ("shipping", "delivery", "tracking", "package", "物流", "配送", "快递", "运单", "发货"),
    Category.PRODUCT_QUESTION: ("how do i", "feature", "pricing", "plan", "是否支持", "怎么", "功能", "套餐", "价格"),
    Category.CANCELLATION: ("cancel", "unsubscribe", "close my account", "取消", "退订", "注销"),
    Category.REFUND: ("refund", "money back", "reimburse", "退款", "退钱", "返款"),
    Category.TECHNICAL_SUPPORT: ("api", "webhook", "integration", "sdk", "timeout", "接口", "集成", "超时", "开发"),
    Category.ABUSE_RISK: ("fraud", "scam", "abuse", "phishing", "stolen", "欺诈", "盗刷", "钓鱼", "滥用"),
}

URGENT_KEYWORDS = (
    "production",
    "down",
    "outage",
    "security",
    "legal",
    "lawsuit",
    "vip",
    "blocked",
    "生产",
    "宕机",
    "安全",
    "律师",
    "投诉",
    "严重",
    "紧急",
    "无法营业",
)

HIGH_KEYWORDS = (
    "cannot",
    "can't",
    "failed",
    "refund",
    "duplicate charge",
    "angry",
    "无法",
    "失败",
    "退款",
    "重复扣费",
    "生气",
    "尽快",
)

NEGATIVE_KEYWORDS = (
    "angry",
    "frustrated",
    "terrible",
    "bad",
    "unacceptable",
    "生气",
    "失望",
    "糟糕",
    "不能接受",
    "投诉",
)

POSITIVE_KEYWORDS = ("thanks", "thank you", "great", "love", "谢谢", "感谢", "很好", "满意")

ESCALATION_BY_CATEGORY = {
    Category.BILLING: "billing",
    Category.REFUND: "billing",
    Category.LOGIN_ACCESS: "account-security",
    Category.ABUSE_RISK: "trust-and-safety",
    Category.BUG: "engineering",
    Category.TECHNICAL_SUPPORT: "developer-support",
    Category.SHIPPING: "operations",
}


def analyze_with_rules(ticket: Ticket) -> TicketDecision:
    text = _normalize(ticket.text)
    category, category_score = _classify_category(text)
    priority = _classify_priority(text, category)
    sentiment = _classify_sentiment(text)
    summary = _summarize(ticket)
    action_items = _action_items(category, priority)
    escalation_team = _escalation_team(category, priority, text)
    tags = _tags(category, priority, sentiment, escalation_team)
    confidence = _confidence(category_score, priority, text)

    return TicketDecision(
        ticket_id=ticket.id,
        category=category,
        priority=priority,
        sentiment=sentiment,
        summary=summary,
        reply_draft=_reply_draft(ticket, category, priority, escalation_team),
        action_items=action_items,
        escalation_team=escalation_team,
        confidence=confidence,
        tags=tags,
        engine="rules",
    )


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _classify_category(text: str) -> tuple[Category, int]:
    scores: Counter[Category] = Counter()
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text:
                scores[category] += 2 if len(keyword) > 5 else 1

    if not scores:
        return Category.OTHER, 0

    category, score = scores.most_common(1)[0]
    if Category.REFUND in scores and Category.BILLING in scores:
        return Category.REFUND, scores[Category.REFUND] + scores[Category.BILLING]
    return category, score


def _classify_priority(text: str, category: Category) -> Priority:
    if any(keyword in text for keyword in URGENT_KEYWORDS):
        return Priority.URGENT
    if any(keyword in text for keyword in HIGH_KEYWORDS):
        return Priority.HIGH
    if category in {Category.BILLING, Category.LOGIN_ACCESS, Category.REFUND, Category.ABUSE_RISK}:
        return Priority.HIGH
    if category == Category.PRODUCT_QUESTION:
        return Priority.LOW
    return Priority.NORMAL


def _classify_sentiment(text: str) -> Sentiment:
    negative_hits = sum(1 for keyword in NEGATIVE_KEYWORDS if keyword in text)
    positive_hits = sum(1 for keyword in POSITIVE_KEYWORDS if keyword in text)
    if negative_hits > positive_hits:
        return Sentiment.NEGATIVE
    if positive_hits > negative_hits:
        return Sentiment.POSITIVE
    return Sentiment.NEUTRAL


def _summarize(ticket: Ticket) -> str:
    text = " ".join(part.strip() for part in (ticket.subject, ticket.body) if part.strip())
    if len(text) <= 180:
        return text
    boundary = max(text.rfind("。", 0, 180), text.rfind(".", 0, 180), text.rfind("!", 0, 180), text.rfind("?", 0, 180))
    if boundary >= 60:
        return text[: boundary + 1]
    return text[:177].rstrip() + "..."


def _action_items(category: Category, priority: Priority) -> list[str]:
    base = {
        Category.BILLING: ["核对客户账单、付款记录和订阅状态。"],
        Category.REFUND: ["核对退款资格和重复扣费记录。", "避免在人工确认前承诺退款。"],
        Category.LOGIN_ACCESS: ["验证账号所有权。", "检查登录失败、2FA 和安全风控记录。"],
        Category.BUG: ["收集复现步骤、浏览器/设备信息和错误截图。"],
        Category.SHIPPING: ["查询运单状态和预计送达时间。"],
        Category.PRODUCT_QUESTION: ["提供对应功能文档或套餐说明。"],
        Category.CANCELLATION: ["确认取消范围、续费周期和数据保留要求。"],
        Category.TECHNICAL_SUPPORT: ["请求接口请求 ID、时间戳和完整错误信息。"],
        Category.ABUSE_RISK: ["保存证据并升级给风控团队。"],
        Category.OTHER: ["确认客户目标并补充缺失上下文。"],
    }[category]

    if priority in {Priority.HIGH, Priority.URGENT}:
        return ["在 SLA 内优先处理该工单。", *base]
    return base


def _escalation_team(category: Category, priority: Priority, text: str) -> str | None:
    if category == Category.ABUSE_RISK:
        return ESCALATION_BY_CATEGORY[category]
    if priority == Priority.URGENT:
        return ESCALATION_BY_CATEGORY.get(category, "support-lead")
    if priority == Priority.HIGH and category in ESCALATION_BY_CATEGORY:
        return ESCALATION_BY_CATEGORY[category]
    if "legal" in text or "律师" in text:
        return "legal"
    return None


def _tags(category: Category, priority: Priority, sentiment: Sentiment, escalation_team: str | None) -> list[str]:
    tags = [category.value, priority.value, sentiment.value]
    if escalation_team:
        tags.append(f"escalate:{escalation_team}")
    return tags


def _confidence(category_score: int, priority: Priority, text: str) -> float:
    score = 0.45 + min(category_score, 5) * 0.08
    if priority in {Priority.HIGH, Priority.URGENT}:
        score += 0.08
    if len(text) < 20:
        score -= 0.15
    return max(0.2, min(0.92, score))


def _reply_draft(ticket: Ticket, category: Category, priority: Priority, escalation_team: str | None) -> str:
    greeting = f"{ticket.customer_name}，您好。"
    opener = "我们已经收到您的反馈，并会按优先级处理。"
    if priority == Priority.URGENT:
        opener = "我们已经将该问题标记为紧急，会优先跟进。"
    elif priority == Priority.HIGH:
        opener = "我们已经将该问题标记为高优先级，会尽快核查。"

    category_line = {
        Category.BILLING: "我们会核对您的账单和付款记录。",
        Category.REFUND: "我们会先核对扣费和退款资格，确认后再给出处理结果。",
        Category.LOGIN_ACCESS: "为了保护账号安全，我们会先确认账号归属并检查登录记录。",
        Category.BUG: "请您补充复现步骤、截图和发生时间，方便我们定位问题。",
        Category.SHIPPING: "我们会查询物流状态并同步最新进展。",
        Category.PRODUCT_QUESTION: "我们会根据您的使用场景提供功能说明和建议方案。",
        Category.CANCELLATION: "我们会确认订阅状态、取消范围和后续影响。",
        Category.TECHNICAL_SUPPORT: "请提供请求 ID、接口路径、时间戳和错误信息，我们会进一步排查。",
        Category.ABUSE_RISK: "我们会将相关信息转交风控团队核查。",
        Category.OTHER: "为了更快处理，请您补充更多背景信息或期望结果。",
    }[category]

    escalation_line = ""
    if escalation_team:
        escalation_line = f"该工单已建议升级至 {escalation_team} 团队协助处理。"

    return " ".join(part for part in (greeting, opener, category_line, escalation_line, "感谢您的耐心。") if part)
