import asyncio
import io
import json
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

USER = "7e819746-5baa-453f-8e0c-bee26e41bdb2"
TARGET = "2da98071-690c-42ca-847d-98b0c2cacfd6"
ROOT = "/api/v1/watch"
AUTH = {"Authorization": "Bearer test-identity"}
DRAFT = {
    "product": "Milk", "kind": "Local vendor", "party": "Fictional shop", "place": "Domlur, Bengaluru",
    "date": "2020-01-01", "observation": "Synthetic report for tests",
}


class WatchApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        app.state.watch_upload_slots = asyncio.Semaphore(2)
        self.identity = AsyncMock(return_value={"id": USER, "email_confirmed_at": "2020-01-01"})
        self.profile = "public"

        async def database(request, operation, **args):
            if operation == "profile":
                return self.profile
            if operation == "submit":
                return TARGET
            if operation == "role":
                return args["new_role"]
            raise AssertionError(operation)

        self.db = AsyncMock(side_effect=database)
        self.enterContext(patch("app.grievances.identity", self.identity))
        self.enterContext(patch("app.grievances.rpc", self.db))

    def test_anonymous_cannot_access_private_endpoints(self):
        paths = ["/grievances/mine", "/review", "/grievances/" + TARGET,
                 f"/grievances/{TARGET}/attachments/{USER}"]
        for path in paths:
            self.assertEqual(self.client.get(ROOT + path).status_code, 401)
        self.assertEqual(self.client.post(ROOT + "/grievances").status_code, 401)
        self.assertEqual(self.client.post(ROOT + f"/review/{TARGET}/decision").status_code, 401)
        self.identity.assert_not_awaited()

    def test_public_cannot_review_or_elevate_manipulated_metadata(self):
        self.identity.return_value["user_metadata"] = {"role": "administrator"}
        self.assertEqual(self.client.get(ROOT + "/review", headers=AUTH).status_code, 403)
        self.assertEqual(self.client.post(ROOT + f"/review/{TARGET}/decision", headers=AUTH).status_code, 403)
        self.assertEqual(self.client.post(ROOT + f"/admin/users/{USER}/role", headers=AUTH,
                                          json={"role": "reviewer"}).status_code, 403)
        self.assertTrue(all(call.args[1] == "profile" for call in self.db.await_args_list))

    def test_reviewer_cannot_grant_roles_and_admin_cannot_create_admin(self):
        self.profile = "reviewer"
        path = ROOT + f"/admin/users/{TARGET}/role"
        self.assertEqual(self.client.post(path, headers=AUTH, json={"role": "reviewer"}).status_code, 403)
        self.profile = "administrator"
        self.assertEqual(self.client.post(path, headers=AUTH, json={"role": "administrator"}).status_code, 422)
        self.assertEqual(self.client.post(path, headers=AUTH, json={"role": "reviewer"}).json(), {"role": "reviewer"})

    def test_email_confirmation_required(self):
        self.identity.return_value.pop("email_confirmed_at")
        self.assertEqual(self.client.get(ROOT + "/auth/me", headers=AUTH).status_code, 403)

    def submit(self, record, content=b"", mime="image/png"):
        files = {"record": (None, json.dumps(record))}
        if content:
            files["file"] = ("report.png", content, mime)
        return self.client.post(ROOT + "/grievances", headers=AUTH, files=files)

    def test_attachment_validation_and_safe_reencoding(self):
        stream = io.BytesIO()
        Image.new("RGB", (16, 16)).save(stream, "PNG")
        self.assertEqual(self.submit(DRAFT, stream.getvalue(), "image/jpeg").status_code, 415)
        self.assertEqual(self.submit(DRAFT, b"\x89PNG\r\n\x1a\n").status_code, 415)
        self.assertEqual(self.submit(DRAFT, b"%PDF-1.7", "application/pdf").status_code, 415)
        self.assertEqual(self.submit(DRAFT, b"x" * (5 * 1024 * 1024 + 1)).status_code, 413)
        self.assertEqual(self.submit(DRAFT, stream.getvalue() + b"private trailing data").status_code, 201)
        call = self.db.await_args
        self.assertEqual(call.kwargs["actor_id"], USER)
        self.assertTrue(call.kwargs["file_data"]["content"].startswith("/9j/"))
        self.assertNotEqual(call.kwargs["file_data"]["source_digest"], call.kwargs["file_data"]["digest"])

    def test_caller_cannot_supply_owner_or_status(self):
        self.assertEqual(self.submit({**DRAFT, "owner": TARGET}).status_code, 422)
        self.assertEqual(self.submit({**DRAFT, "status": "Published"}).status_code, 422)
