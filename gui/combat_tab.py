# gui/combat_tab.py

import threading
import customtkinter as ctk
from core.ai.combat_tracker import get_weapons, roll_attack, format_attack_result
from core.ai.hp_tracker import get_hp, apply_damage, apply_healing


class CombatTab(ctk.CTkFrame):
    """
    A tab panel showing the active character's weapons
    with one-click attack and damage rolling.
    """

    def __init__(self, parent, get_character_fn, append_chat_fn,
                 append_system_fn, set_status_fn, generate_response_fn):
        super().__init__(parent, fg_color="transparent")
        self.get_character = get_character_fn
        self.append_chat   = append_chat_fn
        self.append_system = append_system_fn
        self.set_status    = set_status_fn
        self.generate_response = generate_response_fn

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        header.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            header,
            text="⚔️  Combat Tracker",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            header, text="↻ Refresh Weapons",
            width=150, height=28,
            fg_color="#333", hover_color="#555",
            command=self.refresh
        ).grid(row=0, column=1, padx=(8, 0))

        # Target AC input
        ac_frame = ctk.CTkFrame(self, fg_color="transparent")
        ac_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=4)

        ctk.CTkLabel(
            ac_frame, text="Target AC:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(0, 6))

        self.target_ac = ctk.CTkEntry(
            ac_frame, width=60, height=28,
            placeholder_text="e.g. 14"
        )
        self.target_ac.pack(side="left")

        ctk.CTkLabel(
            ac_frame,
            text="(leave blank to skip hit check)",
            font=ctk.CTkFont(size=11),
            text_color="gray"
        ).pack(side="left", padx=(8, 0))

        # Auto-respond toggle
        self.auto_respond = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            ac_frame,
            text="AI responds to attacks",
            variable=self.auto_respond,
            font=ctk.CTkFont(size=12)
        ).pack(side="right", padx=(0, 8))

        # Weapon list
        self.weapon_frame = ctk.CTkScrollableFrame(
            self, fg_color="transparent", label_text="Weapons")
        self.weapon_frame.grid(
            row=2, column=0, sticky="nsew", padx=10, pady=4)
        self.grid_rowconfigure(2, weight=1)
        self.weapon_frame.grid_columnconfigure(0, weight=1)

        # Initiative tracker
        init_frame = ctk.CTkFrame(self, corner_radius=8)
        init_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=(4, 10))
        init_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            init_frame,
            text="Initiative Order:",
            font=ctk.CTkFont(size=12, weight="bold")
        ).grid(row=0, column=0, padx=(10, 6), pady=8)

        self.initiative_box = ctk.CTkTextbox(
            init_frame, height=70,
            font=ctk.CTkFont(size=11)
        )
        self.initiative_box.grid(
            row=0, column=1, sticky="ew", padx=(0, 6), pady=6)

        ctk.CTkButton(
            init_frame, text="Roll Initiative",
            width=120, height=32,
            fg_color="#4a3a6a", hover_color="#3a2a5a",
            command=self._roll_initiative
        ).grid(row=0, column=2, padx=(0, 10))

        self.refresh()

    def refresh(self):
        """Reloads weapons for the current character."""
        for widget in self.weapon_frame.winfo_children():
            widget.destroy()

        character = self.get_character()
        weapons = get_weapons(character)

        if not weapons:
            ctk.CTkLabel(
                self.weapon_frame,
                text=(f"No weapons found for {character}.\n"
                      "Load a character sheet first."),
                text_color="gray",
                font=ctk.CTkFont(size=12)
            ).pack(pady=20)
            return

        for weapon in weapons:
            self._build_weapon_row(weapon, character)

    def _build_weapon_row(self, weapon: dict, character: str):
        row = ctk.CTkFrame(
            self.weapon_frame, corner_radius=8, fg_color="#2a2a3a")
        row.pack(fill="x", padx=4, pady=4)
        row.grid_columnconfigure(1, weight=1)

        # Weapon name
        ctk.CTkLabel(
            row,
            text=weapon["name"],
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#ffdd88"
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(8, 2))

        # Stats row
        stats = (
            f"Attack: {weapon['attack_bonus']}  |  "
            f"Damage: {weapon['damage_dice']}"
            + (f"+{weapon['damage_mod']}" if weapon['damage_mod'] > 0
               else str(weapon['damage_mod']) if weapon['damage_mod'] < 0
               else "")
            + f"  {weapon['damage_type']}"
        )
        ctk.CTkLabel(
            row,
            text=stats,
            font=ctk.CTkFont(size=11),
            text_color="#aaaaaa"
        ).grid(row=1, column=0, columnspan=2, sticky="w", padx=12, pady=(0, 6))

        # Buttons
        btn_frame = ctk.CTkFrame(row, fg_color="transparent")
        btn_frame.grid(row=2, column=0, columnspan=2,
                       sticky="ew", padx=8, pady=(0, 8))

        ctk.CTkButton(
            btn_frame,
            text="⚔️ Attack Roll",
            width=130, height=32,
            fg_color="#5a2a2a", hover_color="#7a3a3a",
            command=lambda w=weapon, c=character: self._do_attack(w, c)
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_frame,
            text="🎲 Damage Only",
            width=130, height=32,
            fg_color="#2a3a5a", hover_color="#3a4a7a",
            command=lambda w=weapon, c=character: self._do_damage_only(w, c)
        ).pack(side="left", padx=4)

    def _do_attack(self, weapon: dict, character: str):
        def task():
            result = roll_attack(weapon)
            formatted = format_attack_result(result, character)

            # Check against target AC if provided
            ac_text = self.target_ac.get().strip()
            hit_status = ""
            if ac_text and ac_text.isdigit():
                target_ac = int(ac_text)
                if result["nat1"]:
                    hit_status = "  💀 Automatic MISS"
                elif result["nat20"]:
                    hit_status = "  ⭐ Automatic HIT"
                elif result["attack_total"] >= target_ac:
                    hit_status = f"  ✅ HIT (AC {target_ac})"
                else:
                    hit_status = f"  ❌ MISS (AC {target_ac})"

            display = formatted + hit_status
            self.append_chat(f"\n{display}\n", "dm")

            # AI responds if toggle is on and it's a hit
            if self.auto_respond.get():
                hit = (result["nat20"] or
                       (not result["nat1"] and
                        (not ac_text or not ac_text.isdigit() or
                         result["attack_total"] >= int(ac_text))))

                if hit and not result["nat1"]:
                    prompt = (
                        f"{character} attacks with {weapon['name']} "
                        f"and deals {result['damage_total']} "
                        f"{weapon['damage_type']} damage!"
                    )
                else:
                    prompt = (
                        f"{character} swings {weapon['name']} "
                        f"but misses!"
                    )

                self.set_status(f"Generating response for {character}...")
                response = self.generate_response(character, prompt)
                self.append_chat(f"\n{character}:\n{response}\n", "player_0")
                self.set_status("Ready.")

        threading.Thread(target=task, daemon=True).start()

    def _do_damage_only(self, weapon: dict, character: str):
        import random, re
        match = re.match(r"(\d+)d(\d+)", weapon["damage_dice"])
        if match:
            count = int(match.group(1))
            die   = int(match.group(2))
            rolls = [random.randint(1, die) for _ in range(count)]
            total = max(1, sum(rolls) + weapon["damage_mod"])
            rolls_str = " + ".join(str(r) for r in rolls)
            mod_str = (f" + {weapon['damage_mod']}"
                       if weapon["damage_mod"] > 0 else "")
            self.append_chat(
                f"\n🎲 {weapon['name']} damage: "
                f"[{rolls_str}]{mod_str} = {total} "
                f"{weapon['damage_type']}\n", "dm")

    def _roll_initiative(self):
        import random
        character = self.get_character()

        name_sheet = f"data/parsed/character_{character.lower()}.json"
        dex_mod = 0
        try:
            import json
            sheet = json.loads(
                __import__("pathlib").Path(name_sheet).read_text())
            dex = sheet.get("ability_scores", {}).get("Dexterity", 10)
            dex_mod = (dex - 10) // 2
        except Exception:
            pass

        roll = random.randint(1, 20)
        total = roll + dex_mod
        mod_str = f"+{dex_mod}" if dex_mod >= 0 else str(dex_mod)

        self.initiative_box.configure(state="normal")
        current = self.initiative_box.get("1.0", "end").strip()
        entry = f"{character}: {total} (d20={roll} {mod_str})"
        new_text = (current + "\n" + entry) if current else entry
        self.initiative_box.delete("1.0", "end")
        self.initiative_box.insert("end", new_text)
        self.initiative_box.configure(state="disabled")

        self.append_system(
            f"🎲 Initiative: {character} rolled {total} "
            f"(d20={roll} {mod_str})")