import copy
import json
import unittest
from unittest import mock

from release_years.nuvio import NuvioAccount, NuvioError, update_account
from release_years.web import WebError
from tests.fake_server import FakeServer
from tests.test_collection import build

OTHER = {"id": "other", "title": "Other", "folders": [], "futureField": {"kept": True}}


class FakeNuvio(FakeServer):
    def __init__(self, collections, *, as_text=False, ignore_push=False, push_status=204):
        self.stored, self.as_text, self.ignore_push, self.push_status = collections, as_text, ignore_push, push_status
        super().__init__(self._respond)

    def _respond(self, method, path, headers, body):
        if headers.get("apikey") != "key":
            return 401, {"message": "no key"}
        if path == "/auth/v1/token?grant_type=password":
            return (
                (200, {"access_token": "token"})
                if body == {"email": "a@b.c", "password": "secret"}
                else (400, {"message": "bad login"})
            )
        if headers.get("Authorization") != "Bearer token":
            return 401, {"message": "not signed in"}
        if path == "/rest/v1/rpc/sync_pull_profiles":
            return 200, [{"profile_index": 1}, {"profile_index": 3}]
        if path == "/rest/v1/rpc/sync_pull_collections":
            if self.stored is None:
                return 200, []
            return 200, [
                {
                    "profile_id": body["p_profile_id"],
                    "collections_json": json.dumps(self.stored) if self.as_text else self.stored,
                }
            ]
        if path == "/rest/v1/rpc/sync_push_collections":
            if self.push_status == 204 and not self.ignore_push:
                self.stored = body["p_collections_json"]
            return self.push_status, None
        return 404, {"message": "unknown"}

    def account(self, password="secret"):
        return NuvioAccount("a@b.c", password, self.url, "key")

    @property
    def pushes(self):
        return [body for _, path, body in self.requests if path.endswith("sync_push_collections")]


class UpdateAccountTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("release_years.web.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_adds_the_new_year_and_keeps_other_collections(self):
        with FakeNuvio([OTHER, build(2027)]) as server:
            self.assertIn("updated", update_account(server.account(), 1, build(2028)))
            self.assertEqual(server.stored, [OTHER, build(2028)])
            self.assertEqual([body["p_profile_id"] for body in server.pushes], [1])

    def test_gathers_the_years_of_a_finished_decade(self):
        with FakeNuvio([OTHER, build(2029)]) as server:
            update_account(server.account(), 1, build(2030))
            self.assertEqual(server.stored, [OTHER, build(2030)])

    def test_replaces_the_whole_current_decade_from_an_earlier_version(self):
        earlier = {**build(2027), "folders": [{"id": "release-decade-2020", "title": "2020s"}]}
        with FakeNuvio([earlier]) as server:
            update_account(server.account(), 1, build(2027))
            self.assertEqual(server.stored, [build(2027)])

    def test_reads_collections_stored_as_text(self):
        with FakeNuvio([OTHER, build(2027)], as_text=True) as server:
            update_account(server.account(), 3, build(2028))
            self.assertEqual(server.stored, [OTHER, build(2028)])

    def test_does_not_push_when_there_is_nothing_to_do(self):
        cases = {
            "up to date": [OTHER, build(2027)],
            "not imported": [OTHER],
            "no collections": [],
            "no record": None,
        }
        for name, stored in cases.items():
            with self.subTest(name), FakeNuvio(copy.deepcopy(stored)) as server:
                update_account(server.account(), 1, build(2027))
                self.assertEqual(server.pushes, [])

    def test_dry_run_does_not_push(self):
        with FakeNuvio([build(2027)]) as server:
            self.assertIn("would be updated", update_account(server.account(), 1, build(2028), dry_run=True))
            self.assertEqual(server.pushes, [])

    def test_refuses_an_unknown_profile(self):
        with FakeNuvio([build(2027)]) as server:
            with self.assertRaisesRegex(NuvioError, "no profile 2"):
                update_account(server.account(), 2, build(2028))
            self.assertEqual(server.pushes, [])

    def test_refuses_an_unknown_format(self):
        for stored in ({"collections": []}, ["text"]):
            with self.subTest(stored), FakeNuvio(stored) as server:
                with self.assertRaises(NuvioError):
                    update_account(server.account(), 1, build(2028))
                self.assertEqual(server.pushes, [])

    def test_reports_a_push_that_did_not_stick(self):
        with FakeNuvio([build(2027)], ignore_push=True) as server, self.assertRaisesRegex(NuvioError, "does not match"):
            update_account(server.account(), 1, build(2028))

    def test_reports_a_failed_push_after_retrying(self):
        with FakeNuvio([build(2027)], push_status=503) as server:
            with self.assertRaisesRegex(WebError, "HTTP 503"):
                update_account(server.account(), 1, build(2028))
            self.assertEqual(len(server.pushes), 3)

    def test_wrong_password_is_not_retried_or_shown(self):
        with FakeNuvio([build(2027)]) as server:
            with self.assertRaises(WebError) as caught:
                server.account("wrong-password")
            self.assertEqual(len(server.requests), 1)
            self.assertNotIn("wrong-password", str(caught.exception))

    def test_never_signs_out(self):
        with FakeNuvio([build(2027)]) as server:
            update_account(server.account(), 1, build(2028))
            self.assertFalse([path for _, path, _ in server.requests if "logout" in path])


if __name__ == "__main__":
    unittest.main()
