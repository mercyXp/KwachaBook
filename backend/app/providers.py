from __future__ import annotations

import hashlib
import hmac
import logging
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import httpx

from app.core.config import settings
from app.copy import SIMULATED_FILING, SIMULATED_LENDER, SIMULATED_MONEY, simulated_collection
from app.money import q2
from app.services.clock import LUSAKA

log = logging.getLogger("kwachabook.providers")

SAMPLE_DIR = Path(__file__).resolve().parent / "samples"


class ProviderNotConfigured(RuntimeError):
    pass


@dataclass
class SendResult:
    provider: str
    provider_message_id: str
    simulated: bool


@dataclass
class MomoResult:
    provider: str
    reference: str
    status: str
    simulated: bool
    note: str


@dataclass
class FilingResult:
    provider: str
    reference: str
    simulated: bool
    acknowledgement: str


@dataclass
class OfferDraft:
    amount: Decimal
    interest_rate: Decimal
    term_days: int
    message: str
    simulated: bool


@dataclass
class Transcript:
    text: str
    provider: str
    simulated: bool
    note: str


def _post_json(url: str, payload: dict) -> dict:
    if not url:
        raise ProviderNotConfigured("Webhook URL is empty.")
    response = httpx.post(url, json=payload, timeout=20.0)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ProviderNotConfigured("Webhook did not return a JSON object.")
    return data


class SmsGateway:
    def send(self, phone: str, body: str) -> SendResult:
        mode = settings.sms_provider.lower()
        if mode == "http":
            data = _post_json(settings.sms_webhook_url, {"to": phone, "body": body, "sender": settings.sms_sender_name})
            return SendResult(
                provider=str(data.get("provider") or "http_sms"),
                provider_message_id=str(data.get("id") or uuid.uuid4().hex[:12]),
                simulated=False,
            )
        return SendResult(provider="simulated", provider_message_id=f"sim_{uuid.uuid4().hex[:10]}", simulated=True)


class MobileMoney:
    def collect(self, phone: str, amount: Decimal, note: str) -> MomoResult:
        mode = settings.momo_provider.lower()
        if mode == "http":
            data = _post_json(
                settings.momo_webhook_url,
                {"phone": phone, "amount": str(q2(amount)), "note": note, "currency": "ZMW"},
            )
            return MomoResult(
                provider=str(data.get("provider") or "http_momo"),
                reference=str(data.get("reference") or f"EXT-{uuid.uuid4().hex[:8].upper()}"),
                status=str(data.get("status") or "success"),
                simulated=False,
                note=str(data.get("note") or "External mobile-money adapter."),
            )
        return MomoResult(
            provider="zamtel_momo_simulated",
            reference=f"ZM-SIM-{uuid.uuid4().hex[:8].upper()}",
            status="success",
            simulated=True,
            note=SIMULATED_MONEY,
        )


class ZraFiling:
    def submit(self, payload: dict) -> FilingResult:
        mode = settings.zra_provider.lower()
        if mode == "http":
            data = _post_json(settings.zra_webhook_url, payload)
            return FilingResult(
                provider=str(data.get("provider") or "http_zra"),
                reference=str(data.get("reference") or f"EXT-{uuid.uuid4().hex[:8].upper()}"),
                simulated=False,
                acknowledgement=str(data.get("acknowledgement") or "External filing adapter accepted the payload."),
            )
        return FilingResult(
            provider="zra_simulated",
            reference=f"ZRA-SIM-{uuid.uuid4().hex[:8].upper()}",
            simulated=True,
            acknowledgement=SIMULATED_FILING,
        )


class LenderDesk:
    """Simulated offer desk. A real lender would replace propose()."""

    minimum_score = 75.0

    def propose(self, score: float, turnover_30: Decimal) -> OfferDraft | None:
        if score < self.minimum_score:
            return None
        raw = (q2(turnover_30) * Decimal("0.30")).quantize(Decimal("1"))
        if raw < Decimal("200"):
            raw = Decimal("200")
        if raw > Decimal("5000"):
            raw = Decimal("5000")
        return OfferDraft(
            amount=raw,
            interest_rate=Decimal("0.045000"),
            term_days=30,
            message=SIMULATED_LENDER + " Sample interest is 4.5% for 30 days.",
            simulated=True,
        )


