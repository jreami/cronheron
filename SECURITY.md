# Security policy

## Reporting

Please report vulnerabilities privately through the repository's **Security** tab
("Report a vulnerability"), not in a public issue.

## Scope

- `cronheron ui` is a local tool that binds to loopback only. Bypasses of its Host, Origin
  or proxy checks, and any way to make it run commands or read other files, are in scope.
- `cronheron run` executes commands by design and is not a sandbox.

Only the latest release receives fixes.
