from __future__ import annotations

import hashlib
import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import httpx

from app.core.config import settings
from app.copy import SIMULATED_FILING, SIMULATED_LENDER, SIMULATED_MONEY
from app.money import q2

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


sms_gateway = SmsGateway()
mobile_money = MobileMoney()
zra_filing = ZraFiling()
vsdc_client = VsdcClient()
lender_desk = LenderDesk()
