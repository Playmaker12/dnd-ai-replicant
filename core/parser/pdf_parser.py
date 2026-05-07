# core/parser/pdf_parser.py

import re
import json
import fitz
from pathlib import Path
from datetime import datetime


def extract_blocks(filepath: str) -> list:
    doc = fitz.open(filepath)
    blocks = []
    for page_num, page in enumerate(doc):
        for block in page.get_text("blocks"):
            x0, y0, x1, y1, text, *_ = block
            text = text.strip()
            if text:
                blocks.append({
                    "page": page_num,
                    "x0": round(x0), "y0": round(y0),
                    "x1": round(x1), "y1": round(y1),
                    "text": text
                })
    doc.close()
    return blocks


def extract_raw_text(filepath: str) -> str:
    doc = fitz.open(filepath)
    pages = [page.get_text() for page in doc]
    doc.close()
    return "\n".join(pages)


def get_blocks_on_page(blocks, page):
    return [b for b in blocks if b["page"] == page]


def find_value_below(blocks, page, x_min, x_max, y_min, y_max,
                     require_numeric=False):
    """
    Finds text in a bounding box region on a given page.
    Used to extract values from known coordinate regions.
    """
    candidates = []
    for b in blocks:
        if b["page"] != page:
            continue
        bx = (b["x0"] + b["x1"]) / 2
        by = (b["y0"] + b["y1"]) / 2
        if x_min <= bx <= x_max and y_min <= by <= y_max:
            text = b["text"].strip()
            if require_numeric:
                # Extract first number found
                m = re.search(r"-?\d+", text)
                if m:
                    candidates.append((b["y0"], m.group()))
            else:
                candidates.append((b["y0"], text))
    candidates.sort()
    return candidates[0][1] if candidates else None


