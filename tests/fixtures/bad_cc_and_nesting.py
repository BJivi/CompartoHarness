"""Intentionally invalid examples used by the verifier tests."""


def too_complex(value, other, flag):
    if value and other or flag:
        return [item for item in range(5) if item > 1]
    return 0


def too_nested(items):
    for item in items:
        if item:
            return item
    return None


def compressed(values):
    nested_values = [[item for item in group] for group in values]
    dense_transform = lambda value: str(int(float(abs(round(value)))))
    return nested_values, dense_transform
