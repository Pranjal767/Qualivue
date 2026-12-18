import base64
import io
import json
import os
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from google import genai
from PIL import Image

from app.main import app
from app.ocr import MAX_BYTES, MAX_REQUEST_BYTES

SDK_CLIENT = genai.Client
OCR_PATH = "/api/v1/labels/extract"


def image_bytes(format="PNG", size=(90, 60)):
    output = io.BytesIO()
    image = Image.new("RGB", size, "white")
    metadata = Image.Exif()
    metadata[270] = "fixture metadata to strip"
    image.save(output, format, exif=metadata)
    return output.getvalue()


def gemini_result(text, *, finish="STOP"):
    result = {"finishReason": finish}
    if text is not None:
        result["content"] = {"role": "model", "parts": [{"text": text}]}
    return httpx.Response(200, json={"candidates": [result]})


class OcrTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {
            "GEMINI_API_KEY": "test-key",
            "GEMINI_MODEL": "gemini-test-model",
            "OFF_ENABLED": "false",
            "SUPABASE_URL": "",
            "SUPABASE_SECRET_KEY": "",
        }))
        self.client = self.enterContext(TestClient(app))
        self.requests = []
        self.provider = lambda request: gemini_result("{}")

        def intercept(request):
            self.requests.append(request)
            return self.provider(request)

        def sdk_with_mock_transport(**options):
            transport = httpx.MockTransport(intercept)
            options["http_options"] = options["http_options"].model_copy(update={
                "httpx_async_client": httpx.AsyncClient(transport=transport),
            })
            return SDK_CLIENT(**options)

        self.enterContext(patch("app.ocr.genai.Client", side_effect=sdk_with_mock_transport))

    def extract(self, image=None, mime_type="image/png"):
        return self.client.post(
            OCR_PATH,
            files={"image": ("fixture.png", image if image is not None else image_bytes(), mime_type)},
        )

    def test_complete_draft_and_reviewed_edits_use_assessment_endpoint(self):
        scanned = {
            "name": "Example cereal",
            "category": "cereals",
            "ingredients_text": "Oats, sugar, sunflower oil, salt",
            "allergens_text": "Contains oats. May contain wheat.",
            "details": {"brand": "Example Brand", "net_quantity": "250 g", "servings_per_container": "5"},
            "nutrition": [
                {"basis": "per_100_g", "values": {"total_sugars": 5, "saturated_fat": 1, "sodium": 0}},
                {
                    "basis": "per_serving", "serving_size": {"value": 50, "unit": "g"},
                    "values": {"total_sugars": 2.5},
                },
            ],
        }
        self.provider = lambda request: gemini_result(json.dumps(scanned))
        draft_response = self.extract()
        self.assertEqual(draft_response.status_code, 200)
        self.assertEqual(draft_response.headers["cache-control"], "no-store")
        draft = draft_response.json()
        self.assertEqual(draft["label"]["nutrition"][1]["serving_size"], {"value": 50, "unit": "g"})
        self.assertEqual(draft["label"]["nutrition"][0]["values"]["sodium"], 0)
        self.assertEqual(draft["label"]["allergens_text"], scanned["allergens_text"])
        self.assertEqual(draft["details"]["brand"], "Example Brand")
        self.assertEqual(draft["extraction_status"], "complete")
        self.assertNotIn("rating", draft)

        outbound = self.requests[0]
        self.assertEqual(outbound.headers["x-goog-api-key"], "test-key")
        self.assertTrue(outbound.url.path.endswith("/models/gemini-test-model:generateContent"))
        body = json.loads(outbound.content)
        self.assertEqual(body["generationConfig"]["responseMimeType"], "application/json")
        self.assertIn("nutrition", body["generationConfig"]["responseJsonSchema"]["properties"])
        inline = body["contents"][0]["parts"][0]["inlineData"]
        self.assertEqual(inline["mime_type"], "image/jpeg")
        encoded = inline["data"]
        decoded = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        with Image.open(io.BytesIO(decoded)) as sanitized:
            self.assertEqual(sanitized.format, "JPEG")
            self.assertNotIn(270, sanitized.getexif())

        draft["label"]["nutrition"][0]["values"]["total_sugars"] = 16
        result = self.client.post("/api/v1/labels/analyze", json={
            "label": draft["label"], "source": "confirmed_ocr",
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["rating"]["stars"], 4)
        self.assertEqual(result.json()["provenance"][0]["source"], "confirmed_ocr")
        self.assertEqual(len(self.requests), 1)

    def test_partial_draft_preserves_valid_fields_and_flags_invalid_values(self):
        self.provider = lambda request: gemini_result(json.dumps({
            "name": "Field test",
            "category": "unsupported",
            "ingredients_text": "Oats",
            "nutrition": [
                {"basis": "per_100_g", "values": {"total_sugars": -2, "saturated_fat": 200, "sodium": 0, "fibre": True}},
                {"basis": "per_100_g", "values": {"sodium": 50}},
                {"basis": "per_serving", "serving_size": {"value": 0, "unit": "g"}, "values": {"protein": 2}},
            ],
        }))
        response = self.extract()
        self.assertEqual(response.status_code, 200)
        draft = response.json()
        self.assertEqual(draft["extraction_status"], "partial")
        self.assertIsNone(draft["label"]["category"])
        self.assertEqual(draft["label"]["nutrition"][0]["values"], {"sodium": 0})
        self.assertEqual(draft["label"]["nutrition"][1]["values"], {"protein": 2})
        self.assertIsNone(draft["label"]["nutrition"][1]["serving_size"])
        self.assertEqual({warning["field"] for warning in draft["warnings"]}, {
            "category", "allergens_text", "nutrition.total_sugars", "nutrition.saturated_fat",
            "nutrition.fibre", "nutrition.basis", "nutrition.serving_size",
        })

    def test_unreadable_blocked_and_non_json_model_outputs(self):
        for text, finish in ((None, "SAFETY"), ('{"nutrition":[]}', "STOP"), ("{", "STOP"), ("{}", "MAX_TOKENS")):
            with self.subTest(finish=finish, text=text):
                self.provider = lambda request: gemini_result(text, finish=finish)
                response = self.extract()
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "unreadable_image")

    def test_rejects_invalid_uploads_before_calling_gemini(self):
        responses = [
            (self.extract(b"not an image"), 422, "unreadable_image"),
            (self.extract(mime_type="image/jpeg"), 415, "unsupported_image"),
            (self.extract(b"x" * (MAX_BYTES + 1)), 413, "image_too_large"),
            (self.extract(image_bytes(size=(4001, 4000))), 413, "image_too_large"),
            (self.client.post(OCR_PATH, files={"wrong": ("label.png", image_bytes(), "image/png")}), 422, "invalid_input"),
        ]
        for response, status, code in responses:
            self.assertEqual(response.status_code, status)
            self.assertEqual(response.json()["error"]["code"], code)
        self.assertEqual(self.requests, [])

    def test_streaming_upload_limit_without_content_length(self):
        boundary = "talk4food-test"
        opening = (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"label.png\"\r\n"
            "Content-Type: image/png\r\n\r\n"
        ).encode()
        body = iter([opening, b"x" * (MAX_REQUEST_BYTES // 2), b"x" * (MAX_REQUEST_BYTES // 2)])
        response = self.client.post(
            OCR_PATH, content=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )
        self.assertEqual(response.status_code, 413)
        self.assertEqual(self.requests, [])

    def test_rate_limit_passes_backoff_without_provider_details(self):
        self.provider = lambda request: httpx.Response(
            429, headers={"Retry-After": "12"},
            json={"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message": "private provider detail"}},
        )
        response = self.extract()
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["retry-after"], "12")
        self.assertEqual(response.json()["error"]["code"], "rate_limited")
        self.assertNotIn("private provider detail", response.text)
        self.assertEqual(len(self.requests), 1)

    def test_provider_failure_and_timeout_preserve_manual_entry(self):
        def timeout(request):
            raise httpx.ReadTimeout("private provider detail", request=request)

        for provider in (
            lambda request: httpx.Response(
                403, json={"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "private provider detail"}},
            ),
            timeout,
        ):
            self.provider = provider
            response = self.extract()
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["error"]["code"], "provider_unavailable")
            self.assertNotIn("private provider detail", response.text)
