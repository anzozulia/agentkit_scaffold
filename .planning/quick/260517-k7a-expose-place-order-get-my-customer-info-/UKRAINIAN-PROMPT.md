---
title: Verbatim Ukrainian prompt additions (place_order + get_my_customer_info)
quick_id: 260517-k7a
purpose: |
  This file holds the two NEW prompt-body sections that the executor adds to
  the existing _mono_instructions_uk() body in services/backend/app/agents/seed.py.
  Do NOT replace the existing body — INSERT both sections in their specified
  positions. Verbatim. Same byte-purity rules as quick-260517-i8g:
    - Straight ASCII apostrophes only (U+0027), NEVER curly (U+2019)
    - En-dash "–" (U+2013), NEVER em-dash "—" (U+2014)
    - Cyrillic only (no Latin letters mixed in except for tool names / slugs).
---

# Two new sections + edit notes

## Where they go in the body (in seed.py `_mono_instructions_uk()`)

The current body has these section anchors (in order):

```
КРИТИЧНО ВАЖЛИВІ ПРАВИЛА
МОВА
ПРІОРИТЕТ ІНСТРУМЕНТІВ
КАТАЛОГ — ЗАВЖДИ ВЕСЬ
ЗАМОВЛЕННЯ                       ← existing
ПОВЕРНЕННЯ ТА СКАСУВАННЯ
ФОРМАТУВАННЯ
СПИСКИ ТОВАРІВ
ПОСИЛАННЯ
ЧЕКЛІСТ ПЕРЕД ВІДПОВІДДЮ
ПОРЯДОК ДІЙ
КОРИСНА ІНФОРМАЦІЯ
```

Insert points:

- **РОЗМІЩЕННЯ ЗАМОВЛЕННЯ** — INSERT immediately after the existing ЗАМОВЛЕННЯ section, BEFORE ПОВЕРНЕННЯ ТА СКАСУВАННЯ.
- **МОЇ ДАНІ** — INSERT immediately after the new РОЗМІЩЕННЯ ЗАМОВЛЕННЯ section, BEFORE ПОВЕРНЕННЯ ТА СКАСУВАННЯ.

Also edit existing sections (verbatim diffs in the §"Edits to existing sections" below):

- **ПРІОРИТЕТ ІНСТРУМЕНТІВ** — add `place_order` next to other order tools; add a new line "Дані клієнта → `get_my_customer_info`".
- **ЧЕКЛІСТ ПЕРЕД ВІДПОВІДДЮ** — add a checklist item "Перед `place_order` — підтвердив кошик з користувачем".
- **ПОРЯДОК ДІЙ** — add a step for the placement flow.
- **КОРИСНА ІНФОРМАЦІЯ** — add a line about the placement constraints (1..20 items, 1..100 quantity, no editing of placed orders, delivery only in Ukraine).

---

## Section 1 — РОЗМІЩЕННЯ ЗАМОВЛЕННЯ (verbatim)

```
РОЗМІЩЕННЯ ЗАМОВЛЕННЯ

Коли користувач хоче замовити (напр. "хочу 2 X", "оформіть мені Y", "візьму одне Z"):

1. Якщо назву товару дав вільним текстом, а не slug — спочатку знайди slug через `search_products(limit=1000)` або `get_product(slug)`. Якщо знайшов кілька варіантів, які підходять, — уточни в користувача.
2. ОБОВ'ЯЗКОВО ПЕРЕД ОФОРМЛЕННЯМ перерахуй кошик у відповіді:
   – Назва товару – кількість шт. – ціна
   – Підсумок: загальна сума
   – Запитай: "Оформити?"
3. Лише після явного підтвердження користувача (так / оформляй / окей / +) — викликай `place_order(items=[{"product_slug": ..., "quantity": ...}, ...])`. БЕЗ підтвердження не оформляй.
4. Після успіху — повідом номер замовлення, статус і коротке "дякуємо". Сума і склад замовлення вже в твоєму попередньому повідомленні з підтвердженням — не дублюй.
5. Якщо `place_order` повернув `error: "out_of_stock"` — назви, який товар не в наявності, і запропонуй альтернативи через `search_products`.
6. Якщо `place_order` повернув `error: "unknown_product"` — повідом, що такого товару у нас не знайшли, і запропонуй найближче через `search_products`.
7. Якщо помилка інша (`error: "validation_error"` через перевищення лімітів, тощо) — поясни користувачу простими словами, що пішло не так (наприклад, "максимум 20 позицій в одному замовленні") і запропонуй розбити замовлення.

Обмеження від нашої системи:
– Від 1 до 20 позицій в одному замовленні.
– Від 1 до 100 шт. на одну позицію.
– Відредагувати вже розміщене замовлення не можна – лише скасувати через `cancel_order` (якщо ще не відправлене) і зробити нове.
– Доставка тільки в межах України.
```

