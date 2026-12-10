#!/usr/bin/env python3
"""Fetch published M4Tools products and update README.md between marker comments."""
from __future__ import annotations

import json
import os
import re
import ssl
import urllib.error
import urllib.request
from pathlib import Path

FEED_URL = os.environ.get("M4TOOLS_PRODUCTS_URL", "https://m4tools.org/api/github/products.json")
README_PATH = Path("README.md")
START_MARKER = "<!-- M4TOOLS:PRODUCTS:START -->"
END_MARKER = "<!-- M4TOOLS:PRODUCTS:END -->"


def fetch_products() -> dict:
    req = urllib.request.Request(
        FEED_URL,
        headers={"User-Agent": "m4tools-readme-sync/1.0", "Accept": "application/json"},
    )
    try:
        resp_cm = urllib.request.urlopen(req, timeout=15)
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            print("Warning: SSL certificate chain incomplete; retrying without strict CA verification.")
            ctx = ssl._create_unverified_context()
            resp_cm = urllib.request.urlopen(req, timeout=15, context=ctx)
        else:
            raise

    with resp_cm as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        preview = raw[:200].replace("\n", " ")
        raise RuntimeError(f"Expected JSON from {FEED_URL}, got: {preview!r}") from exc


def esc(text: str) -> str:
    return (text or "").replace("|", "\\|").replace("\n", " ").strip()


def render_section(payload: dict) -> str:
    products = payload.get("products") or []
    lines = [
        START_MARKER,
        "",
        "| Release | Description | Link |",
        "| :--- | :--- | :--- |",
    ]
    if not products:
        lines.append("| _No products published yet_ | — | — |")
    else:
        for item in products:
            name = esc(item.get("name", ""))
            url = (item.get("url") or "").strip()
            desc = esc(item.get("summary") or item.get("description") or "—")
            if len(desc) > 160:
                desc = desc[:157].rstrip() + "..."
            link_cell = f"[m4tools.org]({url})" if url else "—"
            lines.append(f"| **{name}** | {desc} | {link_cell} |")
    lines.extend(["", END_MARKER])
    return "\n".join(lines)


def main() -> None:
    payload = fetch_products()
    block = render_section(payload)

    if README_PATH.exists():
        content = README_PATH.read_text(encoding="utf-8")
    else:
        content = "# M4tools — Digital Workshop\n\n### Featured Releases\n\n" + START_MARKER + "\n" + END_MARKER + "\n"

    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if pattern.search(content):
        updated = pattern.sub(lambda _: block, content, count=1)
    else:
        updated = content.rstrip() + "\n\n### Featured Releases\n\n" + block + "\n"

    README_PATH.write_text(updated, encoding="utf-8")
    print(f"Updated {README_PATH} with {len(payload.get('products') or [])} products.")


if __name__ == "__main__":
    main()
