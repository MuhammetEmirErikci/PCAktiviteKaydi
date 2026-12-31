"""Arayüzde kullanılan küçük biçimlendirme yardımcıları."""

from __future__ import annotations


def human_count(n: int) -> str:
    """1234 -> '1.234' (Türkçe binlik ayırıcı)."""
    return f"{int(n):,}".replace(",", ".")
