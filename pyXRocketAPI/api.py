from collections.abc import Iterable, Mapping
from enum import Enum as _Enum
from typing import Any

import requests

from .exceptions import xRocketAPIException
from .models import App, Balance, Cheque, ChequeCallback, ChequeUrl, ChequesList, Currency, Health, Invoice, InvoiceCallback, InvoiceCustomer, InvoicePaymentAddress, InvoicePaymentsList, InvoiceUrl, InvoicesList, MassPayout, MassPayouts, Payout, PayoutCallback, PayoutsList, Rate, Swap, SwapAsset, SwapEstimate, SwapRoute, SwapsList, Withdrawal, WithdrawalCallback, WithdrawalLink, WithdrawalQuotas, WithdrawalsList, xPage, xRocketObject
from .models import MultiCheque, MultiChequeLinks, MultiChequesList, PersonalCheque, PersonalChequeLinks, PersonalChequesList

PRODUCTION_API_URL = "https://pay.api.xrocket.exchange"
TESTNET_API_URL = "https://pay.api.testnet.xrocket.exchange"

class Unset(_Enum):
    """Use ``Unset.VALUE`` to omit a field from an update request."""

    VALUE = 0


class xRocketPayAPI:
    """Client for the current xRocket Pay API.

    Parameters
    ----------
    token:
        App-specific Pay API Bearer token. Public calls such as
        ``health_check()`` and ``get_available_currencies()`` do not require one.
    testnet:
        Select the xRocket Pay testnet URL. A testnet token is required.
    timeout:
        Timeout passed to every request, in seconds.
        ``None`` uses requests' default behaviour.
        Default is 30 seconds.
        A tuple of ``(connect, read)`` timeouts can be passed to override the default for each phase.
    """

    @staticmethod
    def __without_none(**values: Any) -> dict[str, Any]:
        """Keep valid falsey API values while omitting arguments not supplied."""
        return {key: value for key, value in values.items() if value is not None}

    @staticmethod
    def __identifier(first_name: str, first_value: str | None,
                     second_name: str, second_value: str | None) -> dict[str, str]:
        """Return identifier query parameters after validating their presence."""
        if first_value is None and second_value is None:
            raise ValueError(f"Specify {first_name} or {second_name}.")
        return xRocketPayAPI.__without_none(**{first_name: first_value, second_name: second_value})

    @staticmethod
    def __request_model(value: Any, model_type: type, parameter_name: str) -> dict[str, Any] | None:
        """Serialize one known nested request model or reject a plain mapping."""
        if value is None:
            return None
        if not isinstance(value, model_type):
            raise TypeError("{} must be an instance of {}.".format(parameter_name, model_type.__name__))
        return value.to_dict()

    @staticmethod
    def __number_as_string(value: str | int | float | None, parameter_name: str) -> str | None:
        """Encode one numeric API field whose wire type is string."""
        if value is None:
            return None
        if isinstance(value, bool):
            raise TypeError("{} must be a string or number, not bool.".format(parameter_name))
        return str(value)

    @staticmethod
    def __swap_amount_mode(
        amount: str | int | float | None, receive_amount: str | int | float | None
    ) -> dict[str, str]:
        """Validate and serialize one exact-in or exact-out swap amount."""
        if (amount is None) == (receive_amount is None):
            raise ValueError("Specify exactly one of amount or receive_amount.")
        return xRocketPayAPI.__without_none(
            amount=xRocketPayAPI.__number_as_string(amount, "amount"),
            receiveAmount=xRocketPayAPI.__number_as_string(receive_amount, "receive_amount"),
        )

    def __init__(
        self,
        token: str | None = None,
        testnet: bool = False,
        timeout: float | tuple[float, float] | None = 30,
    ) -> None:
        self.token = token
        self.timeout = timeout
        self.base_url = TESTNET_API_URL if testnet else PRODUCTION_API_URL

    def _request(
        self,
        method: str,
        path: str,
        params: Mapping[str, Any] | None = None,
        body: Mapping[str, Any] | None = None,
        auth_required: bool = True,
    ) -> Any:
        """Send one request to the xRocket Pay REST API.

        The method builds the standard ``Accept`` header, optionally adds the
        application's Bearer token, sends a JSON request, and converts a
        non-success response from the API's RFC 9457 Problem Details format
        into :class:`xRocketAPIException`.

        :param method: HTTP method, for example ``"GET"`` or ``"POST"``.
        :param path: API path beginning with ``/``, appended to the selected
            production or testnet base URL.
        :param params: Optional query-string parameters.
        :param body: Optional JSON request body.
        :param auth_required: Require an API token and send it in the Bearer
            header. Public endpoints pass ``False`` explicitly; rates may opt
            into authorization.
        :return: Parsed JSON response, or ``None`` for an empty ``204``
            response.
        :raises xRocketAPIException: If a required token is absent, a network
            request fails, the response is not a 2xx success, or a successful
            response does not contain valid JSON.
        """
        headers = {"Accept": "application/json"}
        if auth_required:
            if not self.token:
                raise xRocketAPIException("This endpoint requires an xRocket Pay API token.")
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            response = requests.request(
                method, f"{self.base_url}{path}", params=params, json=body, headers=headers, timeout=self.timeout
            )
        except requests.RequestException as error:
            raise xRocketAPIException(f"Request to xRocket Pay failed: {error}") from error

        if response.status_code < 200 or response.status_code >= 300:
            try:
                problem = response.json()
            except ValueError:
                problem = {}
            detail = problem.get("detail") or problem.get("title") or response.text or "xRocket Pay request failed"
            raise xRocketAPIException(
                detail,
                status=response.status_code,
                problem_type=problem.get("type"),
                title=problem.get("title"),
                detail=problem.get("detail"),
                instance=problem.get("instance"),
                kind=problem.get("kind"),
                info=problem.get("info"),
            )

        if response.status_code == 204 or not response.content:
            return None
        try:
            return response.json()
        except ValueError as error:
            raise xRocketAPIException("xRocket Pay returned invalid JSON.", status=response.status_code) from error

    def health_check(self) -> Health:
        """Run the public health check.

        API: https://docs.xrocket.exchange/api/pay/reference/http/health-controller-health

        :return: ``Health``.
        """
        return Health.de_json(self._request("GET", "/health", auth_required=False))

    def get_app_info(self) -> App:
        """Get information about your application.

        API: https://docs.xrocket.exchange/api/pay/reference/http/app-controller-get-app

        :return: ``App``.
        """
        return App.de_json(self._request("GET", "/api/v1/app-info"))

    def get_balances(self) -> list[Balance]:
        """Get balances of your application.

        API: https://docs.xrocket.exchange/api/pay/reference/http/app-controller-get-app-balances

        :return: ``list[Balance]``.
        """
        data = self._request("GET", "/api/v1/balances")
        return [Balance.de_json(item) for item in data.get("balances", [])]

    def get_currencies(self, kind: str | None = None) -> list[Currency]:
        """Get available currencies.

        API: https://docs.xrocket.exchange/api/pay/reference/http/currencies-controller-get-currencies

        :param kind: No description is provided.
        :return: ``list[Currency]``.
        """
        data = self._request(
            "GET", "/api/v1/currencies", params=self.__without_none(kind=kind), auth_required=False
        )
        return [Currency.de_json(item) for item in data]

    def get_rates(self, base: str, assets: Iterable[str], authorize: bool = False) -> list[Rate]:
        """Get currencies rates (optional auth).

        API: https://docs.xrocket.exchange/api/pay/reference/http/rate-controller-get-rates

        :param base: Fiat currency.
        :param assets: Asset codes.
        :param authorize: Send the optional Bearer authorization header.
        :return: ``list[Rate]``.
        """
        data = self._request(
            "GET", "/api/v1/rates", params={"base": base, "assets": list(assets)},
            auth_required=authorize,
        )
        return [Rate.de_json(item) for item in data]

    def create_swap(
        self, from_asset: str, to_asset: str, client_order_id: str,
        amount: str | int | float | None = None, receive_amount: str | int | float | None = None,
    ) -> Swap:
        """Create swap.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-create-swap

        :param from_asset: Asset to swap from.
        :param to_asset: Asset to swap to.
        :param client_order_id: Merchant-provided idempotency key. Re-using a
            value returns a conflict.
        :param amount: Exact-in amount: how much of ``from_asset`` to spend.
            Provide exactly one of ``amount`` or ``receive_amount``. A numeric
            value is encoded as an API string.
        :param receive_amount: Exact-out amount: how much of ``to_asset`` to
            receive. Provide exactly one of ``amount`` or ``receive_amount``.
            A numeric value is encoded as an API string.
        :return: ``Swap``.
        """
        body = {"fromAsset": from_asset, "toAsset": to_asset, "clientOrderId": client_order_id}
        body.update(self.__swap_amount_mode(amount, receive_amount))
        return Swap.de_json(self._request("POST", "/api/v1/swap", body=body))

    def estimate_swap(
        self, from_asset: str, to_asset: str,
        amount: str | int | float | None = None, receive_amount: str | int | float | None = None,
    ) -> SwapEstimate:
        """Estimate swap amounts and rate without creating it.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-estimate

        :param from_asset: Asset to swap from.
        :param to_asset: Asset to swap to.
        :param amount: Exact-in amount: how much of ``from_asset`` to spend.
            Provide exactly one of ``amount`` or ``receive_amount``. A numeric
            value is encoded as an API string.
        :param receive_amount: Exact-out amount: how much of ``to_asset`` to
            receive. Provide exactly one of ``amount`` or ``receive_amount``.
            A numeric value is encoded as an API string.
        :return: ``SwapEstimate``.
        """
        body = {"fromAsset": from_asset, "toAsset": to_asset}
        body.update(self.__swap_amount_mode(amount, receive_amount))
        return SwapEstimate.de_json(self._request("POST", "/api/v1/swap/estimate", body=body))

    def get_swaps_list(self, cursor: str | None = None, limit: int | None = None) -> SwapsList:
        """Get application swaps.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-get-swaps

        :param cursor: Cursor for pagination.
        :param limit: No description is provided.
        :return: ``SwapsList``.
        """
        return SwapsList.de_json(self._request(
            "GET", "/api/v1/swaps", params=self.__without_none(cursor=cursor, limit=limit)
        ))

    def get_swap_info(self, swap_id: str) -> Swap:
        """Get application swap info by id.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-get-swap

        :param swap_id: Swap id (track id).
        :return: ``Swap``.
        """
        return Swap.de_json(self._request("GET", "/api/v1/swap/{}".format(swap_id)))

    def get_swap_input_assets(self, asset_out: str | None = None) -> list[SwapAsset]:
        """Get available input assets, optionally filtered by a target asset.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-get-assets-in

        :param asset_out: Target asset used to filter the result.
        :return: ``list[SwapAsset]``.
        """
        data = self._request("GET", "/api/v1/swap/assets-in", params=self.__without_none(assetOut=asset_out))
        return [SwapAsset.de_json(item) for item in data.get("items", [])]

    def get_swap_output_assets(self, asset_in: str | None = None) -> list[SwapAsset]:
        """Get available output assets, optionally filtered by a source asset.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-get-assets-out

        :param asset_in: Source asset used to filter the result.
        :return: ``list[SwapAsset]``.
        """
        data = self._request("GET", "/api/v1/swap/assets-out", params=self.__without_none(assetIn=asset_in))
        return [SwapAsset.de_json(item) for item in data.get("items", [])]

    def get_swap_route_params(self, asset_in: str, asset_out: str) -> SwapRoute:
        """Get swap route params (min/max amounts) for an asset pair.

        API: https://docs.xrocket.exchange/api/pay/reference/http/swap-controller-get-params

        :param asset_in: Source asset.
        :param asset_out: Target asset.
        :return: ``SwapRoute``.
        """
        return SwapRoute.de_json(self._request(
            "GET", "/api/v1/swap/params", params={"assetIn": asset_in, "assetOut": asset_out}
        ))

    def create_invoice(
        self,
        price_currency: str,
        price_amount: str | int | float | None = None,
        min_payment: str | int | float | None = None,
        num_payments: int | None = None,
        payout_currency: str | None = None,
        pay_currencies: Iterable[str] | None = None,
        client_invoice_id: str | None = None,
        description: str | None = None,
        expires_in: int | None = None,
        callback: InvoiceCallback | None = None,
        url: InvoiceUrl | None = None,
        customer: InvoiceCustomer | None = None,
        data: Mapping[str, Any] | None = None,
        platform_id: str | None = None,
    ) -> Invoice:
        """Create invoice.

        API: https://docs.xrocket.exchange/api/pay/reference/http/invoice-controller-create-invoice

        :param price_currency: Invoice price currency (crypto or fiat).
        :param price_amount: Invoice price amount. A numeric value is encoded as an API string.
        :param min_payment: Minimum payment amount (for open-amount invoices). A numeric value is encoded as an API string.
        :param num_payments: Num payments for invoice.
        :param payout_currency: Invoice payout crypto currency.
        :param pay_currencies: Crypto currencies which can be used to pay the invoice.
        :param client_invoice_id: Client Invoice ID as assigned by the client.
        :param description: Description for invoice.
        :param expires_in: Payment expires in milliseconds.
        :param callback: Callback data as an ``InvoiceCallback`` instance.
        :param url: User redirect urls as an ``InvoiceUrl`` instance.
        :param customer: Customer info as an ``InvoiceCustomer`` instance.
        :param data: Custom user data passed through and returned in callbacks/webhooks (max size 4KB).
        :param platform_id: Platform identifier.
        :return: ``Invoice``.
        """
        body = self.__without_none(
            priceCurrency=price_currency,
            priceAmount=self.__number_as_string(price_amount, "price_amount"),
            minPayment=self.__number_as_string(min_payment, "min_payment"), numPayments=num_payments,
            payoutCurrency=payout_currency, payCurrencies=list(pay_currencies) if pay_currencies is not None else None,
            clientInvoiceId=client_invoice_id, description=description, expiresIn=expires_in,
            callback=self.__request_model(callback, InvoiceCallback, "callback"),
            url=self.__request_model(url, InvoiceUrl, "url"),
            customer=self.__request_model(customer, InvoiceCustomer, "customer"),
            data=data, platformId=platform_id,
        )
        return Invoice.de_json(self._request("POST", "/api/v1/invoices", body=body))

    def get_invoices_list(self, asset: str | None = None, fiat: str | None = None, ids: Iterable[str] | None = None,
                 status: str | None = None, cursor: str | None = None, limit: int | None = None) -> InvoicesList:
        """Get list of invoices.

        API: https://docs.xrocket.exchange/api/pay/reference/http/invoice-controller-get-invoices

        :param asset: Filtering invoices by asset.
        :param fiat: Filtering invoices by fiat.
        :param ids: Filtering invoices by ids.
        :param status: Filtering invoices by status.
        :param cursor: Cursor for pagination.
        :param limit: No description is provided.
        :return: ``InvoicesList``.
        """
        params = self.__without_none(asset=asset, fiat=fiat, ids=list(ids) if ids is not None else None, status=status, cursor=cursor, limit=limit)
        return InvoicesList.de_json(self._request("GET", "/api/v1/invoices", params=params))

    def get_invoice_info(self, invoice_id: str | None = None, client_invoice_id: str | None = None) -> Invoice:
        """Get invoice info.

        API: https://docs.xrocket.exchange/api/pay/reference/http/invoice-controller-get-invoice
        Either invoiceId (xRocket) or clientInvoiceId (client-assigned) is required. If both are passed, invoiceId will be used.

        :param invoice_id: xRocket Invoice ID. Either invoiceId or clientInvoiceId is required. If both are passed, invoiceId will be used.
        :param client_invoice_id: Client Invoice ID assigned by the client. Either invoiceId or clientInvoiceId is required.
        :return: ``Invoice``.
        """
        return Invoice.de_json(self._request("GET", "/api/v1/invoice", params=self.__identifier("invoiceId", invoice_id, "clientInvoiceId", client_invoice_id)))

    def delete_invoice(self, invoice_id: str | None = None, client_invoice_id: str | None = None) -> None:
        """Delete invoice.

        API: https://docs.xrocket.exchange/api/pay/reference/http/invoice-controller-delete-invoice
        Either invoiceId (xRocket) or clientInvoiceId (client-assigned) is required. If both are passed, invoiceId will be used.

        :param invoice_id: xRocket Invoice ID. Either invoiceId or clientInvoiceId is required. If both are passed, invoiceId will be used.
        :param client_invoice_id: Client Invoice ID assigned by the client. Either invoiceId or clientInvoiceId is required.
        :return: ``None``.
        """
        self._request("DELETE", "/api/v1/invoice", params=self.__identifier("invoiceId", invoice_id, "clientInvoiceId", client_invoice_id))

    def get_invoice_payments(self, invoice_id: str | None = None, client_invoice_id: str | None = None,
                         cursor: str | None = None, limit: int | None = None) -> InvoicePaymentsList:
        """Get invoice payments.

        API: https://docs.xrocket.exchange/api/pay/reference/http/invoice-controller-get-invoice-payments
        Returns payments of an invoice in the same format as the payment_status_changed webhook. Either invoiceId (xRocket) or clientInvoiceId (client-assigned) is required. If both are passed, invoiceId will be used.

        :param invoice_id: xRocket Invoice ID. Either invoiceId or clientInvoiceId is required. If both are passed, invoiceId will be used.
        :param client_invoice_id: Client Invoice ID assigned by the client. Either invoiceId or clientInvoiceId is required.
        :param cursor: Cursor for pagination.
        :param limit: No description is provided.
        :return: ``InvoicePaymentsList``.
        """
        params = self.__identifier("invoiceId", invoice_id, "clientInvoiceId", client_invoice_id)
        params.update(self.__without_none(cursor=cursor, limit=limit))
        return InvoicePaymentsList.de_json(self._request("GET", "/api/v1/invoice/payments", params=params))

    def create_invoice_payment_address(self, pay_network: str, invoice_id: str | None = None,
                                       client_invoice_id: str | None = None) -> InvoicePaymentAddress:
        """Create invoice payment address.

        API: https://docs.xrocket.exchange/api/pay/reference/http/invoice-payment-controller-create-invoice-payment-address

        :param pay_network: Network code for payment (TON, BSC, ETH, BTC, TRX, SOL, or LTC).
        :param invoice_id: xRocket Invoice ID. Either invoiceId or clientInvoiceId is required. If both are passed, invoiceId will be used.
        :param client_invoice_id: Client Invoice ID assigned by the client. Either invoiceId or clientInvoiceId is required.
        :return: ``InvoicePaymentAddress``.
        """
        return InvoicePaymentAddress.de_json(self._request(
            "POST", "/api/v1/invoices/payments/address",
            params=self.__identifier("invoiceId", invoice_id, "clientInvoiceId", client_invoice_id), body={"payNetwork": pay_network},
        ))

    def create_personal_cheque(
        self, asset: str, amount: str | int | float, target_type: str, target: str,
        client_cheque_id: str | None = None, description: str | None = None, callback: ChequeCallback | None = None,
    ) -> PersonalCheque:
        """Create personal cheque.

        API: https://docs.xrocket.exchange/api/pay/reference/http/personal-cheque-controller-create-personal-cheque

        Issue a personal cheque for a single recipient and a single redemption. The amount is reserved from
        the application balance and can be redeemed in the Telegram bot or cancelled before redemption. Only
        the Telegram user specified by the required targetType and target fields is allowed to redeem the
        cheque, the user does not have to be registered in xRocket yet.

        :param asset: Currency of transfer.
        :param amount: Cheque amount.
        :param target_type: Target type for cheque (only ``telegram_user_id``).
        :param target: Telegram user id of the recipient.
        :param client_cheque_id: Unique cheque ID in your system to prevent double spends.
        :param description: Description for cheque.
        :param callback: Webhook settings for cheque activation updates.
        :return: ``PersonalCheque``.
        """
        body = self.__without_none(
            asset=asset,
            amount=self.__number_as_string(amount, "amount"),
            targetType=target_type,
            target=target,
            clientChequeId=client_cheque_id,
            description=description,
            callback=self.__request_model(callback, ChequeCallback, "callback"),
        )
        return PersonalCheque.de_json(self._request("POST", "/api/v1/personal-cheques", body=body))

    def get_personal_cheques_list(
        self, from_date: str | None = None, to_date: str | None = None, target_type: str | None = None,
        target: str | None = None, state: str | None = None, cursor: str | None = None, limit: int | None = None,
    ) -> PersonalChequesList:
        """Get list of personal cheques.

        API: https://docs.xrocket.exchange/api/pay/reference/http/personal-cheque-controller-get-personal-cheques

        List personal cheques of the application from newest to oldest. Use this to monitor active and
        redeemed cheques. Cancelled cheques are excluded from the list.

        :param from_date: From date (ISO 8601).
        :param to_date: To date (ISO 8601).
        :param target_type: Target type for cheque. Only ``telegram_user_id`` is accepted.
            Has to be passed together with target.
        :param target: Telegram user id of the recipient, has to be passed together with targetType.
        :param state: Cheque state. Either ``active`` or ``completed``.
        :param cursor: Cursor for pagination.
        :param limit: Page size, from 1 to 1000.
        :return: ``PersonalChequesList``.
        """
        params = self.__without_none(fromDate=from_date, toDate=to_date, targetType=target_type, target=target, state=state, cursor=cursor, limit=limit)
        return PersonalChequesList.de_json(self._request("GET", "/api/v1/personal-cheques", params=params))

    def get_personal_cheque_info(
        self, cheque_id: str | None = None, client_cheque_id: str | None = None,
    ) -> PersonalCheque:
        """Get personal cheque info.

        API: https://docs.xrocket.exchange/api/pay/reference/http/personal-cheque-controller-get-personal-cheque

        Fetch details of a personal cheque, including its state, amount and recipient. A cancelled cheque is
        returned with the deleted flag set.

        :param cheque_id: Cheque id. Either chequeId or clientChequeId is required.
        :param client_cheque_id: Unique cheque id in your system. Either chequeId or clientChequeId is required.
        :return: ``PersonalCheque``.
        """
        params = self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)
        return PersonalCheque.de_json(self._request("GET", "/api/v1/personal-cheque", params=params))

    def update_personal_cheque(
        self, description: str | None | Unset = Unset.VALUE, cheque_id: str | None = None, client_cheque_id: str | None = None,
    ) -> PersonalCheque:
        """Update personal cheque.

        API: https://docs.xrocket.exchange/api/pay/reference/http/personal-cheque-controller-update-personal-cheque

        Modify an active unredeemed personal cheque. Only description can be updated, pass an empty string to
        clear it. The recipient of the cheque cannot be changed.

        :param description: Cheque description. Pass an empty string or ``None`` to clear it.
            Omit it or pass ``Unset.VALUE`` to keep its current value.
        :param cheque_id: Cheque id. Either chequeId or clientChequeId is required.
        :param client_cheque_id: Unique cheque id in your system. Either chequeId or clientChequeId is required.
        :return: ``PersonalCheque``.
        """
        params = self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)
        body = {} if description is Unset.VALUE else {"description": description}
        return PersonalCheque.de_json(self._request("PUT", "/api/v1/personal-cheques", params=params, body=body))

    def delete_personal_cheque(
        self, cheque_id: str | None = None, client_cheque_id: str | None = None,
    ) -> None:
        """Delete personal cheque.

        API: https://docs.xrocket.exchange/api/pay/reference/http/personal-cheque-controller-delete-personal-cheque

        Cancel an unredeemed personal cheque. Upon cancellation, the reserved funds are released back to the
        application balance.

        :param cheque_id: Cheque id. Either chequeId or clientChequeId is required.
        :param client_cheque_id: Unique cheque id in your system. Either chequeId or clientChequeId is required.
        :return: ``None``.
        """
        params = self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)
        self._request("DELETE", "/api/v1/personal-cheques", params=params)

    def create_multi_cheque(
        self, asset: str, amount_per_user: str | int | float, users: int,
        client_cheque_id: str | None = None, password: str | None = None, description: str | None = None, callback: ChequeCallback | None = None,
    ) -> MultiCheque:
        """Create multi-cheque.

        API: https://docs.xrocket.exchange/api/pay/reference/http/multi-cheque-controller-create-multi-cheque

        Issue a cheque for several activations. The integrator sets the amount per recipient and the number of
        recipients, the total is calculated by the server and reserved from the application balance once. The
        cheque can be activated by different users until the reserved shares run out, and cancelled to return
        the undistributed remainder.

        :param asset: Currency of transfer.
        :param amount_per_user: Amount per recipient in asset units.
        :param users: Number of recipients, from 1 to 4294967295.
        :param client_cheque_id: Unique cheque ID in your system to prevent double spends.
        :param password: MultiCheque password, the recipient has to enter it to redeem the cheque.
        :param description: Description for cheque.
        :param callback: Webhook settings for cheque activation updates.
        :return: ``MultiCheque``.
        """
        body = self.__without_none(
            asset=asset,
            amountPerUser=self.__number_as_string(amount_per_user, "amount_per_user"),
            users=users,
            clientChequeId=client_cheque_id,
            password=password,
            description=description,
            callback=self.__request_model(callback, ChequeCallback, "callback"),
        )
        return MultiCheque.de_json(self._request("POST", "/api/v1/multi-cheques", body=body))

    def get_multi_cheques_list(
        self, from_date: str | None = None, to_date: str | None = None, state: str | None = None,
        cursor: str | None = None, limit: int | None = None,
    ) -> MultiChequesList:
        """Get list of multi-cheques.

        API: https://docs.xrocket.exchange/api/pay/reference/http/multi-cheque-controller-get-multi-cheques

        List the cheques of the application from the newest to the oldest. Cancelled cheques are excluded. The
        list includes legacy cheques and cheques created through this resource. The items keep the original
        amount, amount per recipient and number of recipients after payouts and cancellation.

        :param from_date: From date (ISO 8601).
        :param to_date: To date (ISO 8601).
        :param state: MultiCheque state. One of ``active``, ``completed``, or ``error``.
        :param cursor: Cursor for pagination.
        :param limit: Page size, from 1 to 1000.
        :return: ``MultiChequesList``.
        """
        params = self.__without_none(fromDate=from_date, toDate=to_date, state=state, cursor=cursor, limit=limit)
        return MultiChequesList.de_json(self._request("GET", "/api/v1/multi-cheques", params=params))

    def get_multi_cheque_info(
        self, cheque_id: str | None = None, client_cheque_id: str | None = None,
    ) -> MultiCheque:
        """Get multi-cheque info.

        API: https://docs.xrocket.exchange/api/pay/reference/http/multi-cheque-controller-get-multi-cheque

        Fetch a cheque of the authenticated application, including a legacy cheque, by chequeId or
        clientChequeId. chequeId takes priority. A cancelled cheque is returned with the deleted flag set.

        :param cheque_id: MultiCheque id. Either chequeId or clientChequeId is required. If both are passed, chequeId is used.
        :param client_cheque_id: Unique cheque id in your system. Either chequeId or clientChequeId is required.
        :return: ``MultiCheque``.
        """
        params = self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)
        return MultiCheque.de_json(self._request("GET", "/api/v1/multi-cheque", params=params))

    def update_multi_cheque(
        self, description: str | None | Unset = Unset.VALUE, cheque_id: str | None = None, client_cheque_id: str | None = None,
    ) -> MultiCheque:
        """Update multi-cheque description.

        API: https://docs.xrocket.exchange/api/pay/reference/http/multi-cheque-controller-update-multi-cheque

        Change the description of an active, uncancelled cheque of the authenticated application, including a
        legacy cheque. Use chequeId or clientChequeId; chequeId takes priority. The description accepts up to
        1000 characters. Pass an empty string or null to clear it, or omit the field to keep its value.
        Financial fields cannot be changed.

        :param description: MultiCheque description (pass an empty string or null to clear it, or omit it to keep its value).
        :param cheque_id: MultiCheque id. Either chequeId or clientChequeId is required. If both are passed, chequeId is used.
        :param client_cheque_id: Unique cheque id in your system. Either chequeId or clientChequeId is required.
        :return: ``MultiCheque``.
        """
        params = self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)
        body = {} if description is Unset.VALUE else {"description": description}
        return MultiCheque.de_json(self._request("PUT", "/api/v1/multi-cheques", params=params, body=body))

    def delete_multi_cheque(
        self, cheque_id: str | None = None, client_cheque_id: str | None = None,
    ) -> None:
        """Cancel multi-cheque.

        API: https://docs.xrocket.exchange/api/pay/reference/http/multi-cheque-controller-delete-multi-cheque

        Cancel an uncancelled active or error cheque of the authenticated application. Multi-cheques created
        through this resource return the undistributed remainder. A legacy cheque in the active or error state
        with exactly one reserve row for its asset returns the whole remaining reserve of that row, that is
        everything not yet paid out, including unpaid shares and referral rewards. With a full reserve and no
        payouts this is the cheque amount. The remaining activations are no longer paid out. A repeated
        cancellation returns 404.

        :param cheque_id: MultiCheque id. Either chequeId or clientChequeId is required. If both are passed, chequeId is used.
        :param client_cheque_id: Unique cheque id in your system. Either chequeId or clientChequeId is required.
        :return: ``None``.
        """
        params = self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)
        self._request("DELETE", "/api/v1/multi-cheques", params=params)

    def create_cheque(self, asset: str, amount: str | int | float, client_cheque_id: str | None = None, password: str | None = None,
                      description: str | None = None, callback: ChequeCallback | None = None, url: ChequeUrl | None = None,
                      target_type: str | None = None, target: str | None = None) -> Cheque:
        """Create cheque.

        Deprecated by xRocket. Use ``create_personal_cheque`` or ``create_multi_cheque``.

        API: https://docs.xrocket.exchange/api/pay/reference/http/cheque-controller-create-cheque
        Issue a personal cheque to perform an accept-type payout. The amount is reserved from the application balance and can be redeemed by the recipient or cancelled before redemption. When targetType and target are set, only the addressed user is allowed to redeem the cheque.

        :param asset: Currency of transfer.
        :param amount: Cheque amount. A numeric value is encoded as an API string.
        :param client_cheque_id: Unique cheque ID in your system to prevent double spends.
        :param password: Cheque password, the recipient has to enter it to redeem the cheque.
        :param description: Description for cheque.
        :param callback: Webhook settings for cheque activation updates as a ``ChequeCallback`` instance.
        :param url: User redirect urls after cheque activation as a ``ChequeUrl`` instance.
        :param target_type: Target type for cheque, has to be passed together with target.
        :param target: Target for cheque, has to be passed together with targetType.
        :return: ``Cheque``.
        """
        print(
            "Deprecation warning: method create_cheque is deprecated. "
            "Use create_personal_cheque or create_multi_cheque instead."
        )
        return Cheque.de_json(self._request("POST", "/api/v1/cheques", body=self.__without_none(
            asset=asset, amount=self.__number_as_string(amount, "amount"), clientChequeId=client_cheque_id, password=password, description=description,
            callback=self.__request_model(callback, ChequeCallback, "callback"),
            url=self.__request_model(url, ChequeUrl, "url"), targetType=target_type, target=target,
        )))

    def get_cheques_list(self, from_date: str | None = None, to_date: str | None = None, target_type: str | None = None,
                target: str | None = None, state: str | None = None, cursor: str | None = None, limit: int | None = None) -> ChequesList:
        """Get list of cheques.

        Deprecated by xRocket. Use ``get_personal_cheques_list`` or ``get_multi_cheques_list``.

        API: https://docs.xrocket.exchange/api/pay/reference/http/cheque-controller-get-cheques
        List personal cheques issued for accept-type transfers. Use this to monitor pending, redeemed, or cancelled cheques. Cancelled cheques are excluded from the list.

        :param from_date: From date (ISO 8601).
        :param to_date: To date (ISO 8601).
        :param target_type: Target type for cheque, has to be passed together with target.
        :param target: Target identifier for cheque (depends on targetType), has to be passed together with targetType.
        :param state: Cheque state.
        :param cursor: Cursor for pagination.
        :param limit: No description is provided.
        :return: ``ChequesList``.
        """
        print(
            "Deprecation warning: method get_cheques_list is deprecated. "
            "Use get_personal_cheques_list or get_multi_cheques_list instead."
        )
        return ChequesList.de_json(self._request("GET", "/api/v1/cheques", params=self.__without_none(
            fromDate=from_date, toDate=to_date, targetType=target_type, target=target, state=state, cursor=cursor, limit=limit,
        )))

    def get_cheque_info(self, cheque_id: str | None = None, client_cheque_id: str | None = None) -> Cheque:
        """Get cheque info.

        Deprecated by xRocket. Use ``get_personal_cheque_info`` or ``get_multi_cheque_info``.

        API: https://docs.xrocket.exchange/api/pay/reference/http/cheque-controller-get-cheque
        Fetch details of a personal cheque used for an accept-type payout, including status and reserved amount. A cancelled cheque is returned with the deleted flag set.

        :param cheque_id: Cheque id.
        :param client_cheque_id: Unique cheque id in your system.
        :return: ``Cheque``.
        """
        print(
            "Deprecation warning: method get_cheque_info is deprecated. "
            "Use get_personal_cheque_info or get_multi_cheque_info instead."
        )
        return Cheque.de_json(self._request("GET", "/api/v1/cheque", params=self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id)))

    def update_cheque(self, description: str | None, cheque_id: str | None = None, client_cheque_id: str | None = None) -> Cheque:
        """Update cheque.

        Deprecated by xRocket. Use ``update_personal_cheque`` or ``update_multi_cheque``.

        API: https://docs.xrocket.exchange/api/pay/reference/http/cheque-controller-update-cheque
        Modify an active unredeemed cheque. Only description can be updated, pass an empty string to clear it. The cheque must be in active state, not cancelled and not yet redeemed.

        :param description: Cheque description (pass an empty string or null to clear it).
        :param cheque_id: Cheque id.
        :param client_cheque_id: Unique cheque id in your system.
        :return: ``Cheque``.
        """
        print(
            "Deprecation warning: method update_cheque is deprecated. "
            "Use update_personal_cheque or update_multi_cheque instead."
        )
        return Cheque.de_json(self._request("PUT", "/api/v1/cheques", params=self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id), body={"description": description}))

    def delete_cheque(self, cheque_id: str | None = None, client_cheque_id: str | None = None) -> None:
        """Delete cheque.

        Deprecated by xRocket. Use ``delete_personal_cheque`` or ``delete_multi_cheque``.

        API: https://docs.xrocket.exchange/api/pay/reference/http/cheque-controller-delete-cheque
        Cancel an unredeemed personal cheque. Upon cancellation, the reserved funds are released back to the application balance.

        :param cheque_id: Cheque id.
        :param client_cheque_id: Unique cheque id in your system.
        :return: ``None``.
        """
        print(
            "Deprecation warning: method delete_cheque is deprecated. "
            "Use delete_personal_cheque or delete_multi_cheque instead."
        )
        self._request("DELETE", "/api/v1/cheques", params=self.__identifier("chequeId", cheque_id, "clientChequeId", client_cheque_id))

    def create_payout(self, target: str, target_type: str, asset: str, amount: str | int | float, client_payout_id: str | None = None,
                      description: str | None = None, callback: PayoutCallback | None = None) -> Payout:
        """Payout funds to user.

        API: https://docs.xrocket.exchange/api/pay/reference/http/payout-controller-payout

        :param target: Target.
        :param target_type: Target type. Only ``telegram_user_id`` is accepted.
        :param asset: Asset of transfer.
        :param amount: Payout amount. A numeric value is encoded as an API string.
        :param client_payout_id: Unique payout ID in your system to prevent double spends.
        :param description: Payout description.
        :param callback: Webhook settings for payout status updates as a ``PayoutCallback`` instance.
        :return: ``Payout``.
        """
        return Payout.de_json(self._request("POST", "/api/v1/payouts", body=self.__without_none(
            target=target, targetType=target_type, asset=asset, amount=self.__number_as_string(amount, "amount"), clientPayoutId=client_payout_id,
            description=description, callback=self.__request_model(callback, PayoutCallback, "callback"),
        )))

    def get_payouts_list(self, from_date: str | None = None, to_date: str | None = None, cursor: str | None = None,
                limit: int | None = None) -> PayoutsList:
        """Get payouts list.

        API: https://docs.xrocket.exchange/api/pay/reference/http/payout-controller-get-list-payouts

        :param from_date: From date (ISO 8601).
        :param to_date: To date (ISO 8601).
        :param cursor: Cursor for pagination.
        :param limit: No description is provided.
        :return: ``PayoutsList``.
        """
        return PayoutsList.de_json(self._request("GET", "/api/v1/payouts", params=self.__without_none(fromDate=from_date, toDate=to_date, cursor=cursor, limit=limit)))

    def get_payout_info(self, payout_id: str | None = None, client_payout_id: str | None = None) -> Payout:
        """Get payout info.

        API: https://docs.xrocket.exchange/api/pay/reference/http/payout-controller-get-payout

        :param payout_id: Payout ID.
        :param client_payout_id: Unique payout ID in your system to prevent double spends.
        :return: ``Payout``.
        """
        return Payout.de_json(self._request("GET", "/api/v1/payout", params=self.__identifier("payoutId", payout_id, "clientPayoutId", client_payout_id)))

    def create_mass_payouts(self, asset: str, payouts: Iterable[MassPayout]) -> MassPayouts:
        """Create mass payouts (Telegram users only).

        API: https://docs.xrocket.exchange/api/pay/reference/http/mass-payouts-controller-create-mass-payouts

        :param asset: Asset of payouts.
        :param payouts: List of ``MassPayout`` instances to process. Each target type must be ``telegram_user_id``.
        :return: ``MassPayouts``.
        """
        payout_data = []
        for payout in payouts:
            if not isinstance(payout, MassPayout):
                raise TypeError("payouts must contain only MassPayout instances.")
            payout_data.append(payout.to_dict())
        return MassPayouts.de_json(self._request("POST", "/api/v1/mass-payouts", body={"asset": asset, "payouts": payout_data}))

    def create_withdrawal(self, client_withdrawal_id: str, network: str, address: str, asset: str, amount: str | int | float,
                         comment: str | None = None, callback: WithdrawalCallback | None = None) -> Withdrawal:
        """Withdrawal funds from application to external wallet.

        API: https://docs.xrocket.exchange/api/pay/reference/http/withdrawal-controller-create-withdrawal

        :param client_withdrawal_id: Unique withdrawal ID in your system to prevent double spends.
        :param network: Network code.
        :param address: Withdrawal address.
        :param asset: Asset code.
        :param amount: Withdrawal amount. A numeric value is encoded as an API string.
        :param comment: Withdrawal comment.
        :param callback: Webhook settings for withdrawal status updates as a ``WithdrawalCallback`` instance.
        :return: ``Withdrawal``.
        """
        return Withdrawal.de_json(self._request("POST", "/api/v1/withdrawals", body=self.__without_none(
            clientWithdrawalId=client_withdrawal_id, network=network, address=address, asset=asset, amount=self.__number_as_string(amount, "amount"),
            comment=comment, callback=self.__request_model(callback, WithdrawalCallback, "callback"),
        )))

    def get_withdrawals_list(self, from_date: str | None = None, to_date: str | None = None, status: str | None = None,
                             cursor: str | None = None, limit: int | None = None) -> WithdrawalsList:
        """Get application withdrawals.

        API: https://docs.xrocket.exchange/api/pay/reference/http/withdrawal-controller-get-withdrawals

        :param from_date: From date (ISO 8601).
        :param to_date: To date (ISO 8601).
        :param status: Withdrawal status.
        :param cursor: Cursor for pagination.
        :param limit: No description is provided.
        :return: ``WithdrawalsList``.
        """
        return WithdrawalsList.de_json(self._request("GET", "/api/v1/withdrawals", params=self.__without_none(
            fromDate=from_date, toDate=to_date, status=status, cursor=cursor, limit=limit,
        )))

    def get_withdrawal_info(self, withdrawal_id: str | None = None, client_withdrawal_id: str | None = None) -> Withdrawal:
        """Get application withdrawal info.

        API: https://docs.xrocket.exchange/api/pay/reference/http/withdrawal-controller-get-withdrawal

        :param withdrawal_id: Withdrawal ID.
        :param client_withdrawal_id: Unique withdrawal ID in your system to prevent double spends.
        :return: ``Withdrawal``.
        """
        return Withdrawal.de_json(self._request("GET", "/api/v1/withdrawal", params=self.__identifier("withdrawalId", withdrawal_id, "clientWithdrawalId", client_withdrawal_id)))

    def get_withdrawal_quotas(self, network: str, asset: str) -> WithdrawalQuotas:
        """Get application withdrawal quotas.

        API: https://docs.xrocket.exchange/api/pay/reference/http/withdrawal-controller-get-withdrawal-fees

        :param network: Network code.
        :param asset: Asset code.
        :return: ``WithdrawalQuotas``.
        """
        return WithdrawalQuotas.de_json(self._request("GET", "/api/v1/withdrawal-quotas", params={"network": network, "asset": asset}))

    def create_withdrawal_link(self, network: str, address: str, asset: str, amount: str | int | float, comment: str | None = None,
                               platform: str | None = None) -> WithdrawalLink:
        """Create withdrawal link.

        API: https://docs.xrocket.exchange/api/pay/reference/http/withdrawal-links-controller-create-withdrawal-link

        :param network: Network code.
        :param address: Withdrawal address.
        :param asset: Asset code.
        :param amount: Withdrawal amount. A numeric value is encoded as an API string.
        :param comment: Withdrawal comment.
        :param platform: Platform identifier (optional, use only if provided by xRocket).
        :return: ``WithdrawalLink``.
        """
        return WithdrawalLink.de_json(self._request("POST", "/api/v1/withdrawal-link", body=self.__without_none(
            network=network, address=address, asset=asset, amount=self.__number_as_string(amount, "amount"), comment=comment, platform=platform,
        )))
