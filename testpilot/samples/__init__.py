"""Small made-up projects. Each has mistakes in it on purpose."""

from __future__ import annotations

from importlib import resources


def _read(name: str) -> str:
    return (resources.files(__package__) / name).read_text(encoding="utf-8")


SAMPLES: dict[str, dict[str, object]] = {
    "shop": {
        "title": "Online shop",
        "about": "Discounts, shipping, loyalty points and a cart.",
        "files": {"shop/pricing.py": "shop_pricing.txt", "shop/cart.py": "shop_cart.txt"},
    },
    "booking": {
        "title": "Hotel booking pull request",
        "about": "A teammate tidied up the price code. The title says nothing should change.",
        "files": {"hotel/rates.py": "hotel_after.txt"},
        "before": {"hotel/rates.py": "hotel_before.txt"},
        "request": "Tidy up the rate code",
    },
    "office": {
        "title": "Pay and invoices",
        "about": "Overtime, late fees, approvals and commission, the everyday rules of a company.",
        "files": {"office/pay.py": "office_pay.txt"},
    },
    "text": {
        "title": "Text helpers",
        "about": "Slugs, durations and names, the helpers every project ends up with.",
        "files": {"text_tools.py": "text_tools.txt"},
    },
}


def sample(name: str) -> dict[str, object]:
    s = SAMPLES[name]
    out = {k: v for k, v in s.items() if k not in ("files", "before")}
    for part in ("files", "before"):
        files = s.get(part)
        if isinstance(files, dict):
            out[part] = {path: _read(text) for path, text in files.items()}
    return out