def _sample_transcript(audio: bytes) -> str | None:
    digest = hashlib.sha256(audio).hexdigest()
    expected_path = SAMPLE_DIR / "mwila-soweto.sha256"
    text_path = SAMPLE_DIR / "mwila-soweto.txt"
    if not expected_path.exists() or not text_path.exists():
        return None
    if digest != expected_path.read_text(encoding="utf-8").strip():
        return None
    return text_path.read_text(encoding="utf-8").strip()


def transcribe_audio(audio: bytes, filename: str) -> Transcript:
    sample = _sample_transcript(audio)
    if settings.stt_uses_openai:
        try:
            response = httpx.post(
                f"{settings.openai_base_url.rstrip('/')}/audio/transcriptions",
                headers={"Authorization": f"Bearer {settings.openai_key}"},
                data={"model": settings.openai_transcribe_model},
                files={"file": (filename or "note.webm", audio, "application/octet-stream")},
                timeout=45.0,
            )
            response.raise_for_status()
            payload = response.json()
            text = (payload.get("text") or "").strip()
            if text:
                return Transcript(text=text, provider="openai", simulated=False, note="Transcribed by the configured speech API.")
        except Exception as exc:  # noqa: BLE001 — fall back so the demo still runs
            log.warning("speech provider failed (%s)", type(exc).__name__)
    if sample:
        return Transcript(
            text=sample,
            provider="simulated_sample",
            simulated=True,
            note=(
                "Bundled Mwila sample transcript. This is not live speech recognition. "
                "Off-the-shelf speech models are weak in Bemba and Nyanja; local-language voice is a roadmap item."
            ),
        )
    raise ProviderNotConfigured(
        "No speech-to-text key is configured, and this file is not the bundled Mwila sample. "
        "Set OPENAI_API_KEY or use the sample voice note. You can also type the sale as text."
    )


def llm_parse_entries(text: str, today_iso: str) -> list[dict] | None:
    if not settings.llm_uses_openai:
        return None
    prompt = (
        "Extract bookkeeping entries from a Zambian informal trader's message. "
        "Languages may mix English, Bemba, and Nyanja (for example nagulisha = sold, ndagula = bought). "
        "Amounts are Zambian kwacha. Return JSON only with key entries, a list of objects "
        '{"type":"sale"|"expense","item":string,"amount":number,"date":"YYYY-MM-DD","confidence":number}. '
        f"Today is {today_iso}. Message:\n{text}"
    )
    try:
        response = httpx.post(
            f"{settings.openai_base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {settings.openai_key}"},
            json={
                "model": settings.openai_chat_model,
                "temperature": 0,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": "You convert trader messages into JSON ledger lines. Never invent amounts."},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=30.0,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        import json

        data = json.loads(content)
        entries = data.get("entries")
        if isinstance(entries, list):
            return entries
    except Exception as exc:  # noqa: BLE001
        log.warning("llm provider failed (%s)", type(exc).__name__)
    return None


class VsdcClient:
    """Stub for the ZRA Smart Invoice / VSDC API. Simulated unless a webhook is configured."""

    def preview(self, payload: dict) -> dict:
        mode = settings.vsdc_provider.lower() if hasattr(settings, "vsdc_provider") else "simulated"
        if mode == "http":
            data = _post_json(settings.vsdc_webhook_url, payload)
            return {
                "provider": str(data.get("provider") or "zra_vsdc_http"),
                "reference": str(data.get("reference") or f"VSDC-{uuid.uuid4().hex[:8].upper()}"),
                "simulated": False,
                "note": str(data.get("note") or "External VSDC adapter accepted a preview. Confirm with ZRA before treating it as filed."),
            }
        return {
            "provider": "zra_vsdc_simulated",
            "reference": f"VSDC-SIM-{uuid.uuid4().hex[:8].upper()}",
            "simulated": True,
            "note": "Simulated Smart Invoice / VSDC preview. Nothing was sent to the Zambia Revenue Authority.",
            "payload_echo": {"currency": "ZMW", "lines": payload.get("lines", [])},
        }


NETWORKS = ("zamtel", "mtn", "airtel")
NETWORK_LABELS = {"zamtel": "Zamtel Money", "mtn": "MTN MoMo", "airtel": "Airtel Money"}
_SUCCESS_STATUSES = {"success", "successful", "completed", "complete", "ts", "ok", "paid", "0"}


@dataclass
class CollectionNotice:
    """Normalized inbound 'payment received' notice."""

    provider: str
    provider_txn_id: str
    amount: Decimal
    currency: str
    occurred_on: date
    payer_reference: str
    payer_msisdn: str | None
    merchant_wallet: str
    narrative: str
    simulated: bool
    provider_name: str
    successful: bool
    note: str


def _dig(payload: dict, *path: str):
    current: object = payload
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _detect_network(payload: dict) -> str:
    explicit = str(payload.get("provider") or payload.get("network") or "").lower()
    for name in NETWORKS:
        if name in explicit:
            return name
    if "momo" in explicit:
        return "mtn"
    if payload.get("financialTransactionId") or isinstance(payload.get("payee"), dict):
        return "mtn"
    transaction = payload.get("transaction")
    if isinstance(transaction, dict) and isinstance(payload.get("merchant"), dict):
        return "airtel"
    if payload.get("transactionId") or payload.get("merchantMsisdn"):
        return "zamtel"
    raise ValueError("Say which network this collection is from: zamtel, mtn, or airtel.")


def _as_text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _phone_or_none(value: object) -> str | None:
    text = _as_text(value)
    if not text:
        return None
    from app.services.phones import normalize_phone
    from fastapi import HTTPException

    try:
        return normalize_phone(text)
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, str) else "Enter a Zambian phone number."
        raise ValueError(detail) from exc


