# Security policy

## Reporting a vulnerability

Please report security problems privately. Do not open a public issue.

- Use GitHub's **Report a vulnerability** button on this repository's Security tab, or
- e-mail **policies@sprouts.fyi** with "Security" in the subject.

Include what you found, how to reproduce it and which version you used. We aim to reply within 5 business days and will keep you updated until it is fixed. Please give us a reasonable time to fix the problem before you share it publicly.

## Keys and secrets

This repository never contains real API keys. Keys belong in a local `.env` file, which `.gitignore` excludes, or in a platform secret store. Every push is scanned for secrets by the `secret-scan` workflow, and GitHub push protection blocks known key formats.

If you think a key was exposed, tell us at once so we can revoke it.

Sprouts, a growth marketing and AI lab based in Toronto, Ontario, Canada.
