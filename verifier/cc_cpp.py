#!/usr/bin/env python3
"""C++ complexity verifier using the shared stdlib token scanner."""

try:
    from verifier.cc_native import main as native_main
except ImportError:
    from cc_native import main as native_main


def main(argv=None):
    return native_main(argv, language="cpp")


if __name__ == "__main__":
    raise SystemExit(main())
