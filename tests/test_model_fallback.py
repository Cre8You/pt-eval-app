import unittest
from types import SimpleNamespace

from pt_app_utils import generate_with_fallback
from pt_app_utils import order_candidate_models
from pt_app_utils import should_try_next_model
from pt_app_utils import summarize_gemini_error_detail


class ApiError(Exception):
    def __init__(self, code, status, message):
        super().__init__(f"{code} {status}. {message}")
        self.code = code
        self.status = status
        self.message = message


class _Models:
    def __init__(self, behavior):
        self.behavior = behavior
        self.tried = []

    def generate_content(self, model, contents, config=None):
        self.tried.append(model)
        result = self.behavior.get(model)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(text=result)


class ModelFallbackTest(unittest.TestCase):
    def test_orders_available_models(self):
        available = ["models/gemini-2.5-flash", "models/gemini-3-flash-preview", "models/gemini-2.5-flash-image", "models/gemini-9-flash"]
        self.assertEqual(
            order_candidate_models(available),
            ["gemini-9-flash", "gemini-3-flash-preview", "gemini-2.5-flash"],
        )

    def test_uses_preferred_list_when_listing_fails(self):
        self.assertEqual(order_candidate_models([])[0], "gemini-3.8-flash")

    def test_manual_choice_goes_first(self):
        self.assertEqual(order_candidate_models(["gemini-2.5-flash", "gemini-3-flash-preview"], first="gemini-2.5-flash")[0], "gemini-2.5-flash")

    def test_falls_back_on_not_found_and_quota(self):
        models = _Models({
            "a": ApiError(404, "NOT_FOUND", "models/a is not found"),
            "b": ApiError(429, "RESOURCE_EXHAUSTED", "Quota exceeded"),
            "c": "ok",
        })
        response, used, failures = generate_with_fallback(SimpleNamespace(models=models), ["a", "b", "c"], "hi")
        self.assertEqual((response.text, used), ("ok", "c"))
        self.assertEqual([m for m, _ in failures], ["a", "b"])

    def test_stops_on_invalid_key(self):
        models = _Models({"a": ApiError(400, "INVALID_ARGUMENT", "API key not valid."), "b": "ok"})
        with self.assertRaises(ApiError):
            generate_with_fallback(SimpleNamespace(models=models), ["a", "b"], "hi")
        self.assertEqual(models.tried, ["a"])

    def test_network_error_is_not_retried(self):
        self.assertFalse(should_try_next_model(TimeoutError("timed out")))

    def test_error_detail_hides_key(self):
        detail = summarize_gemini_error_detail(ApiError(400, "INVALID_ARGUMENT", "bad request key=AIzaSyABCDEFGHIJKLMN"))
        self.assertIn("400", detail)
        self.assertNotIn("AIzaSyABCDEFGHIJKLMN", detail)

    def test_paid_key_tries_pro_first_then_flash(self):
        from pt_app_utils import order_paid_candidate_models
        available = ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-9.9-pro-preview", "gemini-3.6-flash", "gemini-2.5-pro-preview-tts"]
        ordered = order_paid_candidate_models(available)
        self.assertEqual(ordered[:2], ["gemini-9.9-pro-preview", "gemini-2.5-pro"])
        self.assertNotIn("gemini-2.5-pro-preview-tts", ordered)
        self.assertEqual(ordered[2:], ["gemini-3.6-flash", "gemini-2.5-flash"])

    def test_newest_models_come_first(self):
        from pt_app_utils import order_paid_candidate_models
        available = [
            "gemini-2.5-flash", "gemini-3.1-pro-preview", "gemini-3.1-pro-preview-customtools", "gemini-3.5-flash",
            "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.7-flash", "gemini-3.8-flash", "gemini-4-argon",
            "gemini-embedding-2", "gemini-robotics-er-2-preview",
        ]
        flash = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite"]
        self.assertEqual(order_candidate_models(available), flash)
        self.assertEqual(order_paid_candidate_models(available), ["gemini-3.1-pro-preview"] + flash)

    def test_falls_back_when_model_is_overloaded(self):
        for code, status in ((503, "UNAVAILABLE"), (500, "INTERNAL"), (504, "DEADLINE_EXCEEDED")):
            with self.subTest(code=code):
                models = _Models({"new": ApiError(code, status, "high demand"), "old": "ok"})
                response, used, _ = generate_with_fallback(SimpleNamespace(models=models), ["new", "old"], "hi")
                self.assertEqual((response.text, used), ("ok", "old"))

    def test_free_key_never_uses_pro(self):
        self.assertNotIn("gemini-2.5-pro", order_candidate_models(["gemini-2.5-pro", "gemini-2.5-flash"]))

    def test_thinking_settings_by_model(self):
        from pt_app_utils import build_thinking_settings
        self.assertEqual(build_thinking_settings("gemini-3.6-flash"), {"thinking_level": "LOW"})
        self.assertEqual(build_thinking_settings("gemini-3-flash-preview"), {"thinking_level": "LOW"})
        self.assertEqual(build_thinking_settings("gemini-2.5-flash"), {"thinking_budget": 512})
        self.assertIsNone(build_thinking_settings("gemini-2.5-flash-lite"))
        self.assertIsNone(build_thinking_settings("gemini-2.5-pro"))

    def test_fast_mode_sends_thinking_config(self):
        seen = []

        class Models:
            def generate_content(self, model, contents, config=None):
                seen.append(config)
                return SimpleNamespace(text="ok")

        generate_with_fallback(SimpleNamespace(models=Models()), ["gemini-3.6-flash"], "hi")
        self.assertEqual(seen[0].thinking_config.thinking_level.value, "LOW")

    def test_retries_same_model_without_thinking_when_rejected(self):
        seen = []

        class Models:
            def generate_content(self, model, contents, config=None):
                seen.append((model, config))
                if config is not None:
                    raise ApiError(400, "INVALID_ARGUMENT", "thinking_level is not supported for this model")
                return SimpleNamespace(text="ok")

        response, used, failures = generate_with_fallback(SimpleNamespace(models=Models()), ["gemini-3.6-flash", "gemini-2.5-flash"], "hi")
        self.assertEqual(used, "gemini-3.6-flash")
        self.assertEqual([m for m, _ in seen], ["gemini-3.6-flash", "gemini-3.6-flash"])
        self.assertIsNone(seen[1][1])


if __name__ == "__main__":
    unittest.main()
