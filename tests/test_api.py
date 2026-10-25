import unittest
from unittest.mock import patch

from pyXRocketAPI import Cheque, ChequesList, Health, xPage, xRocketAPIException, xRocketPayAPI
from pyXRocketAPI import api as api_module
from pyXRocketAPI.version import __version__
from pyXRocketAPI.models import (
    Balance,
    ChequeCallback,
    ChequeUrl,
    CursorPagination,
    Invoice,
    InvoiceBlockchainTransaction,
    InvoiceCallback,
    InvoiceCustomer,
    InvoiceInternalTransaction,
    InvoiceLinks,
    InvoicePayment,
    InvoicePaymentPayer,
    InvoicePaymentTransactionBlockchainDetails,
    InvoicePaymentAddress,
    InvoiceUrl,
    HealthComponent,
    MassPayout,
    MassPayoutError,
    Payout,
    PayoutCallback,
    Rate,
    Swap,
    SwapAsset,
    SwapEstimate,
    SwapRoute,
    SwapRouteParams,
    SwapsList,
    Withdrawal,
    WithdrawalCallback,
    WithdrawalQuotas,
)


class Response:
    def __init__(self, status_code=200, data=None, text=""):
        self.status_code = status_code
        self._data = data
        self.text = text
        self.content = b"" if data is None else b"json"

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