def _require_phone(value: object, field: str) -> str:
    number = _phone_or_none(value)
    if number is None:
        raise ValueError(f"{field} is missing.")
    return number


def _amount(value: object) -> Decimal:
    if value is None or value == "":
        raise ValueError("The collection amount is missing.")
    try:
        amount = q2(value)  # type: ignore[arg-type]
    except Exception as exc:  # noqa: BLE001
        raise ValueError("The collection amount is not a number.") from exc
    if amount <= 0:
        raise ValueError("The collection amount must be greater than zero.")
    if amount > Decimal("1000000"):
        raise ValueError("The collection amount is above the prototype limit.")
    return amount


def _occurred(value: object) -> date:
    from app.services.clock import today as clock_today

    text = _as_text(value)
    if not text:
        return clock_today()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
        return date.fromisoformat(text)
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=LUSAKA)
    return parsed.astimezone(LUSAKA).date()


def _successful(status: object) -> bool:
    text = _as_text(status).lower()
    if not text:
        return True
    return text in _SUCCESS_STATUSES


def _txn(*candidates: object) -> str:
    for candidate in candidates:
        text = re.sub(r"\s+", "", _as_text(candidate))
        if text:
            return text[:64]
    raise ValueError("The provider transaction id is missing.")


class MerchantCollections:
    """Inbound merchant collections.

    Default mode is simulated: the webhook is accepted, nothing is called on
    Zamtel, MTN, or Airtel, and every receipt is labelled simulated.

    ``COLLECTIONS_PROVIDER=http`` is the real-adapter shape. The operator points
    the provider's payment-received callback at ``POST /api/collections/webhook``.
    KwachaBook checks a shared secret (``X-Gateway-Token`` or ``X-Collections-Token``)
    or ``X-Kwachabook-Signature: sha256=<hex HMAC-SHA256 of the raw body>`` using
    ``COLLECTIONS_WEBHOOK_SECRET`` (falling back to ``USSD_GATEWAY_TOKEN``).
    A verified http webhook is stored with ``simulated=false``. This class never
    places an outbound call, so a simulated deployment cannot hit a live rail.

    Canonical body (the simulator and any network can send this):

        {
          "provider": "zamtel" | "mtn" | "airtel",
          "provider_txn_id": "ZM123",
          "amount": "180.00",
          "currency": "ZMW",
          "merchant_wallet": "0977001001",
          "payer_msisdn": "0971555001",
          "payer_reference": "0971555001",
          "narrative": "tomatoes",
          "occurred_on": "2026-12-05",
          "status": "SUCCESS"
        }

    Zamtel Money merchant callback shape:

        {
          "provider": "zamtel",
          "transactionId": "ZM123",
          "amount": "180.00",
          "currency": "ZMW",
          "merchantMsisdn": "0977001001",
          "payerMsisdn": "0971555001",
          "payerName": "Customer",
          "narrative": "tomatoes",
          "timestamp": "2026-12-05T10:00:00+02:00",
          "status": "SUCCESS"
        }

    MTN MoMo request-to-pay callback shape:

        {
          "provider": "mtn",
          "financialTransactionId": "MTN123",
          "amount": "180.00",
          "currency": "ZMW",
          "status": "SUCCESSFUL",
          "payee": {"partyId": "0967001002"},
          "payer": {"partyId": "0961112223"},
          "payerMessage": "braids"
        }

    Airtel Money collection callback shape:

        {
          "provider": "airtel",
          "transaction": {"id": "AM123", "status": "TS", "amount": "180.00", "currency": "ZMW"},
          "merchant": {"msisdn": "0957001003"},
          "customer": {"msisdn": "0951112223"},
          "reference": "mealie"
        }
    """

    def authentic(self, body: bytes, headers) -> bool:
        secret = settings.collections_secret
        if not secret:
            return False
        token = headers.get("x-gateway-token") or headers.get("x-collections-token") or ""
        if token and hmac.compare_digest(token, secret):
            return True
        presented = (headers.get("x-kwachabook-signature") or "").strip()
        if presented.lower().startswith("sha256="):
            presented = presented.split("=", 1)[1].strip()
        if not presented:
            return False
        digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(digest, presented.lower())

    def parse(self, payload: dict, *, force_simulated: bool | None = None) -> CollectionNotice:
        if not isinstance(payload, dict):
            raise ValueError("Webhook body must be a JSON object.")
        provider = _detect_network(payload)
        native_mtn = payload.get("financialTransactionId") or (
            isinstance(payload.get("payee"), dict) and not payload.get("provider_txn_id")
        )
        native_airtel = (
            isinstance(payload.get("transaction"), dict)
            and isinstance(payload.get("merchant"), dict)
            and not payload.get("provider_txn_id")
        )
        native_zamtel = payload.get("transactionId") and not payload.get("provider_txn_id")
        if native_mtn:
            fields = self._mtn(payload)
        elif native_airtel:
            fields = self._airtel(payload)
        elif native_zamtel:
            fields = self._zamtel(payload)
        else:
            fields = self._canonical(payload)
        simulated = True if force_simulated or settings.collections_are_simulated else False
        provider_name = f"{provider}_collections_{'simulated' if simulated else 'http'}"
        label = NETWORK_LABELS[provider]
        if simulated:
            note = simulated_collection(label)
        else:
            note = (
                f"{label} collection accepted by the HTTP adapter after the webhook signature checked. "
                "Confirm the merchant agreement before treating the value as settled."
            )
        return CollectionNotice(
            provider=provider,
            provider_txn_id=fields["provider_txn_id"],
            amount=fields["amount"],
            currency=fields["currency"],
            occurred_on=fields["occurred_on"],
            payer_reference=fields["payer_reference"][:80],
            payer_msisdn=fields["payer_msisdn"],
            merchant_wallet=fields["merchant_wallet"],
            narrative=fields["narrative"][:160] or "customer payment",
            simulated=simulated,
            provider_name=provider_name,
            successful=fields["successful"],
            note=note,
        )

    def _currency(self, value: object) -> str:
        currency = (_as_text(value) or "ZMW").upper()
        if currency != "ZMW":
            raise ValueError("Only ZMW collections are booked in this prototype.")
        return currency

    def _canonical(self, payload: dict) -> dict:
        payer = _phone_or_none(payload.get("payer_msisdn") or payload.get("payerMsisdn"))
        reference = _as_text(payload.get("payer_reference") or payload.get("payerName") or payer or "customer")
        return {
            "provider_txn_id": _txn(payload.get("provider_txn_id"), payload.get("transaction_id"), payload.get("transactionId")),
            "amount": _amount(payload.get("amount")),
            "currency": self._currency(payload.get("currency")),
            "merchant_wallet": _require_phone(payload.get("merchant_wallet") or payload.get("merchant_msisdn"), "Merchant wallet"),
            "payer_msisdn": payer,
            "payer_reference": reference or "customer",
            "narrative": _as_text(payload.get("narrative") or payload.get("item") or "customer payment"),
            "occurred_on": _occurred(payload.get("occurred_on") or payload.get("timestamp")),
            "successful": _successful(payload.get("status")),
        }

    def _zamtel(self, payload: dict) -> dict:
        payer = _phone_or_none(payload.get("payerMsisdn") or payload.get("payer_msisdn"))
        return {
            "provider_txn_id": _txn(payload.get("transactionId"), payload.get("provider_txn_id")),
            "amount": _amount(payload.get("amount")),
            "currency": self._currency(payload.get("currency")),
            "merchant_wallet": _require_phone(payload.get("merchantMsisdn") or payload.get("merchant_wallet"), "Merchant wallet"),
            "payer_msisdn": payer,
            "payer_reference": _as_text(payload.get("payerName") or payer or "customer"),
            "narrative": _as_text(payload.get("narrative") or payload.get("description") or "customer payment"),
            "occurred_on": _occurred(payload.get("timestamp") or payload.get("occurred_on")),
            "successful": _successful(payload.get("status")),
        }

    def _mtn(self, payload: dict) -> dict:
        payer = _phone_or_none(_dig(payload, "payer", "partyId") or payload.get("payer_msisdn"))
        return {
            "provider_txn_id": _txn(payload.get("financialTransactionId"), payload.get("externalId")),
            "amount": _amount(payload.get("amount")),
            "currency": self._currency(payload.get("currency")),
            "merchant_wallet": _require_phone(_dig(payload, "payee", "partyId") or payload.get("merchant_wallet"), "Merchant wallet"),
            "payer_msisdn": payer,
            "payer_reference": _as_text(payer or payload.get("payerMessage") or "customer"),
            "narrative": _as_text(payload.get("payerMessage") or payload.get("payeeNote") or "customer payment"),
            "occurred_on": _occurred(payload.get("occurred_on")),
            "successful": _successful(payload.get("status")),
        }

    def _airtel(self, payload: dict) -> dict:
        transaction = payload.get("transaction") if isinstance(payload.get("transaction"), dict) else {}
        payer = _phone_or_none(_dig(payload, "customer", "msisdn") or payload.get("payer_msisdn"))
        return {
            "provider_txn_id": _txn(transaction.get("id"), payload.get("provider_txn_id")),
            "amount": _amount(transaction.get("amount") if transaction.get("amount") not in (None, "") else payload.get("amount")),
            "currency": self._currency(transaction.get("currency") or payload.get("currency")),
            "merchant_wallet": _require_phone(_dig(payload, "merchant", "msisdn") or payload.get("merchant_wallet"), "Merchant wallet"),
            "payer_msisdn": payer,
            "payer_reference": _as_text(payer or payload.get("reference") or "customer"),
            "narrative": _as_text(payload.get("reference") or payload.get("narrative") or "customer payment"),
            "occurred_on": _occurred(payload.get("occurred_on") or transaction.get("date")),
            "successful": _successful(transaction.get("status") if transaction.get("status") is not None else payload.get("status")),
        }


sms_gateway = SmsGateway()
mobile_money = MobileMoney()
zra_filing = ZraFiling()
vsdc_client = VsdcClient()
lender_desk = LenderDesk()
merchant_collections = MerchantCollections()
