# Security Policy

## Supported versions

Security fixes are applied to the latest release on the `main` branch.

## Reporting a vulnerability

Please do not open a public issue for a suspected vulnerability. Use GitHub's **Report a vulnerability** option under the repository's Security tab. Include the affected endpoint, reproduction steps, impact, and any proposed remediation.

## Operational security notes

- Never commit `.env`, Exa keys, ScaleKit client secrets, or bearer tokens.
- Keep `ALLOW_INSECURE_DEV=false` on every network-accessible deployment.
- Register the exact public `/exa` URL as the ScaleKit audience.
- Use a narrow scope such as `exa:read` and rotate credentials regularly.
- Restrict `ALLOWED_HOSTS` and `CORS_ORIGINS` to real production hosts.
- Store production credentials in the deployment platform's secret manager.
