# core/ai/spell_tracker.py

import json
import re
from pathlib import Path
from datetime import datetime

SPELL_SLOTS_FILE = Path("models/spell_slots.json")
SUBCLASS_FILE    = Path("models/subclass_config.json")

# ── Spell Database ─────────────────────────────────────────
SPELL_DB = {
    # Cantrips (level 0)
    "fire bolt":        {"level": 0, "school": "Evocation",    "damage": "1d10", "type": "Fire",        "concentration": False, "description": "Hurl a mote of fire at a creature."},
    "mage hand":        {"level": 0, "school": "Conjuration",  "damage": None,   "type": None,          "concentration": False, "description": "A spectral hand appears to manipulate objects."},
    "prestidigitation": {"level": 0, "school": "Transmutation","damage": None,   "type": None,          "concentration": False, "description": "Minor magical tricks."},
    "minor illusion":   {"level": 0, "school": "Illusion",     "damage": None,   "type": None,          "concentration": False, "description": "Create a sound or image of an object."},
    "eldritch blast":   {"level": 0, "school": "Evocation",    "damage": "1d10", "type": "Force",       "concentration": False, "description": "A beam of crackling energy streaks toward a creature."},
    "sacred flame":     {"level": 0, "school": "Evocation",    "damage": "1d8",  "type": "Radiant",     "concentration": False, "description": "Flame-like radiance descends on a creature."},
    "toll the dead":    {"level": 0, "school": "Necromancy",   "damage": "1d8",  "type": "Necrotic",    "concentration": False, "description": "A dolorous bell tolls around a creature."},
    "vicious mockery":  {"level": 0, "school": "Enchantment",  "damage": "1d4",  "type": "Psychic",     "concentration": False, "description": "Unleash a string of insults laced with magic."},
    "shillelagh":       {"level": 0, "school": "Transmutation","damage": "1d8",  "type": "Bludgeoning", "concentration": False, "description": "Imbue a club with nature's power."},
    "guidance":         {"level": 0, "school": "Divination",   "damage": None,   "type": None,          "concentration": True,  "description": "Touch a creature to grant +1d4 to one ability check."},
    "resistance":       {"level": 0, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": True,  "description": "Touch a creature to grant +1d4 to one saving throw."},
    "thunderclap":      {"level": 0, "school": "Evocation",    "damage": "1d6",  "type": "Thunder",     "concentration": False, "description": "Create a burst of thunderous sound."},
    "chill touch":      {"level": 0, "school": "Necromancy",   "damage": "1d8",  "type": "Necrotic",    "concentration": False, "description": "A ghostly skeletal hand reaches out."},
    "ray of frost":     {"level": 0, "school": "Evocation",    "damage": "1d8",  "type": "Cold",        "concentration": False, "description": "A frigid beam of blue-white light streaks toward a creature."},
    "poison spray":     {"level": 0, "school": "Conjuration",  "damage": "1d12", "type": "Poison",      "concentration": False, "description": "A puff of noxious gas erupts from your hand."},
    "true strike":      {"level": 0, "school": "Divination",   "damage": None,   "type": None,          "concentration": True,  "description": "Gain advantage on your next attack roll."},
    "dancing lights":   {"level": 0, "school": "Evocation",    "damage": None,   "type": None,          "concentration": True,  "description": "Create up to four torch-like lights."},
    "light":            {"level": 0, "school": "Evocation",    "damage": None,   "type": None,          "concentration": False, "description": "Imbue an object with light."},
    "message":          {"level": 0, "school": "Transmutation","damage": None,   "type": None,          "concentration": False, "description": "Whisper a message to a creature at a distance."},

    # Level 1
    "magic missile":    {"level": 1, "school": "Evocation",    "damage": "3d4+3","type": "Force",       "concentration": False, "description": "Three darts of magical force."},
    "shield":           {"level": 1, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "Reaction: +5 AC until start of next turn."},
    "cure wounds":      {"level": 1, "school": "Evocation",    "damage": "1d8",  "type": "Healing",     "concentration": False, "description": "Restore hit points to a creature you touch."},
    "burning hands":    {"level": 1, "school": "Evocation",    "damage": "3d6",  "type": "Fire",        "concentration": False, "description": "A thin sheet of flames shoots from outstretched fingers."},
    "thunderwave":      {"level": 1, "school": "Evocation",    "damage": "2d8",  "type": "Thunder",     "concentration": False, "description": "A wave of thunderous force sweeps out from you."},
    "charm person":     {"level": 1, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Attempt to charm a humanoid creature."},
    "sleep":            {"level": 1, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": False, "description": "Send creatures into a magical slumber."},
    "detect magic":     {"level": 1, "school": "Divination",   "damage": None,   "type": None,          "concentration": True,  "description": "Sense the presence of magic within 30 feet."},
    "healing word":     {"level": 1, "school": "Evocation",    "damage": "1d4",  "type": "Healing",     "concentration": False, "description": "A creature regains hit points with a bonus action."},
    "hex":              {"level": 1, "school": "Enchantment",  "damage": "1d6",  "type": "Necrotic",    "concentration": True,  "description": "Curse a creature to deal extra necrotic damage."},
    "bless":            {"level": 1, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Bless up to 3 creatures, adding 1d4 to rolls."},
    "inflict wounds":   {"level": 1, "school": "Necromancy",   "damage": "3d10", "type": "Necrotic",    "concentration": False, "description": "Make a melee spell attack for necrotic damage."},
    "false life":       {"level": 1, "school": "Necromancy",   "damage": None,   "type": None,          "concentration": False, "description": "Gain 1d4+4 temporary hit points."},
    "feather fall":     {"level": 1, "school": "Transmutation","damage": None,   "type": None,          "concentration": False, "description": "Slow falling speed for up to 5 creatures."},
    "longstrider":      {"level": 1, "school": "Transmutation","damage": None,   "type": None,          "concentration": False, "description": "Increase a creature's speed by 10 feet."},
    "protection from evil and good": {"level": 1, "school": "Abjuration", "damage": None, "type": None, "concentration": True, "description": "Protect a creature from certain creature types."},
    "sanctuary":        {"level": 1, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "Ward a creature against attack."},
    "guiding bolt":     {"level": 1, "school": "Evocation",    "damage": "4d6",  "type": "Radiant",     "concentration": False, "description": "A flash of light streaks toward a creature."},
    "entangle":         {"level": 1, "school": "Conjuration",  "damage": None,   "type": None,          "concentration": True,  "description": "Grasping weeds and vines sprout from the ground."},
    "faerie fire":      {"level": 1, "school": "Evocation",    "damage": None,   "type": None,          "concentration": True,  "description": "Outline objects in blue, green, or violet light."},
    "absorb elements":  {"level": 1, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "Capture incoming elemental energy."},
    "find familiar":    {"level": 1, "school": "Conjuration",  "damage": None,   "type": None,          "concentration": False, "description": "Summon a spirit that takes an animal form."},
    "identify":         {"level": 1, "school": "Divination",   "damage": None,   "type": None,          "concentration": False, "description": "Identify the properties of a magic item."},
    "mage armor":       {"level": 1, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "AC becomes 13 + Dex modifier."},
    "chromatic orb":    {"level": 1, "school": "Evocation",    "damage": "3d8",  "type": "Variable",    "concentration": False, "description": "Hurl a sphere of energy of a chosen damage type."},
    "witch bolt":       {"level": 1, "school": "Evocation",    "damage": "1d12", "type": "Lightning",   "concentration": True,  "description": "A beam of crackling energy lashes out."},
    "divine favor":     {"level": 1, "school": "Evocation",    "damage": "1d4",  "type": "Radiant",     "concentration": True,  "description": "Your weapon attacks deal extra radiant damage."},
    "heroism":          {"level": 1, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "A creature gains temporary HP each turn."},
    "wrathful smite":   {"level": 1, "school": "Evocation",    "damage": "1d6",  "type": "Psychic",     "concentration": True,  "description": "Your next hit deals extra psychic damage."},

    # Level 2
    "misty step":       {"level": 2, "school": "Conjuration",  "damage": None,   "type": None,          "concentration": False, "description": "Teleport up to 30 feet to an unoccupied space."},
    "scorching ray":    {"level": 2, "school": "Evocation",    "damage": "2d6",  "type": "Fire",        "concentration": False, "description": "Three rays of fire streak toward targets."},
    "invisibility":     {"level": 2, "school": "Illusion",     "damage": None,   "type": None,          "concentration": True,  "description": "A creature becomes invisible until it attacks or casts."},
    "hold person":      {"level": 2, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Paralyze a humanoid creature."},
    "shatter":          {"level": 2, "school": "Evocation",    "damage": "3d8",  "type": "Thunder",     "concentration": False, "description": "A sudden loud ringing noise painfully intense."},
    "spiritual weapon": {"level": 2, "school": "Evocation",    "damage": "1d8",  "type": "Force",       "concentration": False, "description": "Create a floating spectral weapon."},
    "mirror image":     {"level": 2, "school": "Illusion",     "damage": None,   "type": None,          "concentration": False, "description": "Three illusory duplicates appear around you."},
    "suggestion":       {"level": 2, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Suggest a course of action to a creature."},
    "blindness deafness":{"level": 2,"school": "Necromancy",   "damage": None,   "type": None,          "concentration": False, "description": "Blind or deafen a foe."},
    "acid arrow":       {"level": 2, "school": "Evocation",    "damage": "4d4",  "type": "Acid",        "concentration": False, "description": "A shimmering green arrow streaks toward a target."},
    "darkness":         {"level": 2, "school": "Evocation",    "damage": None,   "type": None,          "concentration": True,  "description": "Magical darkness spreads from a point."},
    "darkvision":       {"level": 2, "school": "Transmutation","damage": None,   "type": None,          "concentration": False, "description": "Grant a creature darkvision to 60 feet."},
    "enhance ability":  {"level": 2, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "Grant a creature advantage on ability checks."},
    "enlarge reduce":   {"level": 2, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "Alter a creature's size."},
    "knock":            {"level": 2, "school": "Transmutation","damage": None,   "type": None,          "concentration": False, "description": "Open locks and barred doors."},
    "levitate":         {"level": 2, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "A creature rises vertically up to 20 feet."},
    "pass without trace":{"level": 2,"school": "Abjuration",   "damage": None,   "type": None,          "concentration": True,  "description": "Grant +10 to Stealth and leave no tracks."},
    "silence":          {"level": 2, "school": "Illusion",     "damage": None,   "type": None,          "concentration": True,  "description": "No sound can be created or pass through a 20-foot sphere."},
    "web":              {"level": 2, "school": "Conjuration",  "damage": None,   "type": None,          "concentration": True,  "description": "Conjure a mass of thick sticky webbing."},
    "crown of madness": {"level": 2, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Drive a creature mad, forcing it to attack others."},
    "detect thoughts":  {"level": 2, "school": "Divination",   "damage": None,   "type": None,          "concentration": True,  "description": "Read the thoughts of a creature."},
    "magic weapon":     {"level": 2, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "A nonmagical weapon becomes a magic weapon."},
    "prayer of healing":{"level": 2, "school": "Evocation",    "damage": "2d8",  "type": "Healing",     "concentration": False, "description": "Up to 6 creatures each regain hit points."},
    "branding smite":   {"level": 2, "school": "Evocation",    "damage": "2d6",  "type": "Radiant",     "concentration": True,  "description": "Your next hit deals radiant damage and glows."},

    # Level 3
    "fireball":         {"level": 3, "school": "Evocation",    "damage": "8d6",  "type": "Fire",        "concentration": False, "description": "A bright streak explodes into a 20-foot radius fireball."},
    "lightning bolt":   {"level": 3, "school": "Evocation",    "damage": "8d6",  "type": "Lightning",   "concentration": False, "description": "A stroke of lightning forming a 100-foot line."},
    "fly":              {"level": 3, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "A creature gains a flying speed of 60 feet."},
    "counterspell":     {"level": 3, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "Interrupt a creature in the process of casting."},
    "animate dead":     {"level": 3, "school": "Necromancy",   "damage": None,   "type": None,          "concentration": False, "description": "Create an undead servant from a corpse."},
    "hypnotic pattern": {"level": 3, "school": "Illusion",     "damage": None,   "type": None,          "concentration": True,  "description": "A twisting pattern of colors weaves through the air."},
    "major image":      {"level": 3, "school": "Illusion",     "damage": None,   "type": None,          "concentration": True,  "description": "Create a large illusion of nearly any object."},
    "fear":             {"level": 3, "school": "Illusion",     "damage": None,   "type": None,          "concentration": True,  "description": "Project a phantasmal image of creatures' worst fears."},
    "slow":             {"level": 3, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "Slow up to 6 creatures of your choice."},
    "haste":            {"level": 3, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "A creature's speed doubles and gains additional action."},
    "dispel magic":     {"level": 3, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "End one spell on a creature, object, or area."},
    "mass healing word":{"level": 3, "school": "Evocation",    "damage": "1d4",  "type": "Healing",     "concentration": False, "description": "Up to 6 creatures each regain hit points."},
    "spirit guardians": {"level": 3, "school": "Conjuration",  "damage": "3d8",  "type": "Radiant",     "concentration": True,  "description": "Call forth spirits to protect you."},
    "thunder step":     {"level": 3, "school": "Conjuration",  "damage": "3d10", "type": "Thunder",     "concentration": False, "description": "Teleport with a burst of thunder."},
    "vampiric touch":   {"level": 3, "school": "Necromancy",   "damage": "3d6",  "type": "Necrotic",    "concentration": True,  "description": "Drain life from creatures you touch."},
    "blinding smite":   {"level": 3, "school": "Evocation",    "damage": "3d8",  "type": "Radiant",     "concentration": True,  "description": "Your next hit blinds the target."},
    "crusader's mantle":{"level": 3, "school": "Evocation",    "damage": "1d4",  "type": "Radiant",     "concentration": True,  "description": "Allies within 30 feet deal extra radiant damage."},

    # Level 4
    "banishment":       {"level": 4, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": True,  "description": "Attempt to send one creature to another plane."},
    "dimension door":   {"level": 4, "school": "Conjuration",  "damage": None,   "type": None,          "concentration": False, "description": "Teleport to any location within 500 feet."},
    "polymorph":        {"level": 4, "school": "Transmutation","damage": None,   "type": None,          "concentration": True,  "description": "Transform a creature into a new form."},
    "ice storm":        {"level": 4, "school": "Evocation",    "damage": "2d8",  "type": "Cold",        "concentration": False, "description": "Hail pounds down in a 20-foot radius cylinder."},
    "greater invisibility":{"level":4,"school": "Illusion",    "damage": None,   "type": None,          "concentration": True,  "description": "A creature becomes invisible even when attacking."},
    "confusion":        {"level": 4, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Befuddle creatures, causing them to act randomly."},
    "blight":           {"level": 4, "school": "Necromancy",   "damage": "8d8",  "type": "Necrotic",    "concentration": False, "description": "Drain moisture from a creature."},
    "phantasmal killer":{"level": 4, "school": "Illusion",     "damage": "4d10", "type": "Psychic",     "concentration": True,  "description": "Tap into nightmares to create an illusion."},
    "stoneskin":        {"level": 4, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": True,  "description": "Resistance to nonmagical bludgeoning, piercing, and slashing."},
    "death ward":       {"level": 4, "school": "Abjuration",   "damage": None,   "type": None,          "concentration": False, "description": "Protect against death once."},
    "staggering smite": {"level": 4, "school": "Evocation",    "damage": "4d6",  "type": "Psychic",     "concentration": True,  "description": "Your next hit staggers the target."},

    # Level 5
    "cone of cold":     {"level": 5, "school": "Evocation",    "damage": "8d8",  "type": "Cold",        "concentration": False, "description": "A blast of cold air erupts from your hands."},
    "wall of force":    {"level": 5, "school": "Evocation",    "damage": None,   "type": None,          "concentration": True,  "description": "An invisible wall of force springs into existence."},
    "mass cure wounds": {"level": 5, "school": "Evocation",    "damage": "3d8",  "type": "Healing",     "concentration": False, "description": "Restore hit points to up to 6 creatures."},
    "hold monster":     {"level": 5, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "Paralyze any creature."},
    "seeming":          {"level": 5, "school": "Illusion",     "damage": None,   "type": None,          "concentration": False, "description": "Change the appearance of any number of creatures."},
    "dominate person":  {"level": 5, "school": "Enchantment",  "damage": None,   "type": None,          "concentration": True,  "description": "You dominate a humanoid creature."},
    "teleportation circle":{"level":5,"school": "Conjuration", "damage": None,   "type": None,          "concentration": False, "description": "Create a circle that teleports to a known location."},
    "dawn":             {"level": 5, "school": "Evocation",    "damage": "4d10", "type": "Radiant",     "concentration": True,  "description": "A pillar of sunlight fills a cylinder."},
}

# ── Equipment names that should NEVER be detected as spells ───
EQUIPMENT_SPELL_CONFLICTS = {
    "shield", "light", "darkness", "silence", "web",
    "sleep", "fly", "blur", "haste", "slow", "knock",
    "levitate", "identify", "heroism", "guidance", "resistance",
    "sanctuary", "bless", "blight", "confusion", "fear",
}

# ── Spellcasting class definitions ─────────────────────────
FULL_CASTERS = {
    "wizard", "sorcerer", "cleric", "druid", "bard"
}

HALF_CASTERS = {
    "paladin", "ranger", "artificer"
}

THIRD_CASTERS = {
    "eldritch knight",   # Fighter subclass
    "arcane trickster",  # Rogue subclass
}

NON_CASTERS = {
    "fighter", "rogue", "barbarian", "monk",
    "warrior", "berserker"
}

# Spell slots by caster type and level (1-20)
FULL_CASTER_SLOTS = {
    1:  {1: 2},
    2:  {1: 3},
    3:  {1: 4, 2: 2},
    4:  {1: 4, 2: 3},
    5:  {1: 4, 2: 3, 3: 2},
    6:  {1: 4, 2: 3, 3: 3},
    7:  {1: 4, 2: 3, 3: 3, 4: 1},
    8:  {1: 4, 2: 3, 3: 3, 4: 2},
    9:  {1: 4, 2: 3, 3: 3, 4: 3, 5: 1},
    10: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2},
    11: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1},
    12: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1},
    13: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1},
    14: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1},
    15: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1},
    16: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1},
    17: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1, 9: 1},
    18: {1: 4, 2: 3, 3: 3, 4: 3, 5: 3, 6: 1, 7: 1, 8: 1, 9: 1},
    19: {1: 4, 2: 3, 3: 3, 4: 3, 5: 3, 6: 2, 7: 1, 8: 1, 9: 1},
    20: {1: 4, 2: 3, 3: 3, 4: 3, 5: 3, 6: 2, 7: 2, 8: 1, 9: 1},
}

HALF_CASTER_SLOTS = {
    1:  {},
    2:  {1: 2},
    3:  {1: 3},
    4:  {1: 3},
    5:  {1: 4, 2: 2},
    6:  {1: 4, 2: 2},
    7:  {1: 4, 2: 3},
    8:  {1: 4, 2: 3},
    9:  {1: 4, 2: 3, 3: 2},
    10: {1: 4, 2: 3, 3: 2},
    11: {1: 4, 2: 3, 3: 3},
    12: {1: 4, 2: 3, 3: 3},
    13: {1: 4, 2: 3, 3: 3, 4: 1},
    14: {1: 4, 2: 3, 3: 3, 4: 1},
    15: {1: 4, 2: 3, 3: 3, 4: 2},
    16: {1: 4, 2: 3, 3: 3, 4: 2},
    17: {1: 4, 2: 3, 3: 3, 4: 3, 5: 1},
    18: {1: 4, 2: 3, 3: 3, 4: 3, 5: 1},
    19: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2},
    20: {1: 4, 2: 3, 3: 3, 4: 3, 5: 2},
}

THIRD_CASTER_SLOTS = {
    1:  {}, 2: {}, 3: {1: 2}, 4: {1: 3}, 5: {1: 3},
    6:  {1: 3}, 7: {1: 4, 2: 2}, 8: {1: 4, 2: 2},
    9:  {1: 4, 2: 2}, 10: {1: 4, 2: 3},
    11: {1: 4, 2: 3}, 12: {1: 4, 2: 3},
    13: {1: 4, 2: 3, 3: 2}, 14: {1: 4, 2: 3, 3: 2},
    15: {1: 4, 2: 3, 3: 2}, 16: {1: 4, 2: 3, 3: 3},
    17: {1: 4, 2: 3, 3: 3}, 18: {1: 4, 2: 3, 3: 3},
    19: {1: 4, 2: 3, 3: 3, 4: 1},
    20: {1: 4, 2: 3, 3: 3, 4: 1},
}


def _load_subclass_config() -> dict:
    if not SUBCLASS_FILE.exists():
        return {}
    try:
        return json.loads(SUBCLASS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_subclass_config(config: dict):
    SUBCLASS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SUBCLASS_FILE.write_text(json.dumps(config, indent=2), encoding="utf-8")


def get_subclass(character_name: str) -> str | None:
    """Returns the stored subclass for a character."""
    config = _load_subclass_config()
    return config.get(character_name.lower())


def set_subclass(character_name: str, subclass: str):
    """Stores the subclass for a character."""
    config = _load_subclass_config()
    config[character_name.lower()] = subclass.lower().strip()
    _save_subclass_config(config)
    print(f"[spells] Subclass set for '{character_name}': {subclass}")


def get_caster_type(class_name: str, subclass: str | None) -> str:
    """
    Returns 'full', 'half', 'third', or 'none'.
    Checks subclass first for martial classes.
    """
    class_lower    = (class_name or "").lower().strip()
    subclass_lower = (subclass or "").lower().strip()

    # Check subclass first
    if subclass_lower in THIRD_CASTERS:
        return "third"

    if class_lower in FULL_CASTERS:
        return "full"
    if class_lower in HALF_CASTERS:
        return "half"
    if class_lower in NON_CASTERS:
        return "none"

    # Unknown class — check subclass keywords
    if any(kw in subclass_lower for kw in ["arcane", "eldritch", "magic", "spell"]):
        return "third"

    return "none"


def get_spell_slots_for_character(character_name: str,
                                   class_name: str,
                                   level: int) -> dict:
    """
    Returns {spell_level: max_slots} for a character.
    Accounts for class and subclass correctly.
    """
    subclass    = get_subclass(character_name)
    caster_type = get_caster_type(class_name, subclass)

    level = max(1, min(level, 20))

    if caster_type == "full":
        return FULL_CASTER_SLOTS.get(level, {})
    elif caster_type == "half":
        return HALF_CASTER_SLOTS.get(level, {})
    elif caster_type == "third":
        return THIRD_CASTER_SLOTS.get(level, {})
    else:
        return {}  # Non-caster: no slots


def _load_slots_state() -> dict:
    if not SPELL_SLOTS_FILE.exists():
        return {}
    try:
        return json.loads(SPELL_SLOTS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_slots_state(state: dict):
    SPELL_SLOTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    SPELL_SLOTS_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def get_character_spell_state(character_name: str,
                               class_name: str,
                               level: int) -> dict:
    """Returns the full spell state for a character."""
    state = _load_slots_state()
    key   = character_name.lower()

    max_slots = get_spell_slots_for_character(character_name, class_name, level)

    if key not in state:
        state[key] = {
            "slots": {str(sl): {"max": mx, "used": 0}
                      for sl, mx in max_slots.items()},
            "known_spells": [],
            "concentration": None,
            "class":   class_name,
            "level":   level,
            "subclass": get_subclass(character_name) or ""
        }
        _save_slots_state(state)
    else:
        # Update slots if level or subclass changed
        current_slots = state[key].get("slots", {})
        updated_slots = {str(sl): {"max": mx, "used": 0}
                         for sl, mx in max_slots.items()}
        # Preserve used counts
        for sl, data in updated_slots.items():
            if sl in current_slots:
                data["used"] = current_slots[sl].get("used", 0)
        state[key]["slots"] = updated_slots
        _save_slots_state(state)

    return state[key]


def use_spell_slot(character_name: str, spell_level: int) -> bool:
    """Uses one spell slot. Returns False if none available."""
    state    = _load_slots_state()
    key      = character_name.lower()
    slot_key = str(spell_level)
    if key not in state:
        return False
    slots = state[key]["slots"]
    if slot_key not in slots:
        return False
    slot = slots[slot_key]
    if slot["used"] >= slot["max"]:
        return False
    slot["used"] += 1
    _save_slots_state(state)
    return True


def restore_slot(character_name: str, spell_level: int) -> bool:
    """Restores one spell slot."""
    state    = _load_slots_state()
    key      = character_name.lower()
    slot_key = str(spell_level)
    if key not in state:
        return False
    slot = state[key]["slots"].get(slot_key)
    if not slot or slot["used"] == 0:
        return False
    slot["used"] -= 1
    _save_slots_state(state)
    return True


def long_rest(character_name: str):
    """Restores all spell slots on a long rest."""
    state = _load_slots_state()
    key   = character_name.lower()
    if key not in state:
        return
    for slot in state[key]["slots"].values():
        slot["used"] = 0
    state[key]["concentration"] = None
    _save_slots_state(state)
    print(f"[spells] Long rest: all slots restored for '{character_name}'.")


def add_known_spell(character_name: str, spell_name: str) -> bool:
    """Adds a spell to the character's known spell list."""
    state = _load_slots_state()
    key   = character_name.lower()
    if key not in state:
        return False
    spell_name = spell_name.strip().lower()
    if spell_name not in state[key]["known_spells"]:
        state[key]["known_spells"].append(spell_name)
        _save_slots_state(state)
        return True
    return False


def remove_known_spell(character_name: str, spell_name: str):
    """Removes a spell from the character's known spell list."""
    state = _load_slots_state()
    key   = character_name.lower()
    if key not in state:
        return
    state[key]["known_spells"] = [
        s for s in state[key]["known_spells"]
        if s != spell_name.lower()
    ]
    _save_slots_state(state)


def set_concentration(character_name: str, spell_name: str | None):
    """Sets or clears the concentration spell."""
    state = _load_slots_state()
    key   = character_name.lower()
    if key not in state:
        return
    state[key]["concentration"] = spell_name
    _save_slots_state(state)


def get_spell_info(spell_name: str) -> dict | None:
    """Looks up a spell in the built-in database."""
    return SPELL_DB.get(spell_name.lower().strip())


def _is_likely_spell_in_context(spell_name: str, text: str) -> bool:
    """
    Returns True if the spell name appears in a casting context
    rather than as an item reference.
    """
    spell_lower = spell_name.lower()
    text_lower  = text.lower()

    # Find all occurrences
    idx = text_lower.find(spell_lower)
    if idx == -1:
        return False

    # Check surrounding context (50 chars before and after)
    start   = max(0, idx - 50)
    end     = min(len(text_lower), idx + len(spell_lower) + 50)
    context = text_lower[start:end]

    # Casting context words
    casting_context = [
        "cast", "casting", "spell", "magic", "incantation",
        "invoke", "conjure", "summon", "channel", "use my",
        "activate", "prepare", "concentration"
    ]

    # Equipment context words — if these appear, it's NOT a spell
    item_context = [
        "pick up", "equip", "wearing", "carry", "hold",
        "put on", "drop", "item", "armor", "weapon", "gear",
        "inventory", "buy", "sell", "found a", "grab"
    ]

    has_casting = any(w in context for w in casting_context)
    has_item    = any(w in context for w in item_context)

    # For conflicting names, require casting context
    if spell_lower in EQUIPMENT_SPELL_CONFLICTS:
        return has_casting and not has_item

    return not has_item


def detect_spells_from_sheet(character_name: str) -> list[str]:
    """
    Detects known spells from the character's parsed sheet.
    Correctly handles non-spellcasting classes.
    """
    name = character_name.lower().replace(" ", "_")
    path = Path(f"data/parsed/character_{name}.json")
    if not path.exists():
        return []

    sheet      = json.loads(path.read_text(encoding="utf-8"))
    class_name = (sheet.get("class") or "").lower()
    level      = sheet.get("level", 1) or 1
    subclass   = get_subclass(character_name)
    caster_type= get_caster_type(class_name, subclass)

    # Non-casters get no spells from sheet detection
    if caster_type == "none":
        print(f"[spells] {character_name} is a non-spellcasting class — skipping sheet detection")
        return []

    found = set()

    # Check spells field from PDF
    for spell in sheet.get("spells", []):
        spell_lower = spell.lower().strip()
        if spell_lower in SPELL_DB:
            found.add(spell_lower)

    # Safely build text from sheet fields
    features = sheet.get("features_and_traits", [])
    features_str = " ".join(features) if isinstance(features, list) else str(features or "")

    spells_field = sheet.get("spells", [])
    spells_str   = " ".join(spells_field) if isinstance(spells_field, list) else str(spells_field or "")

    backstory    = sheet.get("backstory", "") or ""
    personality  = sheet.get("personality_traits", "") or ""
    if isinstance(personality, list):
        personality = " ".join(personality)

    notes = sheet.get("notes", "") or ""
    if isinstance(notes, list):
        notes = " ".join(notes)

    all_text = " ".join([features_str, spells_str, backstory, personality, notes])

    # Scan for spell names with context checking
    for spell_name in SPELL_DB:
        if spell_name in EQUIPMENT_SPELL_CONFLICTS:
            if _is_likely_spell_in_context(spell_name, all_text):
                found.add(spell_name)
        elif spell_name in all_text.lower():
            found.add(spell_name)

    # Add class defaults for spellcasters
    class_defaults = get_default_spells_for_class(class_name, level, caster_type)
    found.update(class_defaults)

    return list(found)


def detect_spells_from_logs(character_name: str) -> list[str]:
    """
    Scans all session logs for spell mentions by this character.
    Uses context checking to avoid false positives.
    """
    parsed_dir = Path("data/parsed")
    found = set()
    spell_names = list(SPELL_DB.keys())

    # Get character's equipment to exclude from spell detection
    sheet_path = Path(
        f"data/parsed/character_"
        f"{character_name.lower().replace(' ', '_')}.json"
    )
    equipment = set()
    if sheet_path.exists():
        try:
            sheet = json.loads(sheet_path.read_text(encoding="utf-8"))
            equipment = {e.lower() for e in sheet.get("equipment", [])}
        except Exception:
            pass

    for json_file in parsed_dir.glob("session_*.json"):
        try:
            data = json.loads(json_file.read_text(encoding="utf-8"))
            for utterance in data.get("utterances", []):
                if utterance.get("speaker", "").lower() != character_name.lower():
                    continue
                text = utterance.get("text", "")

                for spell in spell_names:
                    # Skip if this spell name matches an equipment item
                    if spell in equipment:
                        continue
                    if spell in EQUIPMENT_SPELL_CONFLICTS:
                        if _is_likely_spell_in_context(spell, text):
                            found.add(spell)
                    elif spell in text.lower():
                        # Verify it appears in casting context
                        if _is_likely_spell_in_context(spell, text):
                            found.add(spell)

        except Exception:
            continue

    return list(found)


def get_default_spells_for_class(class_name: str,
                                  level: int,
                                  caster_type: str = None) -> list[str]:
    """
    Returns commonly known spells for a spellcasting class at a given level.
    Returns empty list for non-casters.
    """
    if caster_type is None:
        caster_type = get_caster_type(class_name, None)

    if caster_type == "none":
        return []

    defaults = {
        "wizard":   {
            1: ["mage hand", "prestidigitation", "minor illusion",
                "fire bolt", "magic missile", "detect magic"],
            3: ["misty step", "scorching ray"],
            5: ["fireball", "fly", "counterspell"],
        },
        "sorcerer": {
            1: ["fire bolt", "minor illusion", "magic missile", "burning hands"],
            3: ["misty step", "scorching ray"],
            5: ["fireball", "counterspell"],
        },
        "warlock":  {
            1: ["eldritch blast", "mage hand", "hex", "charm person"],
            3: ["misty step", "hold person"],
            5: ["counterspell", "fly"],
        },
        "cleric":   {
            1: ["sacred flame", "toll the dead", "bless",
                "cure wounds", "healing word"],
            3: ["spiritual weapon", "hold person"],
            5: ["spirit guardians", "mass healing word"],
        },
        "druid":    {
            1: ["shillelagh", "guidance", "cure wounds",
                "healing word", "entangle"],
            3: ["hold person", "pass without trace"],
            5: ["fly"],
        },
        "bard":     {
            1: ["vicious mockery", "mage hand", "charm person", "healing word"],
            3: ["invisibility", "shatter"],
            5: ["fireball", "counterspell"],
        },
        "paladin":  {
            2: ["bless", "cure wounds", "divine favor"],
            5: ["branding smite", "misty step"],
            9: ["blinding smite", "crusader's mantle"],
        },
        "ranger":   {
            2: ["cure wounds", "detect magic", "longstrider"],
            5: ["pass without trace", "darkvision"],
        },
        "artificer":{
            1: ["mage hand", "prestidigitation", "identify"],
            3: ["magic weapon", "enhance ability"],
        },
    }

    class_spells = defaults.get(class_name, {})
    result = []
    for req_level, spells in class_spells.items():
        if level >= req_level:
            result.extend(spells)
    return list(set(result))


def get_spell_save_dc(character_name: str) -> int | None:
    """Calculates spell save DC from the character sheet."""
    name = character_name.lower().replace(" ", "_")
    path = Path(f"data/parsed/character_{name}.json")
    if not path.exists():
        return None

    sheet = json.loads(path.read_text(encoding="utf-8"))
    scores = sheet.get("ability_scores", {})
    prof   = sheet.get("proficiency_bonus", 2) or 2
    class_name = (sheet.get("class") or "").lower()
    subclass   = get_subclass(character_name)

    spellcasting_ability = {
        "wizard":    "Intelligence",
        "sorcerer":  "Charisma",
        "warlock":   "Charisma",
        "bard":      "Charisma",
        "cleric":    "Wisdom",
        "druid":     "Wisdom",
        "ranger":    "Wisdom",
        "paladin":   "Charisma",
        "artificer": "Intelligence",
    }.get(class_name)

    # Subclass spellcasters use Intelligence
    if not spellcasting_ability and subclass in THIRD_CASTERS:
        spellcasting_ability = "Intelligence"

    if not spellcasting_ability:
        return None

    score = scores.get(spellcasting_ability, 10)
    mod   = (score - 10) // 2
    return 8 + prof + mod