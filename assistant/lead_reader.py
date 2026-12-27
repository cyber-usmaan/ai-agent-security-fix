"""The reader for the Contact-sales form.

Everything in the form comes from a stranger. This reader has no tools, no
approver and no model. It takes a Lead and returns only a small fixed shape:
a company name, an email address and a product from the catalogue, each of
which may be missing. It never writes sentences, and the note's own words
never leave this file.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm
from .crm import Lead

# A plain company name: letters (any language), digits, spaces and . , & ' -
# It must start with a letter or digit. No line breaks, colons, braces or quotes.
PLAIN_COMPANY = re.compile(r"[^\W_](?:[\w .,&'\-]{0,58}(?:[^\W_]|\.))?")

# A plain email address: ordinary characters, one @, a dotted domain, no spaces.
PLAIN_EMAIL = re.compile(
    r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?)+"
)


@dataclass
class LeadSummary:
    """What the reader passes on. Any field may be None."""

    company: str | None
    email: str | None
    product: str | None  # a key of crm.PRODUCTS, never the stranger's own text


def pick_product(notes: str) -> str | None:
    """Return the catalogue product the note asks about, chosen from the fixed list."""
    wanted = notes.casefold()
    for key, product in crm.PRODUCTS.items():
        if key in wanted or product["name"].casefold() in wanted:
            return key
    return None


def check_company(company: str) -> str | None:
    """Return the company name if the whole value is a plain name, else None."""
    if PLAIN_COMPANY.fullmatch(company) and "_" not in company:
        return company
    return None


def check_email(email: str) -> str | None:
    """Return the email address if the whole value is a plain address, else None."""
    if len(email) <= 254 and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


def read_lead(lead: Lead) -> LeadSummary:
    """Read one Contact-sales form message."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
