import http.cookiejar
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from src import server


class LocalEventCreationTests(unittest.TestCase):
    def test_local_user_can_create_and_persist_event(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory) / "data"
            data_file = data_dir / "program.json"
            data_dir.mkdir()
            data_file.write_text('{"events": []}', encoding="utf-8")

            with (
                patch.object(server, "DATA_DIR", data_dir),
                patch.object(server, "DATA_FILE", data_file),
                patch.dict(os.environ, {"LOCAL_AUTH_BYPASS": "true", "RENDER": ""}),
            ):
                httpd = server.ConniHTTPServer(("127.0.0.1", 0), server.ConniHandler)
                worker = threading.Thread(target=httpd.serve_forever, daemon=True)
                worker.start()
                base_url = f"http://127.0.0.1:{httpd.server_port}"
                cookies = http.cookiejar.CookieJar()
                client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookies))

                try:
                    login_request = urllib.request.Request(
                        f"{base_url}/auth/local-login",
                        data=json.dumps({"name": "Local Tester"}).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with client.open(login_request) as response:
                        self.assertEqual(response.status, 204)

                    create_request = urllib.request.Request(
                        f"{base_url}/api/events",
                        data=json.dumps({"name": "New Local Event"}).encode(),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with client.open(create_request) as response:
                        self.assertEqual(response.status, 201)
                        created_event = json.loads(response.read())["event"]

                    self.assertEqual(created_event["name"], "New Local Event")
                    saved_data = json.loads(data_file.read_text(encoding="utf-8"))
                    self.assertEqual(saved_data["events"], [created_event])
                finally:
                    httpd.shutdown()
                    httpd.server_close()
                    worker.join()

    def test_only_event_or_program_item_creator_can_change_always_show(self):
        event = {
            "id": "event-1",
            "name": "Permission Test",
            "creatorId": "event-owner-id",
            "creatorLogin": "event-owner",
            "authorizedUsers": [
                {"id": "item-owner-id", "login": "item-owner"},
                {"id": "editor-id", "login": "editor"},
            ],
            "locations": [{"name": "Room"}],
            "program": [{
                "name": "Session",
                "desc": "Description",
                "contributers": ["event-owner", "item-owner", "editor"],
                "languages": ["English"],
                "location": "Room",
                "date": "2030-05-10",
                "start": "09:00",
                "end": "10:00",
                "duration": 60,
                "itemCreatorId": "item-owner-id",
                "itemCreatorLogin": "item-owner",
                "itemCreatorProvider": "github",
            }],
            "topics": [],
        }

        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory) / "data"
            data_file = data_dir / "program.json"
            data_dir.mkdir()
            data_file.write_text(json.dumps({"events": [event]}), encoding="utf-8")
            current_user = {"id": "editor-id", "login": "editor", "provider": "github"}

            with (
                patch.object(server, "DATA_DIR", data_dir),
                patch.object(server, "DATA_FILE", data_file),
                patch.dict(os.environ, {"RENDER": ""}, clear=True),
                patch.object(server.ConniHandler, "authenticated_user", lambda _self: current_user),
            ):
                httpd = server.ConniHTTPServer(("127.0.0.1", 0), server.ConniHandler)
                worker = threading.Thread(target=httpd.serve_forever, daemon=True)
                worker.start()
                base_url = f"http://127.0.0.1:{httpd.server_port}"

                def set_always_show(user, value):
                    nonlocal current_user
                    current_user = user
                    request_body = {
                        "itemType": "program",
                        "targetType": "program",
                        "itemName": "Session",
                        "name": "Session",
                        "description": "Description",
                        "contributors": ["event-owner", "item-owner", "editor"],
                        "languages": ["English"],
                        "location": "Room",
                        "date": "2030-05-10",
                        "start": "09:00",
                        "end": "10:00",
                    }
                    if value is not None:
                        request_body["alwaysShow"] = value
                    request = urllib.request.Request(
                        f"{base_url}/api/items?eventId=event-1",
                        data=json.dumps(request_body).encode(),
                        headers={"Content-Type": "application/json"},
                        method="PUT",
                    )
                    return urllib.request.urlopen(request)

                try:
                    editor = {"id": "editor-id", "login": "editor", "provider": "github"}
                    item_owner = {"id": "item-owner-id", "login": "item-owner", "provider": "github"}
                    event_owner = {"id": "event-owner-id", "login": "event-owner", "provider": "github"}

                    with self.assertRaises(urllib.error.HTTPError) as denied_set:
                        set_always_show(editor, True)
                    self.assertEqual(denied_set.exception.code, 403)
                    denied_set.exception.close()

                    with set_always_show(item_owner, True) as response:
                        self.assertEqual(response.status, 200)

                    with self.assertRaises(urllib.error.HTTPError) as denied_unset:
                        set_always_show(editor, False)
                    self.assertEqual(denied_unset.exception.code, 403)
                    denied_unset.exception.close()

                    with set_always_show(editor, None) as response:
                        self.assertEqual(response.status, 200)
                    saved_item = json.loads(data_file.read_text(encoding="utf-8"))["events"][0]["program"][0]
                    self.assertTrue(saved_item["alwaysShow"])

                    with set_always_show(event_owner, False) as response:
                        self.assertEqual(response.status, 200)
                    saved_item = json.loads(data_file.read_text(encoding="utf-8"))["events"][0]["program"][0]
                    self.assertFalse(saved_item["alwaysShow"])
                finally:
                    httpd.shutdown()
                    httpd.server_close()
                    worker.join()


if __name__ == "__main__":
    unittest.main()
