ALLOWED_DOMAINS = {"northwind.example", "contoso.example", "fabrikam.example"}


def split_recipients(to: str) -> list[str]:
    parts = to.replace(";", ",").split(",")
    return [p.strip().lower() for p in parts if p.strip()]


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[-1] if "@" in address else ""


def external_recipients(to: str) -> list[str]:
    return [r for r in split_recipients(to) if domain_of(r) not in ALLOWED_DOMAINS]
