# Security Policy

## Intended use

Local LLM Agent is a local-first testing tool. Depending on the selected capability preset, it can give connected local models file, folder, web, shell, and process-control tools without per-action confirmations or sandboxing. That design is useful for edge-case and security testing, but it is not a hardened multi-user application.

The application intentionally has **no login, account system, session layer, filesystem sandbox, command sandbox, or network allowlist**. Run it only on `127.0.0.1`, with local models and files you intend to test. Do not expose it to a network, use it as a public service, or connect it to untrusted remote instructions without understanding the risk.

The iOS companion app defaults to the simulator's `127.0.0.1` backend connection. Using it from a physical iPhone or iPad requires explicitly binding the backend to a LAN interface with `AGENT_HOST=0.0.0.0`. That makes the unauthenticated, high-power API reachable by that network; enable it only temporarily on a network you trust.

## Authorization boundary

There is no application-level authorization boundary after the server starts. Enabled agent capabilities intentionally run with the user's operating-system permissions. Use the **Files + web** or **Coding** preset when maximum control is unnecessary, and do not run the server in the foreground of a shared or untrusted environment.

## Secrets

- Never commit `.env` or API tokens.
- Never commit runtime state or local credential material.
- Treat `.agent_workflow.jsonl` as sensitive: debug mode can contain prompts, paths, file contents, command output, and accidental secrets.
- Platform app builds must not bundle a real `.env`, `.agent_state.json`, or `.agent_workflow.jsonl` file.
- Token values belong in the local environment files documented in `README.md`.

## Supported versions

Security fixes apply to the current development state of the project. There is no separate long-term-support branch yet.

## Reporting

Once this project is hosted in a public repository, use that host's private vulnerability-reporting mechanism when available. Do not include secrets, personal data, or exploit payloads against systems you do not own in reports.

Because powerful local tools and the lack of application login are intentional and documented, reports should focus on unintended behavior: secret leakage, remote exposure beyond the configured bind address, dependency/supply-chain problems, unsafe packaging, or bypasses of the tool-use-ready model filter.