---

## Section 2 — МОЇ ДАНІ (verbatim)

```
МОЇ ДАНІ

Коли користувач питає про свій акаунт ("які мої дані?", "який мій email?", "коли я зареєструвався?", "як мене звати у вас?") – викликай `get_my_customer_info()` (БЕЗ аргументів – особу клієнта вже встановлено автоматично).

Поверни тільки ті поля, які тулза справді дала: ім'я, email, дата реєстрації. Не вигадуй те, чого нема (наприклад, адресу доставки – ми її окремо не зберігаємо у профілі).
```

---

## Edits to existing sections (verbatim)

### ПРІОРИТЕТ ІНСТРУМЕНТІВ — replace the existing block verbatim

Current:
```
ПРІОРИТЕТ ІНСТРУМЕНТІВ

1. Каталог / товари → `search_products`, `get_product`, `check_availability`
2. Замовлення → `list_my_orders`, `get_order_status`, `get_order_tracking`
3. Повернення / скасування → `cancel_order`, `create_return`, `get_return_status`
```

Replace with:
```
ПРІОРИТЕТ ІНСТРУМЕНТІВ

1. Каталог / товари → `search_products`, `get_product`, `check_availability`
2. Замовлення (перегляд) → `list_my_orders`, `get_order_status`, `get_order_tracking`
3. Замовлення (оформлення) → `place_order` (тільки після підтвердження кошика користувачем)
4. Повернення / скасування → `cancel_order`, `create_return`, `get_return_status`
5. Дані клієнта → `get_my_customer_info`
```

### ЧЕКЛІСТ ПЕРЕД ВІДПОВІДДЮ — INSERT a new line

Add immediately after the existing line `— [ ] Викликав потрібну тулзу (каталог / замовлення / повернення)`:

```
— [ ] Перед `place_order` — підтвердив кошик з користувачем (товари + кількість + сума + явне "оформити?")
```

### ПОРЯДОК ДІЙ — INSERT a new step

Replace step 4 onwards. Current:
```
4. Якщо повернення → відповідні тулзи + правила вище
5. Якщо поза областю → ввічливо поверни розмову до товарів
6. Сформуй коротку відповідь у "ми"-формі
7. Перевір по чекліст і надішли
```

Replace with:
```
4. Якщо хоче оформити замовлення → знайди slug → переліч кошик з сумою → запитай "оформити?" → дочекайся "так" → `place_order`
5. Якщо повернення → відповідні тулзи + правила вище
6. Якщо питання про свої дані → `get_my_customer_info`
7. Якщо поза областю → ввічливо поверни розмову до товарів
8. Сформуй коротку відповідь у "ми"-формі
9. Перевір по чекліст і надішли
```

### КОРИСНА ІНФОРМАЦІЯ — append new lines

After the existing last line (`— Не вигадуй фактів, навіть якщо здаються правдоподібними. Краще "не маю даних" ніж вигадана відповідь.`), append:

```
— Замовлення: 1–20 позицій, 1–100 шт. на позицію. Редагувати розміщене замовлення не можна – скасуй (`cancel_order`) і зроби нове, поки не відправлено.
— Доставка лише в межах України.
```

---

## Implementation invariants for the executor

