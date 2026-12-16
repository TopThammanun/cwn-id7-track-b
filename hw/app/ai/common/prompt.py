"""The one prompt used by Baseline, the trained adapter, eval, loadgen and the web Dispatcher."""
from __future__ import annotations

import hashlib
import json

# problem §2 table order: category -> intents
CATEGORIES: dict[str, list[str]] = {
    "ACCOUNT": ["create_account", "delete_account", "edit_account", "recover_password",
                "registration_problems", "switch_account"],
    "ORDER": ["cancel_order", "change_order", "place_order", "track_order"],
    "REFUND": ["check_refund_policy", "get_refund", "track_refund"],
    "CONTACT": ["contact_customer_service", "contact_human_agent"],
    "INVOICE": ["check_invoice", "get_invoice"],
    "PAYMENT": ["check_payment_methods", "payment_issue"],
    "FEEDBACK": ["complaint", "review"],
    "DELIVERY": ["delivery_options", "delivery_period"],
    "SHIPPING": ["change_shipping_address", "set_up_shipping_address"],
    "SUBSCRIPTION": ["newsletter_subscription"],
    "CANCEL": ["check_cancellation_fee"],
}
CATEGORY_SET = frozenset(CATEGORIES)
INTENTS = [i for v in CATEGORIES.values() for i in v]
MONEY_CATEGORIES = frozenset({"CANCEL", "REFUND", "PAYMENT"})
REPLY_MAX_CHARS = 300
assert len(CATEGORIES) == 11 and len(INTENTS) == 27

_LINES = "\n".join(f"{c}: {', '.join(v)}" for c, v in CATEGORIES.items())

SYSTEM_PROMPT = (
    "You are the support triage assistant of an online store that ships abroad. "
    "Read the customer's message, choose exactly one category and one intent from the list below, "
    "and draft a short, polite reply in English that a support agent can send.\n"
    "Categories and their intents (CATEGORY: intent, ...):\n"
    f"{_LINES}\n"
    "Answer with ONE JSON object and nothing else: no markdown, no code fence, no text before or after it. "
    "Use exactly these keys in this order:\n"
    '{"category": "<one category above, upper case>", "intent": "<one intent of that category>", '
    '"reply": "<draft reply to the customer, at most 300 characters>"}\n'
    "Keep placeholders such as {{Order Number}} exactly as written."
)

PROMPT_SHA256 = hashlib.sha256(SYSTEM_PROMPT.encode("utf-8")).hexdigest()


def build_messages(text: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": text}]


def target_reply(response: str) -> str:
    """problem §3: reply = the first <= 300 characters of the dataset response."""
    return response[:REPLY_MAX_CHARS]


def target_json(category: str, intent: str, reply: str) -> str:
    """Training target: one JSON object, keys in contract order."""
    return json.dumps({"category": category, "intent": intent, "reply": reply}, ensure_ascii=False)


def request_body(model: str, text: str, stream: bool, max_tokens: int = 256) -> dict:
    """OpenAI chat-completions body of the CONTRACT (logprobs of the sampled token, top 1)."""
    body = {"model": model, "messages": build_messages(text), "stream": stream,
            "temperature": 0, "max_tokens": max_tokens, "logprobs": True, "top_logprobs": 1}
    if stream:
        body["stream_options"] = {"include_usage": True}
    return body
