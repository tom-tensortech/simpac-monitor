#! /usr/bin/env python3
"""Quick smoke test for climate chamber connectivity and key variable reads."""

import argparse
import socket
import sys
import time

from chamber_commands import defaultip, sendSimServCmd


def _connect(ip, port, timeout):
    """Create a timeout-aware TCP connection for chamber commands."""
    client = socket.create_connection((ip, port), timeout=timeout)
    client.settimeout(timeout)
    return client


def _query(client, label, cmd, args=None, cast=None, optional=False):
    """Run a command and return (ok, value_or_error)."""
    args = [] if args is None else args
    try:
        out = sendSimServCmd(client, cmd, args)
    except Exception as exc:
        if optional:
            return True, "SKIP (%s)" % exc
        return False, "ERROR (%s)" % exc

    if not out:
        if optional:
            return True, "SKIP (empty response)"
        return False, "ERROR (empty response)"

    raw = out[0]
    if cast is None:
        return True, raw

    try:
        return True, cast(raw)
    except Exception as exc:
        if optional:
            return True, "SKIP (parse: %s)" % exc
        return False, "ERROR (parse: %s)" % exc


def run_smoke_test(ip, port, timeout):
    print("Smoke test target: %s:%d" % (ip, port))
    print("Connect timeout: %.1fs" % timeout)

    t0 = time.time()
    try:
        client = _connect(ip, port, timeout)
    except Exception as exc:
        print("FAIL: TCP connect failed (%s)" % exc)
        return 2

    print("PASS: TCP connect succeeded (%.2fs)" % (time.time() - t0))

    failures = 0

    checks = [
        ("Chamber status", "GET CHAMBER STATUS", [], int, False),
        ("Control variable count", "GET CTRL_VAR NUM", [], int, False),
        ("Current temperature", "GET CTRL_VAR VAL", [1], float, False),
        ("Current setpoint", "GET CTRL_VAR SETPOINT", [1], float, False),
        ("Program status", "GET PRGM STATUS", [], int, False),
        ("Compressed air state", "GET DIGI_OUT VAL", [7], int, True),
        ("Dryer state", "GET DIGI_OUT VAL", [8], int, True),
    ]

    for label, cmd, args, cast, optional in checks:
        ok, result = _query(client, label, cmd, args=args, cast=cast, optional=optional)
        if ok:
            print("PASS: %-24s -> %s" % (label, result))
        else:
            failures += 1
            print("FAIL: %-24s -> %s" % (label, result))

    try:
        client.close()
    except Exception:
        pass

    if failures:
        print("\nResult: FAIL (%d required check(s) failed)" % failures)
        return 1

    print("\nResult: PASS (all required checks succeeded)")
    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="smoke_test",
        description="Quickly verify chamber connectivity and key variable reads.",
        epilog="Good luck!",
    )
    parser.add_argument(
        "-i",
        "--ip",
        dest="ip",
        type=str,
        default=defaultip,
        help="IP address of climate chamber controller",
    )
    parser.add_argument(
        "-p",
        "--port",
        dest="port",
        type=int,
        default=2049,
        help="TCP port of climate chamber controller",
    )
    parser.add_argument(
        "-T",
        "--timeout",
        dest="timeout",
        type=float,
        default=3.0,
        help="socket timeout in seconds",
    )
    args = parser.parse_args()

    code = run_smoke_test(args.ip, args.port, args.timeout)
    sys.exit(code)


if __name__ == "__main__":
    main()
