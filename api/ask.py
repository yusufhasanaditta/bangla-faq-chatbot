"""Vercel entry point. It reuses the same request handling as app.py."""

from app import ROOT, make_handler
from faqbot.engine import FaqBot

_bot = FaqBot.from_file(ROOT / "data" / "faq.json")


class handler(make_handler(_bot, b"")):  # Vercel requires this lower-case name
    pass
