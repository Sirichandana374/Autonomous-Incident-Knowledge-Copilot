"""Playwright End-to-End test for the Autonomous Incident & Knowledge Copilot."""

import os

import pytest

BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:3000")


@pytest.mark.skipif(
    os.getenv("RUN_E2E", "false").lower() != "true",
    reason="Set RUN_E2E=true with running Docker Compose stack to execute Playwright E2E tests.",
)
def test_full_incident_investigation_and_approval_e2e(page):
    # 1. Register / Login
    page.goto(f"{BASE_URL}/login")
    page.get_by_text("Register account").click()
    page.locator("input").nth(0).fill("E2E Admin")
    page.locator("input").nth(1).fill("E2E Org")
    page.locator('input[type="email"]').fill("e2e@acme-sre.local")
    page.locator('input[type="password"]').fill("CopilotE2E123!")
    page.get_by_role("button", name="Create Account").click()
    page.wait_for_url(f"{BASE_URL}/")

    # 2. Create Incident
    page.get_by_role("link", name="Incidents").click()
    page.get_by_placeholder("Incident title (e.g., Login API HTTP 500)").fill("Login API HTTP 500")
    page.get_by_placeholder("Detailed symptoms...").fill("Users unable to login; Redis timeout.")
    page.get_by_role("button", name="Create").click()

    # 3. Trigger Investigation
    page.get_by_role("button", name="Investigate").first.click()
    page.get_by_role("button", name="Start Autonomous Investigation").click()

    # 4. Approve in HITL Queue
    page.get_by_role("link", name="Approvals").click()
    approve_btn = page.get_by_role("button", name="Approve & Resume")
    approve_btn.first.wait_for(timeout=15000)
    approve_btn.first.click()
