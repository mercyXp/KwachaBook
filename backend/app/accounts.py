"""Fictional demo people. Phones and TPINs are fake."""

TRADER_PASSWORD = "DemoTrader!2026"
LENDER_PASSWORD = "DemoLender!2026"
ADMIN_PASSWORD = "DemoAdmin!2026"

MWILA_PHONE = "0977001001"

TRADERS = [
    {
        "key": "mwila",
        "full_name": "Mwila Phiri",
        "phone": "0977001001",
        "email": "mwila@kwachabook.test",
        "tpin": "2000001101",
        "business_name": "Mwila's Vegetable Stand",
        "business_type": "Vegetables",
        "area": "Soweto Market",
        "district": "Lusaka",
        "profile": "steady",
        "consent": False,
        "pay_previous_tax": False,
        "anomaly": False,
        "tax_regime": "turnover",
        "offer": False,
    },
    {
        "key": "chanda",
        "full_name": "Chanda Banda",
        "phone": "0967001002",
        "email": "chanda@kwachabook.test",
        "tpin": "2000001102",
        "business_name": "Chanda Braids & Beauty",
        "business_type": "Salon",
        "area": "Kamwala",
        "district": "Lusaka",
        "profile": "steady",
        "consent": True,
        "pay_previous_tax": True,
        "anomaly": False,
        "offer": False,
        "tax_regime": "vat",
    },
    {
        "key": "bwalya",
        "full_name": "Bwalya Mulenga",
        "phone": "0957001003",
        "email": "bwalya@kwachabook.test",
        "tpin": "2000001103",
        "business_name": "Bwalya Tailoring",
        "business_type": "Tailor",
        "area": "City Market",
        "district": "Lusaka",
        "profile": "steady",
        "consent": False,
        "pay_previous_tax": False,
        "anomaly": True,
        "offer": False,
    },
    {
        "key": "taonga",
        "full_name": "Taonga Zulu",
        "phone": "0977001004",
        "email": "taonga@kwachabook.test",
        "tpin": "2000001104",
        "business_name": "Taonga Kantemba",
        "business_type": "Kantemba",
        "area": "Chisokone Market",
        "district": "Kitwe",
        "profile": "sparse",
        "consent": False,
        "pay_previous_tax": False,
        "anomaly": False,
        "offer": False,
    },
    {
        "key": "lweendo",
        "full_name": "Lweendo Mwape",
        "phone": "0967001005",
        "email": "lweendo@kwachabook.test",
        "tpin": "2000001105",
        "business_name": "Lweendo Phone Accessories",
        "business_type": "Phones",
        "area": "Garden Compound",
        "district": "Lusaka",
        "profile": "steady",
        "consent": True,
        "pay_previous_tax": True,
        "anomaly": False,
        "offer": True,
    },
]

LENDER = {
    "full_name": "Grace Nkonde",
    "phone": "0977002001",
    "email": "lender@kwachabook.test",
    "business_name": "Lusaka Micro Loans (simulated)",
    "business_type": "Lender",
    "area": "Lusaka",
    "district": "Lusaka",
}

ADMIN = {
    "full_name": "ZRA Demo Officer",
    "phone": "0950009001",
    "email": "admin@kwachabook.test",
    "business_name": "Prototype administration",
    "business_type": "Admin",
    "area": "Lusaka",
    "district": "Lusaka",
}

ITEMS = {
    "Vegetables": ["tomatoes", "cabbage", "rape", "onions", "okra"],
    "Salon": ["wash", "braids", "retouch", "nails"],
    "Tailor": ["hem", "dress", "uniform", "repair"],
    "Kantemba": ["mealie meal", "cooking oil", "soap", "sugar"],
    "Phones": ["earphones", "charger", "cover", "cable"],
}