def parse_dnd_beyond_sheet(filepath: str) -> dict:
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {filepath}")

    blocks = extract_blocks(filepath)
    raw = extract_raw_text(filepath)

    character = {
        "source_file": path.name,
        "parsed_at": datetime.now().isoformat(),
        "name": None,
        "class": None,
        "level": None,
        "species": None,
        "background": None,
        "alignment": None,
        "player_name": None,
        "ability_scores": {},
        "saving_throws": {},
        "skills": [],
        "max_hp": None,
        "current_hp": None,
        "armor_class": None,
        "initiative": None,
        "speed": None,
        "hit_dice": None,
        "proficiency_bonus": None,
        "attacks": [],
        "features_and_traits": [],
        "equipment": [],
        "personality_traits": None,
        "ideals": None,
        "bonds": None,
        "flaws": None,
        "backstory": None,
        "proficiencies": [],
        "languages": [],
    }

    # ── Name ──────────────────────────────────────────────
    label_words = {
        "character", "name", "background", "experience", "points",
        "beyond", "class", "level", "player", "species"
    }
    for b in sorted(blocks, key=lambda b: (b["page"], b["y0"])):
        if b["page"] == 0 and b["y0"] < 160 and b["x0"] < 250:
            text = b["text"].strip().replace("\n", " ")
            words = set(text.lower().split())
            if words & label_words:
                continue
            if 1 < len(text) <= 40 and re.match(r"^[A-Za-z][A-Za-z '\-]+$", text):
                character["name"] = text
                break

    # ── Class & Level ─────────────────────────────────────
    class_match = re.search(
        r"(Barbarian|Bard|Cleric|Druid|Fighter|Monk|Paladin|"
        r"Ranger|Rogue|Sorcerer|Warlock|Wizard|Artificer)\s+(\d+)",
        raw, re.IGNORECASE)
    if class_match:
        character["class"] = class_match.group(1)
        character["level"] = int(class_match.group(2))

    # ── Species ───────────────────────────────────────────
    species_match = re.search(
        r"(Human|Elf|Dwarf|Halfling|Gnome|Half-Elf|Half-Orc|"
        r"Tiefling|Dragonborn|Aasimar|Tabaxi|Kenku|Tortle|Goliath)",
        raw, re.IGNORECASE)
    if species_match:
        character["species"] = species_match.group(1)

    # ── Background ────────────────────────────────────────
    bg_match = re.search(
        r"(Acolyte|Charlatan|Criminal|Entertainer|Folk Hero|"
        r"Guild Artisan|Hermit|Noble|Outlander|Sage|Sailor|"
        r"Soldier|Urchin|Haunted One|City Watch)",
        raw, re.IGNORECASE)
    if bg_match:
        character["background"] = bg_match.group(1)

    # ── Alignment ─────────────────────────────────────────
    align_match = re.search(
        r"(Lawful Good|Lawful Neutral|Lawful Evil|"
        r"Neutral Good|True Neutral|Neutral Evil|"
        r"Chaotic Good|Chaotic Neutral|Chaotic Evil)",
        raw, re.IGNORECASE)
    if align_match:
        character["alignment"] = align_match.group(1)

    # ── Ability Scores (coordinate-based) ─────────────────
    # D&D Beyond sheet has ability scores in left column
    # Approximate x ranges for the score boxes on page 0
    ability_regions = {
        "Strength":     (30,  110),
        "Dexterity":    (30,  110),
        "Constitution": (30,  110),
        "Intelligence": (30,  110),
        "Wisdom":       (30,  110),
        "Charisma":     (30,  110),
    }

    # Better approach: find the STRENGTH/DEXTERITY etc labels
    # then find the number immediately below each label
    ability_order = [
        "Strength", "Dexterity", "Constitution",
        "Intelligence", "Wisdom", "Charisma"
    ]

    # Find all blocks on page 0 that are pure numbers (10-20 range)
    # in the left column (x0 < 120)
    score_candidates = []
    for b in blocks:
        if b["page"] == 0 and b["x0"] < 120:
            text = b["text"].strip()
            if re.match(r"^\d{1,2}$", text):
                val = int(text)
                if 1 <= val <= 30:
                    score_candidates.append((b["y0"], val))

    score_candidates.sort()

    # Match in order: STR, DEX, CON, INT, WIS, CHA
    if len(score_candidates) >= 6:
        for i, ability in enumerate(ability_order):
            character["ability_scores"][ability] = score_candidates[i][1]

    # ── Skills (coordinate-based) ──────────────────────────
    skill_list = [
        ("Acrobatics",     "DEX"),
        ("Animal Handling","WIS"),
        ("Arcana",         "INT"),
        ("Athletics",      "STR"),
        ("Deception",      "CHA"),
        ("History",        "INT"),
        ("Insight",        "WIS"),
        ("Intimidation",   "CHA"),
        ("Investigation",  "INT"),
        ("Medicine",       "WIS"),
        ("Nature",         "INT"),
        ("Perception",     "WIS"),
        ("Performance",    "CHA"),
        ("Persuasion",     "CHA"),
        ("Religion",       "INT"),
        ("Sleight of Hand","DEX"),
        ("Stealth",        "DEX"),
        ("Survival",       "WIS"),
    ]

    # Find modifier numbers in the skill column (x ~120-200, page 0)
    skill_mod_blocks = []
    for b in blocks:
        if b["page"] == 0 and 100 < b["x0"] < 220:
            text = b["text"].strip()
            m = re.match(r"^([+-]\d+)\s+([\w ]+)\s+(STR|DEX|CON|INT|WIS|CHA)$",
                         text, re.IGNORECASE)
            if m:
                skill_mod_blocks.append({
                    "modifier": int(m.group(1)),
                    "name": m.group(2).strip(),
                    "ability": m.group(3)
                })

    if skill_mod_blocks:
        character["skills"] = skill_mod_blocks
    else:
        # Fallback: parse multiline blocks like "+2 \nDEX" at x~116
        # paired with skill name blocks at x~140+
        skill_ability_map = {
            "DEX": ["Acrobatics", "Sleight of Hand", "Stealth"],
            "WIS": ["Animal Handling", "Insight", "Medicine",
                    "Perception", "Survival"],
            "INT": ["Arcana", "History", "Investigation",
                    "Nature", "Religion"],
            "STR": ["Athletics"],
            "CHA": ["Deception", "Intimidation", "Performance", "Persuasion"],
            "CON": [],
        }

        # Get all skill modifier blocks at x~116 on page 0
        raw_skill_blocks = []
        for b in blocks:
            if b["page"] == 0 and 110 < b["x0"] < 130:
                text = b["text"].strip()
                m = re.match(r"([+-]\d+)\s*(DEX|WIS|INT|STR|CHA|CON)?", text)
                if m:
                    raw_skill_blocks.append({
                        "y0": b["y0"],
                        "modifier": int(m.group(1)),
                        "ability": m.group(2) or ""
                    })

        raw_skill_blocks.sort(key=lambda x: x["y0"])

        # The 18 skills appear in fixed order on the sheet
        skill_order = [
            ("Acrobatics",      "DEX"),
            ("Animal Handling", "WIS"),
            ("Arcana",          "INT"),
            ("Athletics",       "STR"),
            ("Deception",       "CHA"),
            ("History",         "INT"),
            ("Insight",         "WIS"),
            ("Intimidation",    "CHA"),
            ("Investigation",   "INT"),
            ("Medicine",        "WIS"),
            ("Nature",          "INT"),
            ("Perception",      "WIS"),
            ("Performance",     "CHA"),
            ("Persuasion",      "CHA"),
            ("Religion",        "INT"),
            ("Sleight of Hand", "DEX"),
            ("Stealth",         "DEX"),
            ("Survival",        "WIS"),
        ]

        if len(raw_skill_blocks) >= 18:
            for i, (skill_name, ability) in enumerate(skill_order):
                character["skills"].append({
                    "name": skill_name,
                    "modifier": raw_skill_blocks[i]["modifier"],
                    "ability": ability
                })

    # ── HP ────────────────────────────────────────────────
    # Find number near "Max HP" region (top right of page 0)
    # ── HP ────────────────────────────────────────────────
    # Block at x0~433 y0~151 contains "31 \n--"
    for b in blocks:
        if b["page"] == 0 and b["x0"] > 400 and 140 < b["y0"] < 200:
            text = b["text"].strip()
            m = re.match(r"(\d+)", text)
            if m:
                val = int(m.group(1))
                if 1 <= val <= 500:
                    character["max_hp"] = val
                    character["current_hp"] = val
                    break