class XRocketPayAPITests(unittest.TestCase):
    def setUp(self):
        self.request = patch.object(api_module.requests, "request").start()

    def tearDown(self):
        patch.stopall()

    def client(self, response, token="token"):
        self.request.return_value = response
        return xRocketPayAPI(token=token, timeout=5)

    def test_package_version_is_1_0_0(self):
        self.assertEqual(__version__, "1.0.0")

    def test_public_health_requires_no_token(self):
        client = self.client(Response(data={
            "status": "ok",
            "info": [{"name": "database", "status": "up"}],
            "error": [],
            "details": [{"name": "api", "status": "up", "message": "ready"}],
        }), token=None)
        health = client.health_check()
        self.assertIsInstance(health, Health)
        self.assertEqual(health.status, "ok")
        self.assertIsInstance(health.info[0], HealthComponent)
        self.assertIsInstance(health.details[0], HealthComponent)
        self.assertEqual(health.details[0].message, "ready")
        method, url = self.request.call_args.args[:2]
        kwargs = self.request.call_args.kwargs
        self.assertEqual((method, url), ("GET", "https://pay.api.xrocket.exchange/health"))
        self.assertNotIn("Authorization", kwargs["headers"])

    def test_private_request_sends_bearer_token(self):
        client = self.client(Response(data={"id": "app-1", "name": "Demo"}))
        app = client.get_app_info()
        self.assertEqual((app.id, app.name), ("app-1", "Demo"))
        self.assertEqual(self.request.call_args.kwargs["headers"]["Authorization"], "Bearer token")

    def test_invoice_body_preserves_false_and_uses_camel_case(self):
        client = self.client(Response(201, {"id": "invoice-1", "links": {"webLink": "https://pay.example"}}))
        invoice = client.create_invoice(
            price_currency="USDT", price_amount="10.00", client_invoice_id="order-1"
        )
        self.assertEqual(invoice.links.webLink, "https://pay.example")
        method, url = self.request.call_args.args[:2]
        kwargs = self.request.call_args.kwargs
        self.assertEqual((method, url), ("POST", "https://pay.api.xrocket.exchange/api/v1/invoices"))
        self.assertEqual(kwargs["json"], {
            "priceCurrency": "USDT", "priceAmount": "10.00", "clientInvoiceId": "order-1",
        })
        with self.assertRaises(TypeError):
            client.create_invoice(price_currency="USDT", is_fee_paid_by_user=False)

    def test_invoice_deserializes_all_nested_response_schemas(self):
        client = self.client(Response(data={
            "id": "invoice-1",
            "callback": {"callbackUrl": "https://example.com/webhook", "payload": {"order": "1"}},
            "url": {"successUrl": "https://example.com/success", "cancelUrl": "https://example.com/cancel"},
            "customer": {"id": "customer-1", "telegramUsername": "customer"},
            "links": {"telegramBotLink": "https://t.me/xRocket?start=invoice"},
        }))

        invoice = client.get_invoice_info(invoice_id="invoice-1")

        self.assertIsInstance(invoice.callback, InvoiceCallback)
        self.assertEqual(invoice.callback.payload, {"order": "1"})
        self.assertIsInstance(invoice.url, InvoiceUrl)
        self.assertEqual(invoice.url.successUrl, "https://example.com/success")
        self.assertIsInstance(invoice.customer, InvoiceCustomer)
        self.assertEqual(invoice.customer.telegramUsername, "customer")
        self.assertIsInstance(invoice.links, InvoiceLinks)

    def test_known_nested_request_models_serialize_to_api_json(self):
        client = self.client(Response(data={"id": "invoice-1"}))
        client.create_invoice(
            price_currency="USDT",
            price_amount=10.5,
            callback=InvoiceCallback(callbackUrl="https://example.com/invoice", payload={"order": "1"}),
            url=InvoiceUrl(successUrl="https://example.com/success", cancelUrl="https://example.com/cancel"),
            customer=InvoiceCustomer(id="customer-1", telegramUsername="customer"),
        )

        self.assertEqual(self.request.call_args.kwargs["json"], {
            "priceCurrency": "USDT",
            "priceAmount": "10.5",
            "callback": {"callbackUrl": "https://example.com/invoice", "payload": {"order": "1"}},
            "url": {"successUrl": "https://example.com/success", "cancelUrl": "https://example.com/cancel"},
            "customer": {"id": "customer-1", "telegramUsername": "customer"},
        })

        with self.assertRaises(TypeError):
            client.create_invoice(price_currency="USDT", callback={"callbackUrl": "https://example.com"})
        with self.assertRaises(TypeError):
            client.create_invoice(price_currency="USDT", price_amount=True)

    def test_cheque_payout_withdrawal_and_mass_payout_request_models_serialize(self):
        client = self.client(Response(data={"chequeId": "cheque-1"}))
        client.create_cheque(
            asset="USDT",
            amount=1.25,
            callback=ChequeCallback(callbackUrl="https://example.com/cheque", payload={"id": "1"}),
            url=ChequeUrl(successUrl="https://example.com/success"),
        )
        self.assertEqual(self.request.call_args.kwargs["json"]["callback"], {
            "callbackUrl": "https://example.com/cheque", "payload": {"id": "1"},
        })
        self.assertEqual(self.request.call_args.kwargs["json"]["amount"], "1.25")
        self.assertEqual(self.request.call_args.kwargs["json"]["url"], {"successUrl": "https://example.com/success"})

        self.request.return_value = Response(data={"payoutId": "payout-1"})
        client.create_payout(
            target="123", target_type="telegram_user_id", asset="USDT", amount=2.5,
            callback=PayoutCallback(callbackUrl="https://example.com/payout", payload={"id": "2"}),
        )
        self.assertEqual(self.request.call_args.kwargs["json"]["callback"], {
            "callbackUrl": "https://example.com/payout", "payload": {"id": "2"},
        })
        self.assertEqual(self.request.call_args.kwargs["json"]["amount"], "2.5")

        self.request.return_value = Response(data={"withdrawalId": "withdrawal-1"})
        client.create_withdrawal(
            client_withdrawal_id="withdrawal-1", network="TON", address="address", asset="USDT", amount=3.5,
            callback=WithdrawalCallback(callbackUrl="https://example.com/withdrawal", payload={"id": "3"}),
        )
        self.assertEqual(self.request.call_args.kwargs["json"]["callback"], {
            "callbackUrl": "https://example.com/withdrawal", "payload": {"id": "3"},
        })
        self.assertEqual(self.request.call_args.kwargs["json"]["amount"], "3.5")

        self.request.return_value = Response(data={"successPayouts": [], "errorPayouts": []})
        client.create_mass_payouts(
            asset="USDT",
            payouts=[MassPayout(
                target="123", targetType="telegram_user_id", amount=1.75,
                callback=PayoutCallback(callbackUrl="https://example.com/mass-payout"),
            )],
        )
        self.assertEqual(self.request.call_args.kwargs["json"], {
            "asset": "USDT",
            "payouts": [{
                "target": "123", "targetType": "telegram_user_id", "amount": "1.75",
                "callback": {"callbackUrl": "https://example.com/mass-payout"},
            }],
        })

    def test_models_decode_numeric_api_strings(self):
        balance = Balance.de_json({"asset": "USDT", "balance": "12.5", "available": "10", "holds": "2.5"})
        invoice = Invoice.de_json({"id": "invoice-1", "priceAmount": "1.23", "minPayment": "0.01", "expiresIn": 60000})
        payment = InvoicePayment.de_json({
            "payAmount": "2.5", "receiveAmount": "2.25", "transactions": [],
        })
        internal = InvoiceInternalTransaction.de_json({"payAmount": "3", "receiveAmount": "2.9"})
        blockchain = InvoiceBlockchainTransaction.de_json({
            "payAmount": "4", "receiveAmount": "3.8", "tx": {"amount": "4.0"},
        })
        payout = Payout.de_json({"amount": "5.5"})
        withdrawal = Withdrawal.de_json({"amount": "6.25"})
        rate = Rate.de_json({"rate": "291.87"})
        address = InvoicePaymentAddress.de_json({"minAmount": "0.01"})
        quotas = WithdrawalQuotas.de_json({"withdrawMinSize": "0.001", "withdrawFee": "0.003", "precision": 6})
        error = MassPayoutError.de_json({"amount": "7.5"})

        self.assertEqual((balance.balance, balance.available, balance.holds), (12.5, 10.0, 2.5))
        self.assertEqual((invoice.priceAmount, invoice.minPayment, invoice.expiresIn), (1.23, 0.01, 60000))
        self.assertEqual((payment.payAmount, payment.receiveAmount), (2.5, 2.25))
        self.assertEqual((internal.payAmount, internal.receiveAmount), (3.0, 2.9))
        self.assertEqual((blockchain.payAmount, blockchain.receiveAmount, blockchain.tx.amount), (4.0, 3.8, 4.0))
        self.assertEqual((payout.amount, withdrawal.amount, rate.rate), (5.5, 6.25, 291.87))
        self.assertEqual((address.minAmount, quotas.withdrawMinSize, quotas.withdrawFee, quotas.precision, error.amount), (0.01, 0.001, 0.003, 6, 7.5))

    def test_swap_models_decode_numeric_values_and_list_pagination(self):
        swap_source = {
            "id": "swap-1", "status": "pending", "fromAsset": "USDT", "toAsset": "BTC",
            "fromAmount": "100.5", "toAmount": "0.001", "rate": "0.00001", "clientOrderId": "order-1",
        }
        swap = Swap.de_json(swap_source)
        estimate = SwapEstimate.de_json({
            "fromAsset": "USDT", "toAsset": "BTC", "fromAmount": "100.5", "toAmount": "0.001", "rate": "0.00001",
        })
        route = SwapRoute.de_json({
            "assetIn": {"code": "USDT"}, "assetOut": {"code": "BTC"},
            "params": {"minAmount": "1.5", "maxAmount": "10000"},
        })
        swaps = SwapsList.de_json({"items": [swap_source], "pagination": {"total": 1, "next": "cursor-2"}})

        self.assertEqual((swap.fromAmount, swap.toAmount, swap.rate), (100.5, 0.001, 0.00001))
        self.assertEqual((estimate.fromAmount, estimate.toAmount, estimate.rate), (100.5, 0.001, 0.00001))
        self.assertIsInstance(route.assetIn, SwapAsset)
        self.assertIsInstance(route.params, SwapRouteParams)
        self.assertEqual((route.params.minAmount, route.params.maxAmount), (1.5, 10000.0))
        self.assertIsInstance(swaps.items[0], Swap)
        self.assertIsInstance(swaps.pagination, CursorPagination)

    def test_create_swap_serializes_exact_in_amount(self):
        client = self.client(Response(201, {
            "id": "swap-1", "status": "pending", "fromAsset": "USDT", "toAsset": "BTC",
            "fromAmount": "100.5", "toAmount": "0.001", "rate": "0.00001", "clientOrderId": "order-1",
        }))

        swap = client.create_swap("USDT", "BTC", "order-1", amount=100.5)

        self.assertIsInstance(swap, Swap)
        self.assertEqual(self.request.call_args.args[:2], ("POST", "https://pay.api.xrocket.exchange/api/v1/swap"))
        self.assertEqual(self.request.call_args.kwargs["json"], {
            "fromAsset": "USDT", "toAsset": "BTC", "clientOrderId": "order-1", "amount": "100.5",
        })

    def test_estimate_swap_serializes_exact_out_amount(self):
        client = self.client(Response(data={
            "fromAsset": "USDT", "toAsset": "BTC", "fromAmount": "100", "toAmount": "0.001", "rate": "0.00001",
        }))

        estimate = client.estimate_swap("USDT", "BTC", receive_amount=0.001)

        self.assertIsInstance(estimate, SwapEstimate)
        self.assertEqual(self.request.call_args.args[:2], ("POST", "https://pay.api.xrocket.exchange/api/v1/swap/estimate"))
        self.assertEqual(self.request.call_args.kwargs["json"], {
            "fromAsset": "USDT", "toAsset": "BTC", "receiveAmount": "0.001",
        })

    def test_swap_amount_modes_reject_both_or_neither_before_request(self):
        client = self.client(Response(data={}))

        with self.assertRaises(ValueError):
            client.estimate_swap("USDT", "BTC")
        with self.assertRaises(ValueError):
            client.estimate_swap("USDT", "BTC", amount="1", receive_amount="2")
        with self.assertRaises(TypeError):
            client.estimate_swap("USDT", "BTC", amount=True)

        self.assertEqual(self.request.call_count, 0)

    def test_swap_queries_deserialize_typed_responses(self):
        client = self.client(Response(data={
            "items": [{
                "id": "swap-1", "status": "completed", "fromAsset": "USDT", "toAsset": "BTC",
                "fromAmount": "100", "toAmount": "0.001", "rate": "0.00001", "clientOrderId": "order-1",
            }], "pagination": {"total": 1, "next": None},
        }))
        swaps = client.get_swaps_list(cursor="next", limit=10)
        self.assertIsInstance(swaps, SwapsList)
        self.assertIsInstance(swaps.items[0], Swap)
        self.assertEqual(self.request.call_args.kwargs["params"], {"cursor": "next", "limit": 10})

        self.request.return_value = Response(data={"id": "swap-2", "status": "pending", "fromAsset": "USDT", "toAsset": "BTC", "fromAmount": "1", "toAmount": "0.1", "rate": "0.1", "clientOrderId": "order-2"})
        self.assertIsInstance(client.get_swap_info("swap-2"), Swap)
        self.assertEqual(self.request.call_args.args[:2], ("GET", "https://pay.api.xrocket.exchange/api/v1/swap/swap-2"))

        self.request.return_value = Response(data={"items": [{"code": "USDT"}]})
        self.assertIsInstance(client.get_swap_input_assets(asset_out="BTC")[0], SwapAsset)
        self.assertEqual(self.request.call_args.kwargs["params"], {"assetOut": "BTC"})
        self.assertIsInstance(client.get_swap_output_assets(asset_in="USDT")[0], SwapAsset)
        self.assertEqual(self.request.call_args.kwargs["params"], {"assetIn": "USDT"})

        self.request.return_value = Response(data={"assetIn": {"code": "USDT"}, "assetOut": {"code": "BTC"}, "params": {"minAmount": "1", "maxAmount": "100"}})
        route = client.get_swap_route_params("USDT", "BTC")
        self.assertIsInstance(route, SwapRoute)
        self.assertEqual(self.request.call_args.kwargs["params"], {"assetIn": "USDT", "assetOut": "BTC"})

    def test_invoice_payment_deserializes_transaction_subschemas(self):
        client = self.client(Response(data={
            "items": [{
                "id": "payment-1", "status": "paid", "payAmount": "2", "payCurrency": "USDT",
                "receiveAmount": "2", "receiveCurrency": "USDT",
                "transactions": [
                    {
                        "id": "internal-1", "status": "confirmed", "type": "internal", "createdAt": "now",
                        "payer": {"telegramId": "123"},
                    },
                    {
                        "id": "blockchain-1", "status": "confirmed", "type": "blockchain", "createdAt": "now",
                        "payer": {"email": "payer@example.com"},
                        "tx": {"network": "TON", "txHash": "hash", "amount": "2", "currency": "USDT", "status": "confirmed"},
                    },
                ],
            }],
            "pagination": {"next": None},
        }))

        payments = client.get_invoice_payments(invoice_id="invoice-1")
        internal, blockchain = payments.items[0].transactions

        self.assertIsInstance(internal, InvoiceInternalTransaction)
        self.assertIsInstance(internal.payer, InvoicePaymentPayer)
        self.assertIsInstance(blockchain, InvoiceBlockchainTransaction)
        self.assertIsInstance(blockchain.payer, InvoicePaymentPayer)
        self.assertIsInstance(blockchain.tx, InvoicePaymentTransactionBlockchainDetails)

    def test_cheque_payout_and_withdrawal_deserialize_callback_subschemas(self):
        client = self.client(Response(data={
            "chequeId": "cheque-1",
            "callback": {"callbackUrl": "https://example.com/cheque", "payload": {"id": "1"}},
            "url": {"successUrl": "https://example.com/success", "cancelUrl": "https://example.com/cancel"},
        }))
        cheque = client.get_cheque_info(cheque_id="cheque-1")

        self.request.return_value = Response(data={
            "payoutId": "payout-1", "callback": {"callbackUrl": "https://example.com/payout", "payload": {"id": "2"}},
        })
        payout = client.get_payout_info(payout_id="payout-1")

        self.request.return_value = Response(data={
            "withdrawalId": "withdrawal-1", "callback": {"callbackUrl": "https://example.com/withdrawal", "payload": {"id": "3"}},
        })
        withdrawal = client.get_withdrawal_info(withdrawal_id="withdrawal-1")

        self.assertIsInstance(cheque.callback, ChequeCallback)
        self.assertIsInstance(cheque.url, ChequeUrl)
        self.assertEqual(cheque.callback.payload, {"id": "1"})
        self.assertIsInstance(payout.callback, PayoutCallback)
        self.assertEqual(payout.callback.payload, {"id": "2"})
        self.assertIsInstance(withdrawal.callback, WithdrawalCallback)
        self.assertEqual(withdrawal.callback.payload, {"id": "3"})

    def test_identifier_methods_validate_before_request(self):
        client = self.client(Response(data={}))
        with self.assertRaisesRegex(ValueError, "invoiceId or clientInvoiceId"):
            client.get_invoice_info()
        self.assertEqual(self.request.call_count, 0)

    def test_payout_and_withdrawal_payloads(self):
        client = self.client(Response(201, {"payoutId": "p-1", "amount": "1.20"}))
        payout = client.create_payout(
            target="123", target_type="telegram_user_id", asset="USDT", amount="1.20", client_payout_id="pay-1"
        )
        self.assertEqual(payout.payoutId, "p-1")
        self.assertEqual(self.request.call_args.kwargs["json"]["clientPayoutId"], "pay-1")

        self.request.return_value = Response(201, {"withdrawalId": "w-1", "status": "pending"})
        withdrawal = client.create_withdrawal(
            client_withdrawal_id="withdraw-1", network="TON", address="UQexample", asset="USDT", amount="2"
        )
        self.assertEqual(withdrawal.withdrawalId, "w-1")
        self.assertEqual(self.request.call_args.kwargs["json"]["clientWithdrawalId"], "withdraw-1")

    def test_problem_details_become_structured_exception(self):
        client = self.client(Response(429, {
            "type": "/api/problems/rate_limit_exceeded", "title": "Too many requests", "status": 429,
            "detail": "Try again later", "instance": "/api/problems/instances/example", "kind": "rate_limit",
        }))
        with self.assertRaises(xRocketAPIException) as raised:
            client.get_app_info()
        error = raised.exception
        self.assertEqual((error.status, error.problem_type, error.kind), (429, "/api/problems/rate_limit_exceeded", "rate_limit"))
        self.assertEqual(str(error), "Try again later")

    def test_lists_and_optional_rate_authorization(self):
        client = self.client(Response(data=[{"currency": "TON", "rate": "2.5"}]))
        rates = client.get_rates("USDT", ["TON"], authorize=False)
        self.assertEqual(rates[0].rate, 2.5)
        self.assertNotIn("Authorization", self.request.call_args.kwargs["headers"])
        self.assertEqual(self.request.call_args.kwargs["params"], {"base": "USDT", "assets": ["TON"]})

    def test_cheques_list_deserializes_items_and_pagination(self):
        client = self.client(Response(data={
            "items": [{"chequeId": "cheque-1", "asset": "USDT", "state": "active"}],
            "pagination": {"total": 1, "next": "next-page"},
        }))
        cheques = client.get_cheques_list()
        self.assertIsInstance(cheques, ChequesList)
        self.assertIsInstance(cheques, xPage)
        self.assertIsInstance(cheques.items[0], Cheque)
        self.assertEqual(cheques.items[0].chequeId, "cheque-1")
        self.assertEqual(cheques.pagination.next, "next-page")


if __name__ == "__main__":
    unittest.main()
