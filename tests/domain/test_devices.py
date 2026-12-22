from asus_aura.domain.devices import (
    ALL,
    DEVICE_TYPES,
    AuraDevice,
    RawDevice,
    describe,
    identify,
    labels,
    resolve,
    slug,
    type_allowed,
)


def test_the_allow_list_is_the_documented_types():
    assert len(DEVICE_TYPES) == 19 and type_allowed(0x00010000) and type_allowed(0x000D1000)
    assert not type_allowed(0) and not type_allowed(0x00F00000)


def test_identify_numbers_same_names_and_leaves_unknown_types_out():
    raws = [
        RawDevice("AURA Mainboard", 0x00010000, 8),
        RawDevice("AURA DRAM", 0x00070000, 8),
        RawDevice("Future", 0x00F00000, 4),
        RawDevice("AURA DRAM", 0x00070000, 8),
        RawDevice("", 0x00020000, -1, 3, 2),
    ]
    kept, skipped = identify(raws)
    assert [d.id for d in kept] == [
        "00010000-aura-mainboard-1",
        "00070000-aura-dram-1",
        "00070000-aura-dram-2",
        "00020000-device-1",
    ]
    assert [d.index for d in kept] == [0, 1, 3, 4] and kept[3].lights == 0 and (kept[3].width, kept[3].height) == (3, 2)
    assert skipped == [raws[2]]


def test_resolve_labels_and_describe():
    board = AuraDevice("b", 0, "AURA Mainboard", 0x00010000, 8)
    dram1 = AuraDevice("d1", 1, "AURA DRAM", 0x00070000, 1)
    dram2 = AuraDevice("d2", 2, "AURA DRAM", 0x00070000, 8)
    odd = AuraDevice("x", 3, "X", 0x00F00000, 1)
    devices = [board, dram1, dram2]
    assert resolve(devices, ALL) == devices and resolve(devices, "d2") == [dram2] and resolve(devices, "no") == []
    assert labels(devices) == {"b": "MAINBOARD", "d1": "DRAM 1", "d2": "DRAM 2"}
    assert describe(board) == "AURA Mainboard (Motherboard, 8 LEDs)" and describe(dram1) == "AURA DRAM (DRAM, 1 LED)"
    assert (odd.kind, odd.short) == ("Unknown", "DEVICE")
    assert slug("  !!  ") == "device" and slug("AURA Addressable Strip") == "aura-addressable-strip"
