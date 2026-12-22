"""`asus-aura`: the command line. A second composition root: the same domain and session as the plugin, wired to the
Aura SDK through COM (or the simulator with --simulator / ASUS_AURA_SIMULATOR, or a dry run with --dry-run).

    asus-aura doctor [--json]                 reads only: the SDK, LightingService, the binding; creates nothing
    asus-aura list [--hold S] [--json]        take control, list the devices, hand control back
    asus-aura set COLOR [--brightness N] [--target ID] [--hold S] [--no-release] [--json]
    asus-aura off [--target ID] [--hold S] [--no-release]
    asus-aura effect NAME [--color C] [--brightness N] [--speed S] [--seconds S] [--target ID] [--json]
    asus-aura release                         take control and hand it straight back (Armoury Crate's lighting)
    asus-aura --dry-run ...                   print the SDK calls a command would make, make none
    asus-aura --simulator ...                 simulated devices (ASUS_AURA_SIMULATOR=multi: more of them)
    asus-aura --version

Every command but `doctor` takes control from Armoury Crate (the SDK lists and writes only for the program in
control) and hands it back when it ends: after `--hold` seconds (Ctrl+C ends the wait early), at once without it.
`--no-release` ends without calling ReleaseControl: it drops the SDK object and ends COM on the SDK thread, as a
program does that never hands back (ASUS documents that the SDK then releases control when the program shuts down
properly), for the hardware session's test of exactly that.

Exit codes: 0 done, 1 unexpected error, 2 usage, 3 the SDK is not available (not installed, LightingService not
running), 4 control or a write failed, 5 not supported here (not Windows), 6 invalid value, 7 no such device,
130 interrupted (Ctrl+C; whatever was taken is handed back first).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from typing import Any, TextIO

from ..._version import VERSION
from ...application.ports import AuraSdk
from ...application.session import AuraSession
from ...application.use_cases import summaries
from ...domain.availability import Availability
from ...domain.colors import BLACK, WHITE, hsv, parse_hex
from ...domain.devices import ALL, AuraDevice
from ...domain.errors import (
    AuraError,
    ControlFailed,
    DeviceNotFound,
    InvalidValue,
    NotSupported,
    SdkUnavailable,
)
from ...domain.look import EFFECTS, Effect, Look, Speed, preset

PROG = "asus-aura"
EXIT_ERROR, EXIT_USAGE, EXIT_UNAVAILABLE, EXIT_CONTROL, EXIT_NOT_SUPPORTED, EXIT_INVALID, EXIT_NO_DEVICE = range(1, 8)
EXIT_INTERRUPTED = 130


def exit_code(error: AuraError) -> int:
    if isinstance(error, NotSupported):
        return EXIT_NOT_SUPPORTED
    if isinstance(error, SdkUnavailable):
        return EXIT_UNAVAILABLE
    if isinstance(error, ControlFailed):
        return EXIT_CONTROL
    if isinstance(error, InvalidValue):
        return EXIT_INVALID
    if isinstance(error, DeviceNotFound):
        return EXIT_NO_DEVICE
    return EXIT_ERROR


# --- parsing values ---------------------------------------------------------------------------------------


def parse_brightness(text: str) -> int:
    t = str(text).strip().removesuffix("%")
    if not t.isdigit() or not 0 <= int(t) <= 100:
        raise InvalidValue(f"{text!r}: a brightness 0..100")
    return int(t)


def parse_effect(text: str) -> Effect:
    t = str(text).strip().lower().replace(" ", "").replace("color", "").replace("colour", "") or "cycle"
    for effect in EFFECTS:
        if effect.value == t:
            return effect
    raise InvalidValue(f"{text!r}: one of {', '.join(e.value for e in EFFECTS)}")


def parse_speed(text: str) -> Speed:
    try:
        return Speed(str(text).strip().lower())
    except ValueError:
        raise InvalidValue(f"{text!r}: slow, normal or fast") from None


def parse_seconds(text: str) -> float:
    try:
        seconds = float(text)
    except ValueError:
        raise InvalidValue(f"{text!r}: a number of seconds") from None
    if not 0 <= seconds <= 3600:
        raise InvalidValue(f"{text!r}: 0..3600 seconds")
    return seconds


# --- formatting -------------------------------------------------------------------------------------------


def availability_json(a: Availability) -> dict[str, Any]:
    return {
        "supported": a.supported,
        "registered": a.registered,
        "sdk_path": a.sdk_path,
        "sdk_version": a.sdk_version,
        "service": a.service.value,
        "ok": a.ok,
        "reason": a.reason,
    }


def devices_json(devices: Sequence[AuraDevice]) -> list[dict[str, Any]]:
    return [
        {"id": s.id, "name": d.name, "kind": d.kind, "type": f"0x{d.type:08x}", "lights": d.lights, "label": s.label}
        for d, s in zip(devices, summaries(devices), strict=True)
    ]


# --- commands ---------------------------------------------------------------------------------------------


class Context:
    """What a command needs: the session, the output, and how to wait (replaced by the tests)."""

    def __init__(self, session: AuraSession, out: TextIO, sleep: Callable[[float], None], dry_run: bool):
        self.session = session
        self.out = out
        self.sleep = sleep
        self.dry_run = dry_run

    def say(self, text: str) -> None:
        print(text, file=self.out)

    def hold(self, seconds: float) -> None:
        """Keep control for `seconds` (Ctrl+C ends the wait early)."""
        if seconds <= 0 or self.dry_run:
            if self.dry_run and seconds > 0:
                self.say(f"dry run: would keep control for {seconds:g} s")
            return
        self.say(f"holding control for {seconds:g} s (Ctrl+C to end now)")
        try:
            self.sleep(seconds)
        except KeyboardInterrupt:
            self.say("ended early")


def cmd_doctor(ctx: Context, args: argparse.Namespace, report: Callable[[Availability], dict]) -> int:
    a = ctx.session.availability()
    binding = report(a)
    ok = a.ok and binding["loaded"] and binding["matches"] is not False
    if args.json:
        ctx.say(json.dumps({"availability": availability_json(a), "binding": binding, "ok": ok}, indent=2))
    else:
        rows = [
            ("platform", "Windows" if a.supported else "not Windows (the Aura SDK exists only on Windows)"),
            ("Aura SDK", f"registered: {a.sdk_path} {a.sdk_version}".rstrip() if a.registered else "not registered"),
            ("service", f"LightingService {a.service.value}"),
            ("binding", "loads" if binding["loaded"] else binding["error"] or "missing"),
        ]
        if binding["matches"] is not None:
            rows.append(
                ("layout", "matches the installed SDK" if binding["matches"] else "; ".join(binding["problems"]))
            )
        elif binding["loaded"] and binding["error"]:
            rows.append(("layout", binding["error"]))
        ctx.say("\n".join(f"{k:<9} {v}" for k, v in rows))
        ctx.say("ready (nothing was created or changed)" if ok else f"not ready: {a.reason or binding['error']}")
    if not a.supported:
        return EXIT_NOT_SUPPORTED
    if not a.ok:
        return EXIT_UNAVAILABLE
    return 0 if ok else EXIT_ERROR


def _check(ctx: Context) -> None:
    a = ctx.session.availability()
    if ctx.dry_run:
        ctx.say(f"dry run: the real Aura SDK here: {a.reason or 'ready'}")
        return
    if not a.supported:
        raise NotSupported(a.reason)
    if not a.ok:
        raise SdkUnavailable(a.reason)


def cmd_list(ctx: Context, args: argparse.Namespace) -> int:
    _check(ctx)
    devices = ctx.session.devices()
    if args.json:
        ctx.say(json.dumps(devices_json(devices), indent=2))
    else:
        for d, s in zip(devices, summaries(devices), strict=True):
            ctx.say(f"{d.id}  {s.name}")
        if not devices:
            ctx.say("the SDK listed no device of an allowed type")
    ctx.hold(args.hold)
    return 0


def _show(ctx: Context, args: argparse.Namespace, look: Look) -> int:
    _check(ctx)
    shown = ctx.session.show(look, args.target)
    if args.json:
        ctx.say(json.dumps({"devices": devices_json(shown), "look": _look_json(look)}, indent=2))
    else:
        what = f"{_shown(look)} ({look.color.hex} at {look.brightness} %)" if look.on else "off"
        ctx.say(f"{what}: {', '.join(d.name for d in shown)}")
    ctx.hold(args.hold)
    return 0


def _shown(look: Look) -> str:
    """The colour the LEDs show (a static look): the colour at its brightness."""
    return hsv(look.hue, look.saturation, look.brightness).hex if look.on else BLACK.hex


def _look_json(look: Look) -> dict[str, Any]:
    return {"on": look.on, "shown": _shown(look), "color": look.color.hex, "brightness": look.brightness,
            "effect": look.effect.value, "speed": look.speed.value}  # fmt: skip


def cmd_set(ctx: Context, args: argparse.Namespace) -> int:
    return _show(ctx, args, preset(parse_hex(args.color), brightness=parse_brightness(args.brightness)))


def cmd_off(ctx: Context, args: argparse.Namespace) -> int:
    return _show(ctx, args, Look(on=False))


def cmd_effect(ctx: Context, args: argparse.Namespace) -> int:
    effect, speed = parse_effect(args.name), parse_speed(args.speed)
    look = preset(parse_hex(args.color), effect, parse_brightness(args.brightness), speed)
    seconds = parse_seconds(args.seconds)
    _check(ctx)
    if ctx.dry_run:
        shown = ctx.session.show(look, args.target)
        ctx.say(
            f"dry run: would draw {effect.value} on {len(shown)} device(s) for {seconds:g} s, one frame every 60 ms"
        )
        return 0
    cpu = time.process_time()
    stats = ctx.session.run_effect(look, seconds, args.target)
    cpu_share = (time.process_time() - cpu) / stats.seconds * 100 if stats.seconds else 0.0
    result = {
        "effect": effect.value,
        "frames": stats.frames,
        "seconds": round(stats.seconds, 2),
        "fps": round(stats.fps, 1),
        "write_ms_average": round(stats.average_ms, 2),
        "write_ms_longest": round(stats.longest_ms, 2),
        "cpu_percent": round(cpu_share, 1),
    }
    if args.json:
        ctx.say(json.dumps(result, indent=2))
    else:
        ctx.say(
            f"{effect.value}: {stats.frames} frames in {stats.seconds:.1f} s ({stats.fps:.1f} fps), writes "
            f"{stats.average_ms:.1f} ms on average, {stats.longest_ms:.1f} ms at most, CPU {cpu_share:.1f} %"
        )
    return 0


def cmd_release(ctx: Context, args: argparse.Namespace) -> int:
    _check(ctx)
    ctx.session.acquire()  # SwitchMode, then ReleaseControl below: Armoury Crate's lighting comes back
    ctx.say("took control and handed it back to Armoury Crate")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Control the lighting of ASUS Aura devices through ASUS's Aura SDK (Windows, Armoury Crate "
        "installed). Unofficial; not affiliated with ASUS.",
        epilog="exit codes: 0 done, 2 usage, 3 SDK not available, 4 control or a write failed, 5 not supported here, "
        "6 invalid value, 7 no such device, 130 interrupted",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {VERSION}")
    parser.add_argument(
        "--simulator",
        action="store_true",
        help="simulated devices instead of the real SDK (ASUS_AURA_SIMULATOR=multi for more devices)",  # fmt: skip
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the SDK calls a command would make, through the write gate, "
        "and make none (the real availability is read)",  # fmt: skip
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, target: bool = True, hold: bool = True) -> None:
        if target:
            p.add_argument("--target", default=ALL, help="a device id from `list` (default: every device)")
        if hold:
            p.add_argument("--hold", type=float, default=0.0, help="keep control this many seconds before releasing")
            p.add_argument("--no-release", action="store_true", help="end without calling ReleaseControl")
        p.add_argument("--json", action="store_true", help="machine-readable output")

    p = sub.add_parser("doctor", help="reads only: is the Aura SDK there, is LightingService running, does the binding "
                       "match (creates nothing)")  # fmt: skip
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.set_defaults(run="doctor")

    p = sub.add_parser("list", help="take control, list the devices, hand control back")
    common(p, target=False)
    p.set_defaults(run="list")

    p = sub.add_parser("set", help="show one colour (#rrggbb) at a brightness")
    p.add_argument("color", help="#rrggbb")
    p.add_argument("--brightness", default="100", help="0..100 (default 100)")
    common(p)
    p.set_defaults(run="set")

    p = sub.add_parser("off", help="all LEDs black (while control is held)")
    common(p)
    p.set_defaults(run="off")

    p = sub.add_parser("effect", help="run a software effect and measure the writes and the CPU use")
    p.add_argument("name", help=", ".join(e.value for e in EFFECTS))
    p.add_argument("--color", default=WHITE.hex, help="#rrggbb (default white)")
    p.add_argument("--brightness", default="100", help="0..100 (default 100)")
    p.add_argument("--speed", default="normal", help="slow, normal or fast")
    p.add_argument("--seconds", default="10", help="how long (default 10)")
    common(p, hold=False)
    p.add_argument("--no-release", action="store_true", help="end without calling ReleaseControl")
    p.set_defaults(run="effect")

    p = sub.add_parser("release", help="take control and hand it straight back (brings back Armoury Crate's lighting)")
    p.set_defaults(run="release", no_release=False)
    return parser


COMMANDS: dict[str, Callable[[Context, argparse.Namespace], int]] = {
    "list": cmd_list,
    "set": cmd_set,
    "off": cmd_off,
    "effect": cmd_effect,
    "release": cmd_release,
}


def _error(err: TextIO, message: str, code: int) -> int:
    print(f"{PROG}: {message}", file=err)
    return code


def choose_sdk(args: argparse.Namespace, out: TextIO, environ: dict[str, str]) -> AuraSdk:
    """The SDK a command runs on: the dry run, the simulator, or the system's (SimulatorSetting on a typo)."""
    from ...library import SIMULATOR_ENV, default_sdk

    if args.dry_run:
        from ..aura import system_probe
        from ..aura.dry_run import DryRunSdk

        return DryRunSdk(system_probe(), out)
    if args.simulator and environ.get(SIMULATOR_ENV, "").strip().lower() != "multi":
        environ[SIMULATOR_ENV] = "1"  # fully simulated, whatever was exported
    return default_sdk(environ)