# ── AC ────────────────────────────────────────────────
    # Look for standalone number in middle column (x 280-430, y 150-290)
    ac_candidates = []
    for b in blocks:
        if (b["page"] == 0 and 260 < b["x0"] < 440
                and 130 < b["y0"] < 300):
            text = b["text"].strip()
            if re.match(r"^\d+$", text):
                val = int(text)
                if 5 <= val <= 30:
                    ac_candidates.append((b["y0"], val))
    if ac_candidates:
        ac_candidates.sort()
        character["armor_class"] = ac_candidates[0][1]

    # Fallback: calculate AC from equipment
    if not character["armor_class"]:
        equipment_lower = [e.lower() for e in character.get("equipment", [])]
        dex_mod = 0
        scores = character.get("ability_scores", {})
        if scores.get("Dexterity"):
            dex_mod = (scores["Dexterity"] - 10) // 2

        if "plate" in str(equipment_lower):
            character["armor_class"] = 18
        elif "splint" in str(equipment_lower):
            character["armor_class"] = 17
        elif "chain mail" in str(equipment_lower):
            character["armor_class"] = 16
        elif "scale mail" in str(equipment_lower):
            character["armor_class"] = 14
        elif "chain shirt" in str(equipment_lower):
            character["armor_class"] = 13 + min(dex_mod, 2)
        elif "leather" in str(equipment_lower):
            character["armor_class"] = 11 + dex_mod
        else:
            character["armor_class"] = 10 + dex_mod

        # Add shield bonus
        if "shield" in str(equipment_lower):
            character["armor_class"] += 2
                    
    # ── Initiative ────────────────────────────────────────
    init_match = re.search(r"([+-]?\d+)\s*\n\s*INITIATIVE", raw)
    if init_match:
        character["initiative"] = int(init_match.group(1))
    else:
        for b in blocks:
            if (b["page"] == 0 and 280 < b["x0"] < 380
                    and 140 < b["y0"] < 250):
                text = b["text"].strip()
                if re.match(r"^[+-]?\d+$", text):
                    character["initiative"] = int(text)
                    break

    # ── Speed ─────────────────────────────────────────────
    speed_match = re.search(r"(\d+)\s*ft", raw, re.IGNORECASE)
    if speed_match:
        character["speed"] = f"{speed_match.group(1)} ft."

    # ── Hit Dice ──────────────────────────────────────────
    hd_match = re.search(r"(\d+d\d+)", raw)
    if hd_match:
        character["hit_dice"] = hd_match.group(1)

# ── Proficiency Bonus ─────────────────────────────────
    pb_match = re.search(r"([+-]?\d+)\s*\n\s*PROFICIENCY BONUS", raw)
    if pb_match:
        character["proficiency_bonus"] = int(pb_match.group(1))
    else:
        pb_match2 = re.search(r"PROFICIENCY BONUS\s*\n\s*([+-]?\d+)", raw)
        if pb_match2:
            character["proficiency_bonus"] = int(pb_match2.group(1))
        elif character["level"]:
            # Calculate from level using standard D&D formula
            level = character["level"]
            character["proficiency_bonus"] = (
                2 if level < 5 else
                3 if level < 9 else
                4 if level < 13 else
                5 if level < 17 else 6
            )

