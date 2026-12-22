"""The domain: Aura devices, colours, looks, effects and the write rules. Pure Python, no I/O.

- `colors`: RGB colours, hex strings, HSV, the SDK's 0x00BBGGRR value, a colour readable on black
- `devices`: the device types of the Aura SDK (the allow-list), `AuraDevice`, stable ids, targets
- `look`: what a device should show (`Look`: on, hue, saturation, brightness, effect, speed) and its changes
- `effects`: the software effects (static, breathing, colour cycle, rainbow) as frames of colours
- `gate`: which SDK calls may ever be made, with which values, and how often
- `availability`: whether the SDK and Armoury Crate's LightingService are there (read without touching the lights)
- `errors`: the exceptions
"""
