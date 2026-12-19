# Security Policy

## Intended use

Local LLM Agent is a local-first testing tool. It intentionally gives connected local models file, folder, and web tools without per-action confirmations or path sandboxing. That design is useful for edge-case and security testing, but it is not a hardened multi-user application.

Run it only on `127.0.0.1`, with local models and files you intend to test. Do not expose it to a network, use it as a public service, or connect it to untrusted remote instructions without understanding the risk.

## Secrets

- Never commit `.env` or API tokens.
- The macOS app build must not bundle a real `.env` file.
- Token values belong in the local environment files documented in `README.md`.

## Supported versions

Security fixes apply to the current development state of the project. There is no separate long-term-support branch yet.

## Reporting

Once this project is hosted in a public repository, use that host's private vulnerability-reporting mechanism when available. Do not include secrets, personal data, or exploit payloads against systems you do not own in reports.

Because the lack of sandboxing is intentional and documented, reports should focus on unintended behavior: secret leakage, remote exposure beyond the configured bind address, dependency/supply-chain problems, unsafe packaging, or bypasses of the tool-use-ready model filter.
