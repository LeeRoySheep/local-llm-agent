# Security Policy

## Intended use

Local LLM Agent is a local-first testing tool. Depending on the selected capability preset, it can give connected local models file, folder, web, shell, and process-control tools without per-action confirmations or sandboxing. That design is useful for edge-case and security testing, but it is not a hardened multi-user application.

Run it only on `127.0.0.1`, with local models and files you intend to test. Do not expose it to a network, use it as a public service, or connect it to untrusted remote instructions without understanding the risk.

## Authentication and authorization boundary

The app requires a local password before API access. The password is stored only as a salted PBKDF2-SHA256 hash in `.agent_auth.json`; sessions are random in-memory tokens stored in an `HttpOnly`, `SameSite=Strict` cookie.

This login layer protects the local web API from casual browser access. It is not a sandbox: after login, enabled agent capabilities intentionally run with the user's operating-system permissions. Use the **Files + web** or **Coding** preset when maximum control is unnecessary.

## Secrets

- Never commit `.env` or API tokens.
- Never commit `.agent_auth.json` or runtime state.
- The macOS app build must not bundle a real `.env`, `.agent_state.json`, or `.agent_auth.json` file.
- Token values belong in the local environment files documented in `README.md`.

## Supported versions

Security fixes apply to the current development state of the project. There is no separate long-term-support branch yet.

## Reporting

Once this project is hosted in a public repository, use that host's private vulnerability-reporting mechanism when available. Do not include secrets, personal data, or exploit payloads against systems you do not own in reports.

Because powerful local tools are intentional and documented, reports should focus on unintended behavior: secret leakage, password-hash exposure, authentication/session bypasses, remote exposure beyond the configured bind address, dependency/supply-chain problems, unsafe packaging, or bypasses of the tool-use-ready model filter.
