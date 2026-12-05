SAMPLE_TAX_LABEL = (
    "SAMPLE illustrative turnover-tax rate for this prototype only. "
    "This is not the official current ZRA rate and must not be used for a real return."
)

SAMPLE_VAT_LABEL = (
    "SAMPLE illustrative VAT rate for this prototype only. "
    "This is not the official current ZRA VAT rate and must not be used for a real return."
)

SAMPLE_THRESHOLD_LABEL = (
    "SAMPLE annual turnover figure for this prototype only. "
    "It is not the official ZRA VAT-registration threshold."
)

SMART_INVOICE_NOTE = (
    "This trader is marked VAT-registered in the prototype, so ZRA Smart Invoice would apply. "
    "The VSDC preview is simulated and nothing is sent to the Zambia Revenue Authority."
)

NOT_A_PARTNERSHIP = (
    "Independent prototype for the ZRA x Zamtel Innovation Challenge 2026. "
    "Not an official ZRA or Zamtel service. No partnership or endorsement is claimed."
)

SIMULATED_MONEY = (
    "Simulated Zamtel mobile money. No wallet was debited and this is not a ZRA receipt."
)


def simulated_collection(network_label: str) -> str:
    return (
        f"Simulated {network_label} collection. No wallet was debited. "
        f"This is not a live {network_label} payment."
    )

SIMULATED_FILING = (
    "Simulated filing acknowledgement. Nothing was sent to the Zambia Revenue Authority."
)

SIMULATED_LENDER = (
    "Simulated lender offer. This is not a real loan and the interest figure is a sample."
)
