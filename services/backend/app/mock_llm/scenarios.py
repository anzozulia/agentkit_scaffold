"""Phase 8 scenarios for MOCK_LLM=1 — POL-01 seeder + TEST-04 Playwright dual purpose.

Each scenario is a :class:`MockScenario` consumed by:

- ``app/seed/conversations.py`` (Plan 04 POL-01) — seeded by index from a curated list.
- ``app/mock_llm/streamer._infer_scenario`` (Plan 06 TEST-04) — picked by user-text keyword.

Locale: Ukrainian (matches the mono-agent demo persona from quick-260517-i8g).

The seven named constants below cover the outlier indices RESEARCH §"Pitfall #17"
prescribes for the seed mix (slow-tool turn, attachment turn, cancelled-non-existent
order, returns flow, very long conversation, plus the two base flows). Commercial
forks add their own scenarios alongside without editing the existing seven —
the seeder reads a list, the streamer reads a keyword switch.
"""
from __future__ import annotations

from app.mock_llm.streamer import MockScenario

SCENARIO_ORDER_STATUS = MockScenario(
    name="order_status",
    user_text="Де мій останній заказ?",
    tool_calls=(
        (
            "get_order_status",
            {"order_id": "ORD-1042"},
            {
                "status": "shipped",
                "tracking_url": "https://example.test/track/1042",
            },
        ),
    ),
    assistant_text="Ваш заказ ORD-1042 вже відправлено. Орієнтовна доставка — завтра.",
)

SCENARIO_SEARCH_PRODUCT = MockScenario(
    name="search_product",
    user_text="Знайдіть мені кокосову олію.",
    tool_calls=(
        (
            "search_products",
            {"query": "кокосова олія"},
            {
                "results": [
                    {"id": "prod-7", "name": "Кокосова олія 500мл", "price": 189},
                ],
            },
        ),
    ),
    assistant_text="Знайшов: Кокосова олія 500мл за 189 грн.",
)

SCENARIO_CANCEL_NONEXISTENT = MockScenario(
    name="cancel_nonexistent",
    user_text="Скасуйте мій заказ ORD-9999.",
    tool_calls=(
        (
            "cancel_order",
            {"order_id": "ORD-9999"},
            {"error": "not_found", "message": "Order ORD-9999 not found"},
        ),
    ),
    assistant_text=(
        "На жаль, заказ ORD-9999 не знайдено в системі. Перевірте номер заказу."
    ),
)

SCENARIO_RETURN_INITIATE = MockScenario(
    name="return_initiate",
    user_text="Я хочу повернути заказ ORD-1024.",
    tool_calls=(
        (
            "list_returnable_items",
            {"order_id": "ORD-1024"},
            {"items": [{"id": "item-1", "name": "Мед"}]},
        ),
        (
            "initiate_return",
            {"order_id": "ORD-1024", "items": ["item-1"]},
            {"return_id": "RET-501", "status": "pending"},
        ),
    ),
    assistant_text=(
        "Повернення оформлено. Номер: RET-501. Очікуйте інструкцій електронною поштою."
    ),
)

SCENARIO_ATTACHMENT = MockScenario(
    name="attachment",
    user_text="Я надсилаю фото пошкодженого товару.",
    tool_calls=(),
    assistant_text=(
        "Дякую за фото — передаю інформацію спеціалісту. "
        "Очікуйте відповіді протягом доби."
    ),
)

SCENARIO_LONG_MULTI_TURN = MockScenario(
    name="long_multi_turn",
    user_text=(
        "Поясніть мені доступні види оплати, варіанти доставки, політику "
        "повернення і програму лояльності, будь ласка."
    ),
    tool_calls=(
        ("get_faqs", {"topic": "payment"}, {"text": "Готівка, карта, рахунок"}),
        ("get_faqs", {"topic": "shipping"}, {"text": "Кур'єр, поштомат, самовивіз"}),
        ("get_faqs", {"topic": "returns"}, {"text": "14 днів без пояснень"}),
        ("get_faqs", {"topic": "loyalty"}, {"text": "Бонуси за кожне замовлення"}),
    ),
    assistant_text=(
        "Опції оплати: готівка, карта, рахунок. Доставка: кур'єр, поштомат, "
        "самовивіз. Повернення: 14 днів. Програма лояльності: бонуси."
    ),
)

SCENARIO_SLOW_TOOL = MockScenario(
    name="slow_tool",
    user_text="Скільки коштує доставка до Львова?",
    tool_calls=(
        (
            "get_shipping_quote",
            {"city": "Львів"},
            {"price": 85, "currency": "UAH"},
        ),
    ),
    assistant_text="Доставка до Львова — 85 грн.",
    duration_jitter_ms=2000,  # outlier — feeds the latency-histogram tail panel
)
