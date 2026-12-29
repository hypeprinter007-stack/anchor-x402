import asyncio
import unittest

from x402.schemas.hooks import AbortResult

from middleware.policy import InMemoryBudget, PaymentGuard, PaymentPolicy


class Req:
    def __init__(self, pay_to="0xRecipient", amount="1000000", **extra):
        self.pay_to = pay_to
        self.amount = amount
        self.network = "eip155:8453"
        self.asset = "usdc"
        for k, v in extra.items():
            setattr(self, k, v)


class Ctx:
    def __init__(self, req):
        self.selected_requirements = req
        self.payment_required = None


class Screen:
    def __init__(self, verdict=None, error=None):
        self.verdict = verdict or {"recommendation": "allow", "risk_score": 0}
        self.error = error
        self.calls = []

    async def __call__(self, pay_to):
        self.calls.append(pay_to)
        if self.error:
            raise self.error
        return self.verdict


def run(coro):
    return asyncio.run(coro)


class GuardTests(unittest.TestCase):
    def test_allow_returns_none_and_screens_exact_pay_to(self):
        screen = Screen()
        guard = PaymentGuard(screen)
        result = run(guard(Ctx(Req(pay_to="0xRecipient", amount="1000"))))
        self.assertIsNone(result)
        self.assertEqual(screen.calls, ["0xRecipient"])

    def test_block_aborts_before_any_budget_charge(self):
        budget = InMemoryBudget(limit=1000)
        blocked = PaymentGuard(
            Screen({"recommendation": "block", "risk_score": 100}),
            PaymentPolicy(budget=budget, budget_key="k"),
        )
        result = run(blocked(Ctx(Req(amount="600"))))
        self.assertIsInstance(result, AbortResult)
        self.assertEqual(result.reason, "flagged_recipient")
        # The full budget is still available after a blocked payment.
        allowed = PaymentGuard(Screen(), PaymentPolicy(budget=budget, budget_key="k"))
        self.assertIsNone(run(allowed(Ctx(Req(amount="600")))))
        self.assertEqual(run(allowed(Ctx(Req(amount="600")))).reason, "budget_exceeded")

    def test_review_held_by_default(self):
        guard = PaymentGuard(Screen({"recommendation": "review", "risk_score": 40}))
        result = run(guard(Ctx(Req())))
        self.assertEqual(result.reason, "flagged_recipient")

    def test_partial_allow_is_held(self):
        guard = PaymentGuard(
            Screen({"recommendation": "allow", "partial": True, "risk_score": 0})
        )
        result = run(guard(Ctx(Req())))
        self.assertEqual(result.reason, "flagged_recipient")

    def test_amount_cap_blocks_before_screening(self):
        screen = Screen()
        guard = PaymentGuard(screen, PaymentPolicy(max_amount_atomic=1000))
        result = run(guard(Ctx(Req(amount="1001"))))
        self.assertEqual(result.reason, "exceeds_cap")
        self.assertEqual(screen.calls, [])

    def test_recipient_allowlist_blocks_before_screening(self):
        screen = Screen()
        guard = PaymentGuard(
            screen,
            PaymentPolicy(allowed_recipients=frozenset({"0xOther"})),
        )
        result = run(guard(Ctx(Req(pay_to="0xRecipient"))))
        self.assertEqual(result.reason, "recipient_not_allowed")
        self.assertEqual(screen.calls, [])

    def test_screen_error_blocks_by_default(self):
        guard = PaymentGuard(Screen(error=RuntimeError("anchor down")))
        result = run(guard(Ctx(Req())))
        self.assertEqual(result.reason, "screen_unavailable")

    def test_screen_error_can_be_explicitly_allowed(self):
        guard = PaymentGuard(
            Screen(error=RuntimeError("anchor down")),
            PaymentPolicy(on_error="allow"),
        )
        self.assertIsNone(run(guard(Ctx(Req()))))

    def test_budget_exhausted_blocks(self):
        budget = InMemoryBudget(limit=1000)
        guard = PaymentGuard(
            Screen(), PaymentPolicy(budget=budget, budget_key="k")
        )
        self.assertIsNone(run(guard(Ctx(Req(amount="600")))))
        self.assertEqual(run(guard(Ctx(Req(amount="600")))).reason, "budget_exceeded")

    def test_missing_amount_is_invalid_request(self):
        guard = PaymentGuard(Screen())
        result = run(guard(Ctx(Req(amount=None, max_amount_required=None))))
        self.assertEqual(result.reason, "invalid_request")

    def test_v1_max_amount_required_is_supported(self):
        guard = PaymentGuard(Screen())
        req = Req()
        del req.amount
        req.max_amount_required = "250"
        self.assertIsNone(run(guard(Ctx(req))))


class RealX402ContextTests(unittest.TestCase):
    def test_guard_accepts_real_payment_creation_context(self):
        from x402.schemas.hooks import PaymentCreationContext
        from x402.schemas.payments import PaymentRequirements, PaymentRequired

        requirement = PaymentRequirements(
            scheme="exact",
            network="eip155:8453",
            asset="usdc",
            amount="250000",
            pay_to="0xRecipient",
            max_timeout_seconds=60,
        )
        payment_required = PaymentRequired(accepts=[requirement])
        context = PaymentCreationContext(
            payment_required=payment_required,
            selected_requirements=requirement,
        )
        screen = Screen()
        guard = PaymentGuard(screen)
        self.assertIsNone(run(guard(context)))
        self.assertEqual(screen.calls, ["0xRecipient"])

    def test_real_context_block_returns_abortresult(self):
        from x402.schemas.hooks import PaymentCreationContext
        from x402.schemas.payments import PaymentRequirements, PaymentRequired

        requirement = PaymentRequirements(
            scheme="exact",
            network="eip155:8453",
            asset="usdc",
            amount="250000",
            pay_to="0xRecipient",
            max_timeout_seconds=60,
        )
        context = PaymentCreationContext(
            payment_required=PaymentRequired(accepts=[requirement]),
            selected_requirements=requirement,
        )
        result = run(PaymentGuard(Screen({"recommendation": "block"}))(context))
        self.assertIsInstance(result, AbortResult)
        self.assertEqual(result.reason, "flagged_recipient")


if __name__ == "__main__":
    unittest.main()
