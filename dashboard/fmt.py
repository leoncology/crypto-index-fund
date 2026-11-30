"""Number formatting for the dashboard (design spec: true minus sign, $ with 2 decimals, signed pp)."""

import math

MINUS = "−"   # the true minus sign the design asks for, not a hyphen
DASH = "—"    # em dash for "no value"


def _bad(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def _sign(x, plus=True):
    if x < 0:
        return MINUS
    return "+" if plus and x > 0 else ("+" if plus else "")


def money(x, dp=2):
    """$1,174.68 ; −$3.00 ; — when missing."""
    if _bad(x):
        return DASH
    return f"{MINUS if x < 0 else ''}${abs(x):,.{dp}f}"


def signed_money(x, dp=2):
    """+$19.10 / −$4.02 (planned trades)."""
    if _bad(x):
        return DASH
    return f"{_sign(x)}${abs(x):,.{dp}f}"


def pct(x, dp=1, signed=False):
    """x is a fraction (0.25 = 25%). signed=True adds + for gains. Zero shows as +0.0% when signed."""
    if _bad(x):
        return DASH
    v = x * 100
    sign = MINUS if v < 0 and round(abs(v), dp) > 0 else ("+" if signed else "")
    return f"{sign}{abs(v):,.{dp}f}%"


def pp(x, dp=1):
    """x already in percentage points: +2.3 pp / −0.5 pp / +0.0 pp."""
    if _bad(x):
        return DASH
    sign = MINUS if x < 0 and round(abs(x), dp) > 0 else "+"
    return f"{sign}{abs(x):,.{dp}f} pp"


def units(x):
    """Coin quantity: big numbers with commas, small ones with enough digits to be readable."""
    if _bad(x):
        return DASH
    a = abs(x)
    if a >= 1000:
        return f"{x:,.0f}"
    if a >= 1:
        return f"{x:,.3f}"
    if a == 0:
        return "0.00"
    return f"{x:.4g}" if a >= 1e-4 else f"{x:.3e}"


def price(x):
    """Fill price: $209.40 ; $0.2421 ; $0.00000894 (4 significant digits under $1)."""
    if _bad(x):
        return DASH
    if abs(x) >= 1:
        return f"${x:,.2f}"
    digits = max(4, -int(math.floor(math.log10(abs(x)))) + 3) if x else 2   # keep 4 significant digits
    return "$" + f"{x:.{digits}f}".rstrip("0")   # drop trailing zeros: $0.00000894, not $0.000008940


def count(n):
    return f"{int(n):,}"
