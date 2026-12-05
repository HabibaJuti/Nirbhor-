"""Payment architecture for bKash and Nagad.

* SANDBOX mode (default): a clearly labelled fake checkout. No real money moves and the
  success is a *simulation*, recorded with is_sandbox=True.
* LIVE mode: you must supply official merchant credentials and implement the two provider
  classes below using bKash "Tokenized Checkout" and Nagad's merchant API documentation.
  Until then live mode refuses to start rather than pretend to succeed.
Payment PINs/OTPs are typed on the provider's own page, never in Nirbhor, and never stored.
"""
import secrets

from flask import current_app

from ..extensions import db
from ..models import Payment, Transaction


class NotConfigured(Exception):
    pass


class BaseProvider:
    code = ""

    def create_payment(self, payment, callback_url):  # -> redirect URL
        raise NotImplementedError

    def verify(self, payment, params):  # -> bool (must query the provider server-side)
        raise NotImplementedError


class BkashProvider(BaseProvider):
    code = "bkash"

    def _check(self):
        c = current_app.config
        if not all([c["BKASH_APP_KEY"], c["BKASH_APP_SECRET"], c["BKASH_USERNAME"], c["BKASH_PASSWORD"]]):
            raise NotConfigured("bKash credentials are missing (BKASH_* env vars).")

    def create_payment(self, payment, callback_url):
        self._check()
        # TODO(live): POST grant-token, then /tokenized/checkout/create with payment.amount,
        # merchantInvoiceNumber=payment.id and callbackURL; return the returned bkashURL.
        raise NotConfigured("bKash live integration not implemented yet; use PAYMENT_MODE=sandbox.")

    def verify(self, payment, params):
        raise NotConfigured("bKash live verification not implemented yet.")


class NagadProvider(BaseProvider):
    code = "nagad"

    def _check(self):
        c = current_app.config
        if not all([c["NAGAD_MERCHANT_ID"], c["NAGAD_PUBLIC_KEY"], c["NAGAD_PRIVATE_KEY"]]):
            raise NotConfigured("Nagad credentials are missing (NAGAD_* env vars).")

    def create_payment(self, payment, callback_url):
        self._check()
        raise NotConfigured("Nagad live integration not implemented yet; use PAYMENT_MODE=sandbox.")

    def verify(self, payment, params):
        raise NotConfigured("Nagad live verification not implemented yet.")


PROVIDERS = {"bkash": BkashProvider(), "nagad": NagadProvider()}


def start_payment(booking, method):
    p = Payment(booking_id=booking.id, method=method, amount=booking.amount,
                is_sandbox=current_app.config["PAYMENT_MODE"] != "live")
    db.session.add(p)
    db.session.flush()
    return p


def _txn_id(prefix):
    return prefix + secrets.token_hex(5).upper()


def settle_success(payment, ref=None):
    """Mark paid and write ledger rows. Worker credit = amount minus configured platform fee."""
    if payment.status == "success":
        return
    payment.status = "success"
    payment.provider_ref = ref or _txn_id("SBX" if payment.is_sandbox else "REF")
    b = payment.booking
    fee = round(payment.amount * current_app.config["PLATFORM_FEE_PERCENT"] / 100)
    db.session.add(Transaction(txn_id=_txn_id("NB"), user_id=b.customer_id, booking_id=b.id, payment_id=payment.id,
                               direction="debit", amount=payment.amount, method=payment.method,
                               is_sandbox=payment.is_sandbox))
    db.session.add(Transaction(txn_id=_txn_id("NB"), user_id=b.worker.user_id, booking_id=b.id, payment_id=payment.id,
                               direction="credit", amount=payment.amount - fee, method=payment.method,
                               is_sandbox=payment.is_sandbox))
