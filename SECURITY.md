# Security

## Reporting a vulnerability

If you find a security hole — in a plugin in this registry, in the tools or workflows here, or in how fpv-race-pits
installs and runs plugins — please report it privately: use GitHub's **Report a vulnerability** button on this
repository's **Security** tab (private vulnerability reporting). Please don't open a public issue for it.

Say what you found, how to reproduce it, and what it lets someone do. We'll answer within a few days, keep you
posted, and credit you when it's fixed (if you like).

## A plugin that does something it shouldn't

If a plugin is misleading or harmful but it isn't a hidden hole (it sends data it doesn't mention, reaches
websites it doesn't list, breaks race control), use the **Report a harmful plugin** issue form. Maintainers take
harmful plugins out of the registry (`removed.json`), and the app warns clubs that have one installed.

## How plugins are kept safe

See [docs/security.md](docs/security.md): process isolation, permissions, the network allow-list, sandboxed pages,
content-only plugins, review, signed packages, and how CI keeps pull requests away from the signing key.
