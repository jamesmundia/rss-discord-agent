# Security Policy

## Supported versions

This project is early-stage. Security fixes are applied to the latest `main` branch.

## Reporting a vulnerability

Please do not open public issues for sensitive findings.

Report privately to the maintainer with:

- Affected component(s)
- Steps to reproduce
- Potential impact
- Suggested remediation (if known)

If the issue includes credentials exposure risk, rotate affected secrets immediately:

- Discord webhook URLs
- Discord bot tokens
- Feedback shared secret
- Any AWS credentials

## Security best practices for users

- Store secrets in AWS-managed parameter/secrets systems or deployment-time parameters.
- Restrict Discord commands to a private control channel.
- Use least-privilege IAM policies.
- Do not commit `samconfig.toml`, `.env`, or generated build artifacts.
