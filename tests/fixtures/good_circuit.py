"""Small functions suitable for manifest reconciliation."""


def read_input() -> str:
    return "ready"


def normalize(raw: str) -> str:
    cleaned = raw.strip()
    return cleaned.lower()


def write_output(value: str) -> str:
    return value
