# Repository Guidance

- Treat physical motion, remote service changes, firewall changes, and printer configuration changes as approval-gated.
- Keep `PHYSICAL_EXECUTION_ENABLED=false` by default.
- Never place credentials, API keys, SSH passwords, tokens, or private endpoints in committed files.
- The model may produce only `DrawingSpec`; never accept model-provided Python, shell, SVG script, or raw G-code.
- Keep geometry, G-code, safety, execution supervision, and vision metrics deterministic.
- Do not modify `printer.cfg` automatically. Generate proposed fragments and instructions only.
- Preserve existing ATOL and Orange Pi installations and always back up before apply-mode deployment.
- Run `python -m pytest` and `python -m app.demo --self-test` before release claims.
- Report hardware-dependent features as untested until they are exercised on the physical system.

