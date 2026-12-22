# Security policy

Please report a security problem privately through
[GitHub's private vulnerability reporting](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/security/advisories/new)
instead of a public issue. Expect a first answer within a week.

The plugin runs locally on Windows and opens no network ports (it connects only to MiraBox Stream Dock's local
WebSocket). It drives the lighting only through ASUS's Aura SDK, the local COM server that Armoury Crate installs,
with the documented calls AGENTS.md lists, and otherwise only reads whether that SDK and its service are there. It
never talks to the lighting controllers directly (no USB, HID or SMBus access), never stops, restarts or reconfigures
Armoury Crate or its services, installs nothing, and saves nothing to the controllers: handing control back, or a
reboot, brings the Armoury Crate profile back. Release builds are made by GitHub Actions from tagged commits; each
release lists the SHA-256 of its files and carries build provenance attestations.