def main(
    argv: Sequence[str] | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
    sdk: AuraSdk | None = None,
    sleep: Callable[[float], None] = time.sleep,
    report: Callable[[Availability], dict] | None = None,
) -> int:
    """Run the command line; returns the exit code (see the module docstring)."""
    out, err = out or sys.stdout, err or sys.stderr
    args = build_parser().parse_args(argv)
    if sdk is None:
        from ...library import SimulatorSetting

        try:
            sdk = choose_sdk(args, out, dict(os.environ))
        except SimulatorSetting as e:
            return _error(err, str(e), EXIT_USAGE)
    session = AuraSession(sdk)
    ctx = Context(session, out, sleep, args.dry_run)
    try:
        if args.run == "doctor":
            if report is None:
                from ..aura import binding_report

                report = binding_report
            return cmd_doctor(ctx, args, report)
        return COMMANDS[args.run](ctx, args)
    except AuraError as e:
        prefix = {EXIT_NOT_SUPPORTED: "not supported: ", EXIT_INVALID: "invalid value: "}.get(exit_code(e), "")
        return _error(err, f"{prefix}{e}", exit_code(e))
    except KeyboardInterrupt:
        return _error(err, "interrupted (control is handed back)", EXIT_INTERRUPTED)
    finally:
        if getattr(args, "no_release", False):
            try:
                session.abandon()  # drop the SDK object, end COM: what ASUS's service does then is the question
            except AuraError as e:
                print(f"{PROG}: dropping the SDK: {e}", file=err)
            if not args.dry_run:
                print("ended without ReleaseControl (the SDK object was dropped)", file=out)
        else:
            try:
                session.release()
            except AuraError as e:
                print(f"{PROG}: releasing: {e}", file=err)


def run() -> None:
    """Console entry point."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
