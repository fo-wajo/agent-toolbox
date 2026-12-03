"""agent-toolbox: small, dependency-free tools collected while building real agents.

Three stdlib-only tools, each one learned the hard way on a live project:

- ``probe``            x402 paywall probe (dry run, never pays)
- ``read_page``        readable-page fetcher (title, text, links)
- ``answer``           no-key model-answer engine (built-in bank, offline)

Run ``python agent_toolbox.py --help`` or install the package and use the
``agent-toolbox`` command.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

__version__ = "0.1.0"

# --------------------------------------------------------------------------
# x402 paywall probe (dry run)
#
# Collected from commissioning work over x402 rails (wurk.fun, Dec 2026).
# This client only reads: it fetches a URL and, when the server answers
# HTTP 402, reports the payment requirements the server advertised. It never
# signs, never holds a wallet and never sends money; plugging a signer in is
# left entirely to the caller.
# --------------------------------------------------------------------------

PAYMENT_HEADER = "x-payment-required"
_USER_AGENT = "agent-toolbox/0.1 (x402 dry-run probe)"


def probe(url: str, timeout: float = 20.0) -> dict:
    """Fetch url and describe any x402 paywall it hits. Read-only."""
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(200_000)
            return {
                "url": url,
                "status": resp.status,
                "paywalled": False,
                "payment_required": None,
                "content_type": resp.headers.get("content-type", ""),
                "body_bytes": len(body),
                "error": None,
            }
    except urllib.error.HTTPError as err:
        if err.code != 402:
            return {
                "url": url,
                "status": err.code,
                "paywalled": False,
                "payment_required": None,
                "error": f"HTTP {err.code}",
            }
        raw = err.headers.get(PAYMENT_HEADER) or ""
        parsed = None
        if raw:
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = {"unparsed": raw[:2000]}
        accepts = parsed.get("accepts") if isinstance(parsed, dict) else None
        return {
            "url": url,
            "status": 402,
            "paywalled": True,
            "payment_required": parsed,
            "accepts": accepts,
            "error": None,
        }
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        return {
            "url": url,
            "status": None,
            "paywalled": False,
            "payment_required": None,
            "error": str(err),
        }


# --------------------------------------------------------------------------
# readable-page fetcher
#
# Collected from building a Telegram bot that pulls a website's content into
# chat instead of opening a browser (Oct-Nov 2026). The useful part of a page
# is not its markup: it is the visible text and the links.
# --------------------------------------------------------------------------

_SKIP = {"script", "style", "noscript", "template", "svg", "iframe"}
_BLOCK = {
    "p", "div", "section", "article", "li", "br", "tr", "ul", "ol", "table",
    "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre",
}
_PAGE_USER_AGENT = "agent-toolbox/0.1 (readable page fetcher)"


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._in_title = False
        self._skip_depth = 0
        self._href: str | None = None
        self._link_text: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _SKIP:
            self._skip_depth += 1
            return
        if tag == "title":
            self._in_title = True
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._link_text = []
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP and self._skip_depth:
            self._skip_depth -= 1
            return
        if tag == "title":
            self._in_title = False
        if tag == "a" and self._href is not None:
            text = "".join(self._link_text).strip()
            if text:
                self.links.append((text, self._href))
            self._href = None
            self._link_text = []
        if tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_title:
            self.title += data
        if self._href is not None:
            self._link_text.append(data)
        self.parts.append(data)


def _clean(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    out: list[str] = []
    for line in lines:
        if line or (out and out[-1]):
            out.append(line)
    while out and not out[-1]:
        out.pop()
    return "\n".join(out)


def read_page(url: str, timeout: float = 20.0, max_links: int = 100) -> dict:
    """Return the page's title, readable text and absolute links."""
    req = urllib.request.Request(url, headers={"User-Agent": _PAGE_USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        html = resp.read(2_000_000).decode(
            resp.headers.get_content_charset() or "utf-8", "replace"
        )

    reader = _Reader()
    reader.feed(html)
    links = [{"text": text, "url": urljoin(url, href)} for text, href in reader.links[:max_links]]
    return {
        "url": url,
        "title": reader.title.strip(),
        "text": _clean("".join(reader.parts)),
        "links": links,
    }


# --------------------------------------------------------------------------
# no-key answer engine
#
# Collected from rebuilding a UPSC mains model-answer app to run with zero
# API keys (Dec 2026): curated answers live in a bank shipped with the tool
# and render into an exam-shaped structure offline. Live generation is a
# plug-in concern; the core never needs a key and never phones home.
# --------------------------------------------------------------------------

SAMPLE_BANK = [
    {
        "id": "gs2-federalism",
        "question": "Federalism under the Indian Constitution is not confederal. Examine. (GS2)",
        "intro": "The Indian Constitution blends federal division of powers with a strong Union tilt, which courts and scholars have described as federal in form and unitary in spirit.",
        "body": [
            {
                "heading": "Federal features",
                "points": [
                    "Dual polity with Union and State lists under the Seventh Schedule",
                    "Written Constitution with constitutionally entrenched States",
                    "Independent judiciary, including the Supreme Court as federal umpire",
                ],
            },
            {
                "heading": "Unitary tilt",
                "points": [
                    "Single citizenship and an integrated judiciary",
                    "Emergency powers under Articles 352, 356 and 360 convert the system toward unitary working",
                    "Residuary powers and Parliament's authority under Articles 249 and 254 favour the Union",
                ],
            },
        ],
        "conclusion": "The scheme is a deliberate middle path: States are not mere agents of the Centre, yet the Union holds the levers that matter in a crisis, so Indian federalism is cooperative rather than confederal.",
        "keywords": ["Seventh Schedule", "Article 356", "cooperative federalism", "residuary powers"],
    },
    {
        "id": "gs3-zbnf",
        "question": "What is Zero Budget Natural Farming? Discuss its prospects and challenges in India. (GS3)",
        "intro": "Zero Budget Natural Farming (ZBNF) is a low-input, chemical-free farming method built around local cow-based inputs and mulching, designed to cut cultivation costs to nearly zero.",
        "body": [
            {
                "heading": "Prospects",
                "points": [
                    "Cuts input costs and debt pressure on small farmers",
                    "Improves soil microbiology and moisture retention over time",
                    "Aligns with climate goals through lower emissions and chemical use",
                ],
            },
            {
                "heading": "Challenges",
                "points": [
                    "Yield evidence is contested; transitions can depress output in the short run",
                    "Certification and market linkages for naturally grown produce remain thin",
                    "Scaling training and input clusters (e.g. bio-input resource centres) needs steady public support",
                ],
            },
        ],
        "conclusion": "ZBNF is promising as a cost-reducing, sustainable option, but its nationwide case rests on credible yield trials, certification pathways and market access rather than enthusiasm alone.",
        "keywords": ["ZBNF", "bio-inputs", "soil health", "AP model", "natural farming mission"],
    },
    {
        "id": "history-1857",
        "question": "The Revolt of 1857 was not a mere sepoy mutiny. Discuss. (History)",
        "intro": "Beginning at Meerut in May 1857, the uprising spread across the Gangetic plain and central India, drawing in peasantry, artisans and dispossessed chiefs alongside the sepoys.",
        "body": [
            {
                "heading": "Beyond the barracks",
                "points": [
                    "Economic grievances: revenue settlements, depletion of zamindari and artisan livelihoods",
                    "Political anxieties: the Doctrine of Lapse and fears over religion and annexation",
                    "Civil participation: proclamations at Delhi and local leadership, not only regimental action",
                ],
            },
            {
                "heading": "Why the mutiny label persists",
                "points": [
                    "Limited geographic spread and absence of a unified all-India programme",
                    "Leadership fragmented across Nana Saheb, Kunwar Singh, Begum Hazrat Mahal and others",
                ],
            },
        ],
        "conclusion": "The revolt was a broad social uprising with military sparks, and while its limits were real, calling it a mere sepoy mutiny understates the depth of grievance that carried it.",
        "keywords": ["Meerut", "Doctrine of Lapse", "Begum Hazrat Mahal", "Kanpur", "Gangetic plain"],
    },
]


def render(entry: dict) -> str:
    lines: list[str] = [entry["question"].strip(), ""]
    lines += ["INTRO", entry["intro"].strip(), ""]
    for section in entry["body"]:
        lines.append(section["heading"].upper())
        for point in section["points"]:
            lines.append(f"- {point}")
        lines.append("")
    lines += ["CONCLUSION", entry["conclusion"].strip()]
    if entry.get("keywords"):
        lines += ["", "KEYWORDS: " + ", ".join(entry["keywords"])]
    return "\n".join(lines)


def find(question: str, bank=None) -> dict | None:
    q = question.strip().lower()
    for entry in SAMPLE_BANK:
        if q in (entry["question"].strip().lower(), str(entry.get("id", "")).lower()):
            return entry
    return None


def answer(question: str, bank=None) -> str | None:
    entry = find(question, bank)
    return render(entry) if entry else None


# --------------------------------------------------------------------------
# command line
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-toolbox",
        description="Small dependency-free tools collected while building agents.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_read = sub.add_parser("page-read", help="print a page's readable text (and optionally its links)")
    p_read.add_argument("url")
    p_read.add_argument("--links", action="store_true")

    p_pay = sub.add_parser("x402-check", help="probe a URL for an x402 paywall (dry run, never pays)")
    p_pay.add_argument("url")

    p_ans = sub.add_parser("answer", help="render a model answer from the built-in bank")
    p_ans.add_argument("question")

    args = parser.parse_args(argv)

    if args.command == "page-read":
        page = read_page(args.url)
        print(page["title"] or page["url"])
        print()
        print(page["text"])
        if args.links:
            print()
            for link in page["links"]:
                print(f"- {link['text']}: {link['url']}")
    elif args.command == "x402-check":
        print(json.dumps(probe(args.url), indent=2, default=str))
    elif args.command == "answer":
        out = answer(args.question)
        print(out if out else "no entry for that question; the bank ships small, add yours.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
