# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.3.x   | :white_check_mark: |
| < 1.3   | :x:                |

## Reporting a Vulnerability

CarbonLab takes security, tenant isolation, and cryptographic auditability seriously. If you discover a vulnerability, especially concerning:
- Cross-tenant data leaks or IDOR on calculation receipts
- Factor tampering or integrity bypasses
- Prompt injection bypasses against the contract verifier
- Sensitive telemetry PII leaks

Please **DO NOT** open a public GitHub issue. Instead, report it privately to `security@carbonlab.internal` or via GitHub Private Vulnerability Reporting.

We will acknowledge receipt within 24 hours and provide an update on remediation within 72 hours.