# ── Attacks ───────────────────────────────────────────
    attack_pattern = re.compile(
        r"^([A-Z][a-zA-Z ]{2,25})\s+([+-]\d+)\s+(\d+[^\n]{1,30})$",
        re.MULTILINE)
    skip = set(ability_order + ["Saving Throw"])
    for m in attack_pattern.finditer(raw):
        name = m.group(1).strip()
        if any(s.lower() in name.lower() for s in skip):
            continue
        character["attacks"].append({
            "name": name,
            "hit": m.group(2),
            "damage": m.group(3).strip()
        })

    # ── Features ──────────────────────────────────────────
    for section_re in [
        r"=== FIGHTER FEATURES ===(.*?)(?:===|\Z)",
        r"=== \w+ FEATURES ===(.*?)(?:===|\Z)",
        r"=== \w+ SPECIES TRAITS ===(.*?)(?:===|\Z)",
        r"=== HUMAN SPECIES TRAITS ===(.*?)(?:===|\Z)",
    ]:
        for match in re.finditer(section_re, raw, re.DOTALL | re.IGNORECASE):
            for line in match.group(1).splitlines():
                line = line.strip()
                if line.startswith("*"):
                    feat = re.sub(r"\s*[•·]\s*(PHB|BR)\s*\d+", "", line[1:])
                    feat = feat.strip()
                    if feat and feat not in character["features_and_traits"]:
                        character["features_and_traits"].append(feat)

    # ── Equipment ─────────────────────────────────────────
    equip_words = re.findall(
        r"\b(Shield|Chain Mail|Longsword|Scale Mail|Leather Armor|"
        r"Backpack|Crossbow|Dagger|Handaxe|Javelin|Mace|"
        r"Quarterstaff|Shortsword|Spear|Studded Leather|"
        r"Rapier|Hand Crossbow|Thieves Tools|Torch|Rations)\b",
        raw, re.IGNORECASE)
    character["equipment"] = list(dict.fromkeys(equip_words))

    # ── Proficiencies & Languages ──────────────────────────
    for section, key in [
        (r"=== ARMOR ===(.*?)(?:===|\Z)",    "proficiencies"),
        (r"=== WEAPONS ===(.*?)(?:===|\Z)",  "proficiencies"),
        (r"=== TOOLS ===(.*?)(?:===|\Z)",    "proficiencies"),
    ]:
        m = re.search(section, raw, re.DOTALL | re.IGNORECASE)
        if m:
            for item in re.split(r"[,\n]", m.group(1)):
                item = item.strip()
                if item and len(item) > 1:
                    character[key].append(item)

    lang_m = re.search(
        r"=== LANGUAGES ===(.*?)(?:===|\Z)", raw, re.DOTALL | re.IGNORECASE)
    if lang_m:
        valid_langs = {"Common", "Elvish", "Dwarvish", "Halfling",
                       "Gnomish", "Orcish", "Draconic", "Infernal",
                       "Celestial", "Abyssal", "Sylvan", "Primordial",
                       "Undercommon", "Deep Speech", "Thieves Cant"}
        for item in re.split(r"[,\n]", lang_m.group(1)):
            item = item.strip()
            if item in valid_langs:
                character["languages"].append(item)

    # ── Personality fields (page 2) ────────────────────────
    # These appear as text ABOVE their label on page 2
    page2_blocks = [b for b in blocks if b["page"] == 2]

    roleplay_labels = {
        "PERSONALITY TRAITS": "personality_traits",
        "IDEALS":             "ideals",
        "BONDS":              "bonds",
        "FLAWS":              "flaws",
    }

    for b in page2_blocks:
        label = b["text"].strip().upper()
        if label in roleplay_labels:
            field = roleplay_labels[label]
            # Find text block just above this label
            above = [
                c for c in page2_blocks
                if c["y1"] <= b["y0"] + 5
                and abs((c["x0"] + c["x1"])/2 - (b["x0"] + b["x1"])/2) < 120
                and b["y0"] - c["y1"] < 80
                and c["text"].strip().upper() not in roleplay_labels
            ]
            if above:
                above.sort(key=lambda c: -c["y1"])
                character[field] = above[0]["text"].strip()

# ── Backstory (page 2) ────────────────────────────────
    # Backstory block is at x0~39 y0~386 on page 2
    for b in page2_blocks:
        text = b["text"].strip()
        if (b["x0"] < 200 and 350 < b["y0"] < 500
                and len(text) > 5
                and "CHARACTER" not in text.upper()
                and "ALLIES" not in text.upper()
                and "NOTES" not in text.upper()):
            character["backstory"] = text
            break

    return character


def save_character_sheet(character: dict, output_dir: str = "data/parsed") -> str:
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    name = (character.get("name") or "unknown").lower().replace(" ", "_")
    filename = f"character_{name}.json"
    full_path = out_path / filename
    with open(full_path, "w", encoding="utf-8") as f:
        json.dump(character, f, indent=2)
    print(f"[pdf_parser] Saved character sheet to: {full_path}")
    return str(full_path)


def parse_character_sheet(filepath: str) -> dict:
    return parse_dnd_beyond_sheet(filepath)