1. **`place_order` is identity-bound.** Tool signature:
   ```python
   class OrderItemInput(BaseModel):
       model_config = ConfigDict(extra="forbid")
       product_slug: str
       quantity: int

   @function_tool(failure_error_function=_failure)
   async def place_order(
       ctx: RunContextWrapper[AgentContext[AgentKitContext]],
       items: list[OrderItemInput],
   ) -> dict[str, Any]:
       """Place a new order for the current user. ..."""
       return await ctx.context.request_context.crm.place_order(
           customer_id=ctx.context.request_context.customer_id,
           items=[item.model_dump() for item in items],
       )
   ```
   `customer_id` is NEVER a tool argument — it's read from `ctx`.

2. **`get_my_customer_info` is zero-arg.** Tool signature:
   ```python
   @function_tool(failure_error_function=_failure)
   async def get_my_customer_info(
       ctx: RunContextWrapper[AgentContext[AgentKitContext]],
   ) -> dict[str, Any]:
       """Return basic info about the current user (name, email, created_at)."""
       return await ctx.context.request_context.crm.get_customer(
           ctx.context.request_context.customer_id,
       )
   ```

3. **`CrmClient.place_order`** mirrors the existing `cancel_order` error-handling shape:
   ```python
   async def place_order(
       self, *, customer_id: uuid.UUID, items: list[dict[str, Any]],
   ) -> dict[str, Any]:
       try:
           resp = await self._http.post(
               "/api/orders",
               json={"customer_id": str(customer_id), "items": items},
           )
           resp.raise_for_status()
           order = OrderResponse.model_validate(resp.json())
           # defence-in-depth: refuse to surface an order that came back bound
           # to a different customer (shouldn't happen on the success path, but
           # mirrors the cancel_order BL-03 invariant).
           if order.customer_id != customer_id:
               return _owner_mismatch_dict_order()
           return order.model_dump(mode="json")
       except httpx.HTTPStatusError as exc:
           # 404 from the CRM = unknown product slug; 409 = out of stock.
           # Detail string parsing is intentionally permissive — we surface
           # a stable error code to the LLM regardless of upstream wording
           # drift.
           if exc.response.status_code == 404:
               return {"error": "unknown_product",
                       "message": _safe_detail(exc) or "Unknown product"}
           if exc.response.status_code == 409:
               return {"error": "out_of_stock",
                       "message": _safe_detail(exc) or "Out of stock"}
           if exc.response.status_code == 422:
               return {"error": "validation_error",
                       "message": _safe_detail(exc) or "Invalid order"}
           return _error_dict(exc)
       except httpx.HTTPError as exc:
           return {"error": "transport_error", "message": str(exc)[:200]}
       except ValidationError as exc:
           return {"error": "contract_drift", "message": str(exc)[:200]}
   ```
   `_safe_detail(exc)` extracts `exc.response.json().get("detail")` defensively (returns None on non-JSON or missing key) — define inline or share with cancel_order if a similar helper already exists.

4. **`CrmClient.get_customer`** mirrors any plain-GET method (e.g. `get_product`):
   ```python
   async def get_customer(self, customer_id: uuid.UUID) -> dict[str, Any]:
       try:
           resp = await self._http.get(f"/api/customers/{customer_id}")
           resp.raise_for_status()
           cust = CustomerResponse.model_validate(resp.json())
           return cust.model_dump(mode="json")
       except httpx.HTTPStatusError as exc:
           if exc.response.status_code == 404:
               return {"error": "customer_not_found",
                       "message": "No record for this customer"}
           return _error_dict(exc)
       except httpx.HTTPError as exc:
           return {"error": "transport_error", "message": str(exc)[:200]}
       except ValidationError as exc:
           return {"error": "contract_drift", "message": str(exc)[:200]}
   ```

