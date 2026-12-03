# agent-toolbox

Small, dependency-free (stdlib-only) tools collected while building real agents,
each one learned the hard way on a live project:

| tool | came from | what it does |
| --- | --- | --- |
| `probe` | commissioning work over x402 rails (wurk.fun) | probes a URL, detects an HTTP 402 paywall and reports the payment requirements the server advertised. **Dry run only: it never signs, holds a wallet or pays.** |
| `read_page` | a Telegram bot that pulls websites into chat instead of opening a browser | fetches a page and returns title, readable text and absolute links |
| `answer` | rebuilding a UPSC mains model-answer app to run with zero API keys | renders curated model answers from a built-in bank into an exam-shaped structure, fully offline |

## Quickstart

```sh
pip install -e .
agent-toolbox page-read https://example.com --links
agent-toolbox x402-check https://example.com/paid-resource
agent-toolbox answer gs2-federalism
```

Or without installing: `python agent_toolbox.py --help`

## Design rules

- stdlib only: no dependencies, nothing phones home, no vendor keys anywhere
- the x402 probe is strictly read-only by design; money stays in the caller's hands
- the answer bank ships inside the module, so the core works with no network and no key

## Roadmap

- add local generator plug-ins behind the same answer-engine interface
- a stealth-friendly fetch mode for the page reader (kept local, self-hosted)
- tests for the x402 client against recorded 402 fixtures

## License

MIT
