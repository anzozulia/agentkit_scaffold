"""Backend-side hand-written Pydantic mirrors of the CRM REST surface (D-15).

NO codegen. The CRM lives at services/crm/app/schemas/{orders,products,returns}.py;
backend hand-mirrors the response shapes here. An integration test in
test_crm_client.py round-trips a real CRM-shaped JSON to catch drift.
"""
from __future__ import annotations
