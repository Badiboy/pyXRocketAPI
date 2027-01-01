import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from pyXRocketAPI import Unset, parse_webhook, xRocketPayAPI
from tests._helpers import Response


class ChequeUpdateTests(unittest.TestCase):
    def setUp(self):
        transport = patch("pyXRocketAPI.api.requests.request")
        self.request = transport.start()
        self.addCleanup(transport.stop)
        self.client = xRocketPayAPI(token="test")

    def test_create_personal_cheque(self):
        self.assertTrue(hasattr(self.client, "create_personal_cheque"))
        self.request.return_value = Response(data={
            "chequeId": "c", "asset": "USDT", "amount": "1.25", "state": "active",
            "deleted": False, "links": {"telegramBotLink": "bot"},
        })
        cheque = self.client.create_personal_cheque("USDT", 1.25, "telegram_user_id", "123")
        self.assertEqual(self.request.call_args.kwargs["json"], {
            "asset": "USDT", "amount": "1.25", "targetType": "telegram_user_id", "target": "123",
        })
        self.assertTrue(self.request.call_args.args[1].endswith("/api/v1/personal-cheques"))
        self.assertEqual((type(cheque).__name__, cheque.amount, cheque.links.telegramBotLink),
                         ("PersonalCheque", 1.25, "bot"))

    def test_create_multi_cheque(self):
        self.assertTrue(hasattr(self.client, "create_multi_cheque"))
        self.request.return_value = Response(201, {
            "chequeId": "c", "asset": "USDT", "amount": "5", "amountPerUser": "2.5",
            "users": 2, "state": "active", "deleted": False, "links": {"telegramMiniAppLink": "app"},
        })
        cheque = self.client.create_multi_cheque("USDT", 2.5, 2)
        self.assertEqual(self.request.call_args.kwargs["json"],
                         {"asset": "USDT", "amountPerUser": "2.5", "users": 2})
        self.assertTrue(self.request.call_args.args[1].endswith("/api/v1/multi-cheques"))
        self.assertEqual((cheque.amount, cheque.amountPerUser, cheque.users, cheque.links.telegramMiniAppLink),
                         (5.0, 2.5, 2, "app"))

    def test_cheque_routes_and_pagination(self):
        for kind, prefix in (("personal", "Personal"), ("multi", "Multi")):
            with self.subTest(kind=kind):
                path = f"/api/v1/{kind}-cheque"
                get_list = getattr(self.client, f"get_{kind}_cheques_list", None)
                self.assertIsNotNone(get_list)
                self.request.return_value = Response(data={
                    "items": [{"chequeId": "c"}], "pagination": {"total": 1, "next": "n"},
                })
                page = get_list(cursor="p", limit=1)
                self.assertEqual((type(page.items[0]).__name__, page.pagination.next), (prefix + "Cheque", "n"))
                self.assertEqual(self.request.call_args.kwargs["params"], {"cursor": "p", "limit": 1})
                self.assertTrue(self.request.call_args.args[1].endswith(path + "s"))
                self.request.return_value = Response(data={"chequeId": "c"})
                for action, verb, suffix in (("get", "GET", ""), ("update", "PUT", "s"), ("delete", "DELETE", "s")):
                    name = f"{action}_{kind}_cheque" + ("_info" if action == "get" else "")
                    options = {"client_cheque_id": "mine"}
                    if action == "update":
                        options["description"] = ""
                    getattr(self.client, name)(**options)
                    self.assertEqual(self.request.call_args.args[0], verb)
                    self.assertTrue(self.request.call_args.args[1].endswith(path + suffix))
                    self.assertEqual(self.request.call_args.kwargs["params"], {"clientChequeId": "mine"})

    def test_cheque_description_can_be_omitted_or_cleared(self):
        self.request.return_value = Response(data={"chequeId": "c"})
        for update in (self.client.update_personal_cheque, self.client.update_multi_cheque):
            for options, body in (({}, {}), ({"description": Unset.VALUE}, {}),
                                  ({"description": None}, {"description": None}),
                                  ({"description": ""}, {"description": ""})):
                with self.subTest(method=update.__name__, options=options):
                    update(cheque_id="c", **options)
                    self.assertEqual(self.request.call_args.kwargs["json"], body)

    def test_new_cheque_webhooks_deserialize_data(self):
        for kind, expected in (("personal_cheque", "PersonalCheque"), ("multi_cheque", "MultiCheque")):
            with self.subTest(kind=kind):
                event = parse_webhook({"id": "delivery", "type": kind, "timestamp": "now",
                                       "data": {"chequeId": "c", "amount": "1.5"}})
                self.assertEqual(type(event).__name__, expected + "Webhook")
                self.assertEqual(type(event.data).__name__, expected)
                self.assertEqual(event.data.amount, 1.5)

    def test_app_declares_fee_for_older_responses(self):
        self.request.return_value = Response(data={"id": "app", "name": "Demo"})
        self.assertIsNone(getattr(self.client.get_app_info(), "feePercents", "missing"))
        self.request.return_value = Response(data={"id": "app", "name": "Demo", "feePercents": 1.5})
        self.assertEqual(self.client.get_app_info().feePercents, 1.5)

    def test_legacy_cheque_methods_print_deprecation_message(self):
        cases = (
            ("create_cheque", {"asset": "USDT", "amount": "1"}, "create_personal_cheque", "create_multi_cheque"),
            ("get_cheques_list", {}, "get_personal_cheques_list", "get_multi_cheques_list"),
            ("get_cheque_info", {"cheque_id": "c"}, "get_personal_cheque_info", "get_multi_cheque_info"),
            ("update_cheque", {"cheque_id": "c", "description": ""}, "update_personal_cheque", "update_multi_cheque"),
            ("delete_cheque", {"cheque_id": "c"}, "delete_personal_cheque", "delete_multi_cheque"),
        )
        for method, kwargs, personal, multi in cases:
            with self.subTest(method=method):
                if method == "get_cheques_list":
                    self.request.return_value = Response(data={"items": []})
                else:
                    self.request.return_value = Response(data={"chequeId": "c"})
                output = StringIO()
                with redirect_stdout(output):
                    getattr(self.client, method)(**kwargs)
                self.assertEqual(
                    output.getvalue(),
                    f"Deprecation warning: method {method} is deprecated. Use {personal} or {multi} instead.\n",
                )