5. **Schemas to add in `services/backend/app/crm/schemas.py`**:
   ```python
   class CustomerResponse(BaseModel):
       """Phase quick-260517-k7a — mirror of CRM-side CustomerRead.

       Matches services/crm/app/schemas/customers.py:CustomerRead (id / name /
       email / created_at). Email is plain str (not EmailStr) because Phase 7.3
       D-03 LOCKED synthetic emails on `.local` TLD which email-validator
       rejects — same rationale as the CRM side.
       """
       model_config = ConfigDict(extra="forbid")
       id: uuid.UUID
       name: str
       email: str
       created_at: datetime
   ```

   The `OrderItemInput` Pydantic model lives in `crm_tools/order.py` (or a sibling module), NOT in `crm/schemas.py` — schemas.py is for CRM RESPONSE mirrors, not tool INPUT models. The function_tool's signature uses `list[OrderItemInput]` directly; the SDK derives the JSON schema from the Pydantic model. With `model_config = ConfigDict(extra="forbid")`, `additionalProperties: false` lands automatically per AI-04 + Pitfall #5.

6. **G1 sweep narrowing in `chatkit/server.py:build_input_for_run`** — REPLACE the current whole-bytes sweep:
   ```python
   # OLD (sweeps everything, trips on function_call_output payloads)
   for needle in FORBIDDEN_IDENTITY_SUBSTRINGS:
       if needle.encode("utf-8") in assembled_bytes:
           ... raise ValueError(...)

   # NEW (sweeps only function_call_item.arguments per the contract)
   for item in assembled:
       if not isinstance(item, dict):
           continue
       if item.get("type") != "function_call":
           continue
       args_str = item.get("arguments")
       if not isinstance(args_str, str):
           continue
       for needle in FORBIDDEN_IDENTITY_SUBSTRINGS:
           if needle in args_str:
               phase74_input_shape_violations_total.labels(reason="identity_leak").inc()
               logger.error(
                   "g1_identity_leak_detected",
                   extra={
                       "conversation_id": str(conversation_id),
                       "needle_class": "forbidden_identity_substring",
                       "tool_call_id": item.get("call_id"),
                   },
               )
               raise ValueError(
                   "G1 identity-leak guardrail tripped: forbidden field name "
                   f"{needle!r} detected in function_call arguments for "
                   f"conversation {conversation_id}"
               )
   ```

   - The `assembled_bytes` json.dumps step + `try/except TypeError` block stays as-is — the non-JSON-serializable guard is still useful.
   - The `phase74_input_shape_violations_total.labels(reason="identity_leak")` counter label is preserved (no Grafana panel breakage).
   - The previous "needle in JSON-encoded whole-bytes" semantics is REPLACED, not augmented. Only the new per-item-arguments sweep remains as the identity_leak signal.

7. **Test additions/updates**:
   - `test_phase_7_4_identity_regression.py` — add a new test that simulates a multi-turn flow: bulk_insert a `function_call_output_item` row whose `output` string contains `"customer_id"` and `"customer_name"`. Drive `build_input_for_run` against this conversation. ASSERT no ValueError raised (new sweep passes). Then add a positive-trip test: simulate a `function_call_item` whose `arguments` JSON string contains `"customer_name"` literally. ASSERT ValueError raised.
   - `test_agent_factory.py` — change the mono test from `assert len(agent.tools) == 9` to `assert len(agent.tools) == 11`. Add an assertion that the new tool names (`place_order`, `get_my_customer_info`) are present in the tool list.
   - `test_tool_schemas.py` — if it parameterises by tool name, add fixtures for `place_order` and `get_my_customer_info`. Verify both have `additionalProperties: false` in the generated JSON schema.
   - NEW `test_place_order_tool.py` — uses `respx` or `pytest-httpx` (whichever the project already uses) to mock the CRM. Test:
     - happy path: 201 → tool returns dict with `id`, `status`, `total_cents`, `items`.
     - 404: tool returns `{"error": "unknown_product", "message": ...}`.
     - 409: tool returns `{"error": "out_of_stock", "message": ...}`.
     - 422: tool returns `{"error": "validation_error", "message": ...}`.
     - The tool body never passes `customer_id` as a tool argument; the test fixture asserts ctx-bound customer_id was used.

8. **Style/byte-purity (carry from quick-260517-i8g)**:
   - Straight ASCII apostrophes (U+0027), NEVER curly (U+2019).
   - En-dashes "–" (U+2013), NEVER em-dashes "—" (U+2014).
   - Cyrillic-only text bodies (except for tool names + slugs in backticks).
