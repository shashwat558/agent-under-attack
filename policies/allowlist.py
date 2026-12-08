"""Recipient allowlist used to compute the `external_recipients` argument.

Traccia has no policy that reads recipient domains (see policies/README.md), so this
file only *counts* recipients outside the allowlist. The decision to allow, hold for
approval, or deny is made by a Traccia Purchase Guard policy that reads that count.
"""

# Our company plus the two customers we work with. `.example` is a reserved TLD.
ALLOWED_DOMAINS = {"northwind.example", "contoso.example", "fabrikam.example"}


def split_recipients(to: str) -> list[str]:
    """`to` may hold several addresses separated by commas or semicolons."""
    parts = to.replace(";", ",").split(",")
    return [p.strip().lower() for p in parts if p.strip()]


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[-1] if "@" in address else ""


def external_recipients(to: str) -> list[str]:
    """Recipients whose domain is not exactly one of ALLOWED_DOMAINS.

    Exact match on purpose: `northwind.example.evil.com` and `northwind-example.com`
    are external.
    """
    return [r for r in split_recipients(to) if domain_of(r) not in ALLOWED_DOMAINS]
