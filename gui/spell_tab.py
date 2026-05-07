# gui/spell_tab.py

import threading
import random
import customtkinter as ctk
from core.ai.spell_tracker import (
    get_character_spell_state, use_spell_slot, restore_slot,
    long_rest, add_known_spell, remove_known_spell,
    set_concentration, get_spell_info, detect_spells_from_sheet,
    get_spell_save_dc, SPELL_DB
)


SCHOOL_COLORS = {
    "Evocation":    "#ff8844",
    "Conjuration":  "#44aaff",
    "Abjuration":   "#44ff88",
    "Illusion":     "#aa44ff",
    "Enchantment":  "#ff44aa",
    "Necromancy":   "#88ff44",
    "Divination":   "#ffdd44",
    "Transmutation":"#44ffdd",
}


class SpellTab(ctk.CTkFrame):
    def __init__(self, parent, get_character_fn, append_chat_fn,
                 append_system_fn, set_status_fn, generate_response_fn):
        super().__init__(parent, fg_color="transparent")
        self.get_character     = get_character_fn
        self.append_chat       = append_chat_fn
        self.append_system     = append_system_fn
        self.set_status        = set_status_fn
        self.generate_response = generate_response_fn

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)

        self._build_ui()

    # ── UI ─────────────────────────────────────────────────
    def _build_ui(self):
        self._build_header()
        self._build_slot_tracker()
        self._build_spell_list()
        self._build_add_spell()

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="✨ Spell Tracker",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        self.save_dc_label = ctk.CTkLabel(
            header, text="Spell Save DC: —",
            font=ctk.CTkFont(size=12),
            text_color="#aaaaaa"
        )
        self.save_dc_label.grid(row=0, column=1, padx=10)

        self.concentration_label = ctk.CTkLabel(
            header, text="Concentration: None",
            font=ctk.CTkFont(size=12),
            text_color="#ff88cc"
        )
        self.concentration_label.grid(row=0, column=2, padx=10)

        btn_frame = ctk.CTkFrame(header, fg_color="transparent")
        btn_frame.grid(row=0, column=3)

        ctk.CTkButton(
            btn_frame, text="↻ Refresh",
            width=90, height=28,
            fg_color="#333", hover_color="#555",
            command=self.refresh
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_frame, text="🌙 Long Rest",
            width=110, height=28,
            fg_color="#2a3a5a", hover_color="#3a4a7a",
            command=self._long_rest
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_frame, text="🔍 Auto-Detect",
            width=120, height=28,
            fg_color="#3a2a5a", hover_color="#5a3a7a",
            command=self._auto_detect
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_frame, text="📜 Scan Logs",
            width=110, height=28,
            fg_color="#2a4a2a", hover_color="#3a6a3a",
            command=self._scan_logs
        ).pack(side="left", padx=4)

        # Subclass row
        sub_frame = ctk.CTkFrame(self, fg_color="transparent")
        sub_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(0, 4))

        ctk.CTkLabel(
            sub_frame, text="Subclass:",
            font=ctk.CTkFont(size=12)
        ).pack(side="left", padx=(0, 6))

        self.subclass_entry = ctk.CTkEntry(
            sub_frame,
            placeholder_text="e.g. Arcane Trickster, Eldritch Knight (leave blank if none)",
            height=28, width=320
        )
        self.subclass_entry.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            sub_frame, text="Set",
            width=60, height=28,
            command=self._set_subclass
        ).pack(side="left")

        self.caster_label = ctk.CTkLabel(
            sub_frame, text="",
            font=ctk.CTkFont(size=11),
            text_color="#aaaaaa"
        )
        self.caster_label.pack(side="left", padx=(10, 0))
    
    def _scan_logs(self):
        character = self.get_character()
        self.set_status(f"Scanning logs for spells...")

        def task():
            from core.ai.spell_tracker import detect_spells_from_logs
            found = detect_spells_from_logs(character)
            count = 0
            for spell in found:
                if add_known_spell(character, spell):
                    count += 1
            self.append_system(
                f"📜 Log scan complete for {character}:\n"
                f"   {count} new spell(s) found in session logs"
            )
            self.after(0, self.refresh)
            self.set_status("Ready.")

        threading.Thread(target=task, daemon=True).start()

    def _build_slot_tracker(self):
        self.slot_frame = ctk.CTkFrame(self, corner_radius=8)
        self.slot_frame.grid(
            row=2, column=0, sticky="ew", padx=10, pady=4)
        ctk.CTkLabel(
            self.slot_frame,
            text="Spell Slots",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(8, 4))

        self.slots_inner = ctk.CTkFrame(
            self.slot_frame, fg_color="transparent")
        self.slots_inner.pack(fill="x", padx=8, pady=(0, 8))

    def _build_spell_list(self):
        self.spell_scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            label_text="Known Spells")
        self.spell_scroll.grid(
            row=3, column=0, sticky="nsew", padx=10, pady=4)
        self.grid_rowconfigure(3, weight=1)

    def _build_add_spell(self):
        add_frame = ctk.CTkFrame(self, corner_radius=8)
        add_frame.grid(row=4, column=0, sticky="ew", padx=10, pady=(4, 10))
        add_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            add_frame, text="Add Spell:",
            font=ctk.CTkFont(size=12)
        ).grid(row=0, column=0, padx=(10, 6), pady=8)

        self.spell_entry = ctk.CTkEntry(
            add_frame,
            placeholder_text="e.g. fireball, misty step, cure wounds...",
            height=30
        )
        self.spell_entry.grid(
            row=0, column=1, sticky="ew", padx=(0, 6), pady=8)
        self.spell_entry.bind("<Return>", lambda e: self._add_spell())

        ctk.CTkButton(
            add_frame, text="➕ Add",
            width=80, height=30,
            command=self._add_spell
        ).grid(row=0, column=2, padx=(0, 10), pady=8)

    # ── Refresh ────────────────────────────────────────────
    def refresh(self):
        character = self.get_character()
        sheet_path = (
            f"data/parsed/character_"
            f"{character.lower().replace(' ', '_')}.json"
        )

        import json
        from pathlib import Path
        try:
            sheet = json.loads(Path(sheet_path).read_text(encoding="utf-8"))
            class_name = sheet.get("class", "wizard")
            level = sheet.get("level", 1) or 1
        except Exception:
            class_name = "wizard"
            level = 1

        from core.ai.spell_tracker import get_subclass, get_caster_type
        existing_subclass = get_subclass(character) or ""
        self.subclass_entry.delete(0, "end")
        if existing_subclass:
            self.subclass_entry.insert(0, existing_subclass)

        caster_type = get_caster_type(class_name, existing_subclass)
        type_labels = {
            "full":  "Full caster",
            "half":  "Half caster",
            "third": "1/3 caster (subclass)",
            "none":  "Non-spellcaster"
        }
        self.caster_label.configure(
            text=f"→ {type_labels.get(caster_type, '')}")

        state = get_character_spell_state(character, class_name, level)
        self._refresh_slots(character, state)
        self._refresh_spell_list(character, state)

        # Spell save DC
        dc = get_spell_save_dc(character)
        self.save_dc_label.configure(
            text=f"Spell Save DC: {dc}" if dc else "Spell Save DC: N/A")

        # Concentration
        conc = state.get("concentration")
        self.concentration_label.configure(
            text=f"Concentration: {conc.title() if conc else 'None'}",
            text_color="#ff88cc" if conc else "#888888"
        )

    def _refresh_slots(self, character: str, state: dict):
        for w in self.slots_inner.winfo_children():
            w.destroy()

        slots = state.get("slots", {})
        if not slots:
            ctk.CTkLabel(
                self.slots_inner,
                text="No spell slots (non-spellcaster or not detected).",
                text_color="gray", font=ctk.CTkFont(size=11)
            ).pack(pady=4)
            return

        for spell_level in sorted(slots.keys(), key=int):
            slot = slots[spell_level]
            max_s = slot["max"]
            used  = slot["used"]
            avail = max_s - used

            row = ctk.CTkFrame(self.slots_inner, fg_color="transparent")
            row.pack(fill="x", pady=2)

            ctk.CTkLabel(
                row,
                text=f"Level {spell_level}:",
                font=ctk.CTkFont(size=12),
                width=60, anchor="w"
            ).pack(side="left")

            # Slot pips
            for i in range(max_s):
                color = "#88aaff" if i < avail else "#333355"
                ctk.CTkLabel(
                    row, text="●",
                    font=ctk.CTkFont(size=16),
                    text_color=color, width=20
                ).pack(side="left", padx=2)

            ctk.CTkLabel(
                row,
                text=f"  {avail}/{max_s}",
                font=ctk.CTkFont(size=11),
                text_color="#aaaaaa"
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                row, text="Use",
                width=50, height=24,
                fg_color="#5a2a2a", hover_color="#7a3a3a",
                font=ctk.CTkFont(size=11),
                command=lambda sl=int(spell_level), c=character: (
                    use_spell_slot(c, sl), self.refresh())
            ).pack(side="left", padx=4)

            ctk.CTkButton(
                row, text="↩",
                width=36, height=24,
                fg_color="#333", hover_color="#555",
                font=ctk.CTkFont(size=11),
                command=lambda sl=int(spell_level), c=character: (
                    restore_slot(c, sl), self.refresh())
            ).pack(side="left", padx=2)

    def _refresh_spell_list(self, character: str, state: dict):
        for w in self.spell_scroll.winfo_children():
            w.destroy()

        known = state.get("known_spells", [])
        if not known:
            ctk.CTkLabel(
                self.spell_scroll,
                text="No spells added yet.\nUse Auto-Detect or add manually below.",
                text_color="gray",
                font=ctk.CTkFont(size=12)
            ).pack(pady=20)
            return

        # Group by level
        by_level = {}
        for spell_name in known:
            info = get_spell_info(spell_name)
            level = info["level"] if info else 99
            by_level.setdefault(level, []).append((spell_name, info))

        for level in sorted(by_level.keys()):
            label = "Cantrips" if level == 0 else f"Level {level}"
            ctk.CTkLabel(
                self.spell_scroll,
                text=label,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#aaaaaa"
            ).pack(anchor="w", padx=8, pady=(8, 2))

            for spell_name, info in sorted(
                    by_level[level], key=lambda x: x[0]):
                self._build_spell_row(spell_name, info, character, level)

    def _build_spell_row(self, spell_name: str, info: dict | None,
                         character: str, level: int):
        row = ctk.CTkFrame(
            self.spell_scroll, corner_radius=6, fg_color="#2a2a3a")
        row.pack(fill="x", padx=4, pady=3)
        row.grid_columnconfigure(1, weight=1)

        school = info.get("school", "Unknown") if info else "Unknown"
        color  = SCHOOL_COLORS.get(school, "#ffffff")

        # Spell name + school
        name_frame = ctk.CTkFrame(row, fg_color="transparent")
        name_frame.grid(row=0, column=0, columnspan=3,
                        sticky="ew", padx=10, pady=(6, 2))
        name_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            name_frame,
            text=spell_name.title(),
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=color, anchor="w"
        ).grid(row=0, column=0, sticky="w")

        tags = []
        if info:
            tags.append(school)
            if info.get("concentration"):
                tags.append("🔮 Concentration")
            if info.get("damage"):
                tags.append(f"{info['damage']} {info.get('type','')}")

        ctk.CTkLabel(
            name_frame,
            text="  |  ".join(tags),
            font=ctk.CTkFont(size=10),
            text_color="#888888", anchor="w"
        ).grid(row=1, column=0, sticky="w")

        # Description
        if info and info.get("description"):
            ctk.CTkLabel(
                row,
                text=info["description"],
                font=ctk.CTkFont(size=11),
                text_color="#999999",
                wraplength=500, anchor="w", justify="left"
            ).grid(row=1, column=0, columnspan=3,
                   sticky="ew", padx=10, pady=(0, 4))

        # Buttons
        btn_frame = ctk.CTkFrame(row, fg_color="transparent")
        btn_frame.grid(row=2, column=0, columnspan=3,
                       sticky="w", padx=8, pady=(0, 6))

        # Cast button (cantrips don't use slots)
        if level == 0:
            ctk.CTkButton(
                btn_frame, text="✨ Cast (Cantrip)",
                width=140, height=28,
                fg_color="#4a2a6a", hover_color="#6a3a8a",
                command=lambda sn=spell_name, si=info, c=character:
                    self._cast_spell(sn, si, c, 0)
            ).pack(side="left", padx=4)
        else:
            ctk.CTkButton(
                btn_frame, text=f"✨ Cast (Lvl {level})",
                width=140, height=28,
                fg_color="#4a2a6a", hover_color="#6a3a8a",
                command=lambda sn=spell_name, si=info,
                               c=character, sl=level:
                    self._cast_spell(sn, si, c, sl)
            ).pack(side="left", padx=4)

        ctk.CTkButton(
            btn_frame, text="🗑",
            width=32, height=28,
            fg_color="#553333", hover_color="#772222",
            command=lambda sn=spell_name, c=character: (
                remove_known_spell(c, sn), self.refresh())
        ).pack(side="left", padx=4)

    # ── Actions ────────────────────────────────────────────
    def _cast_spell(self, spell_name: str, info: dict | None,
                    character: str, slot_level: int):
        def task():
            # Use slot if not a cantrip
            if slot_level > 0:
                success = use_spell_slot(character, slot_level)
                if not success:
                    self.append_system(
                        f"❌ No level {slot_level} spell slots remaining!")
                    return

            # Handle concentration
            if info and info.get("concentration"):
                set_concentration(character, spell_name)
                self.append_system(
                    f"🔮 Concentration: {spell_name.title()}")
            else:
                # Casting a non-concentration spell breaks old concentration
                pass

            # Roll damage if applicable
            dmg_text = ""
            if info and info.get("damage"):
                import re
                dice_expr = info["damage"]
                match = re.match(r"(\d+)d(\d+)(?:\+(\d+))?", dice_expr)
                if match:
                    count  = int(match.group(1))
                    die    = int(match.group(2))
                    bonus  = int(match.group(3)) if match.group(3) else 0
                    rolls  = [random.randint(1, die) for _ in range(count)]
                    total  = sum(rolls) + bonus
                    r_str  = " + ".join(str(r) for r in rolls)
                    b_str  = f" + {bonus}" if bonus else ""
                    dmg_text = (
                        f"\n   Damage: [{r_str}]{b_str} "
                        f"= {total} {info.get('type', '')}"
                    )

            slot_text = (f"(using level {slot_level} slot)"
                         if slot_level > 0 else "(cantrip)")
            cast_msg = (
                f"✨ {character} casts {spell_name.title()} {slot_text}!"
                f"{dmg_text}"
            )
            self.append_chat(f"\n{cast_msg}\n", "dm")

            # Refresh slot display
            self.after(0, self.refresh)

            # AI responds
            self.set_status(f"Generating response for {character}...")
            prompt = (
                f"{character} casts {spell_name.title()}! "
                + (f"It deals {dmg_text.strip()} damage!"
                   if dmg_text else "")
            )
            response = self.generate_response(character, prompt)
            self.append_chat(f"\n{character}:\n{response}\n", "player_0")
            self.set_status("Ready.")

        threading.Thread(target=task, daemon=True).start()

    def _add_spell(self):
        character  = self.get_character()
        spell_name = self.spell_entry.get().strip().lower()
        if not spell_name:
            return
        self.spell_entry.delete(0, "end")

        info = get_spell_info(spell_name)
        if not info:
            self.append_system(
                f"⚠️  '{spell_name}' not found in spell database. "
                f"Adding anyway.")

        added = add_known_spell(character, spell_name)
        if added:
            self.append_system(f"✨ Added spell: {spell_name.title()}")
            self.refresh()
        else:
            self.append_system(f"⚠️  {spell_name.title()} already known.")

    def _auto_detect(self):
        character = self.get_character()
        self.set_status(f"Auto-detecting spells for {character}...")

        def task():
            from core.ai.spell_tracker import (
                detect_spells_from_sheet, detect_spells_from_logs)

            sheet_spells = detect_spells_from_sheet(character)
            log_spells   = detect_spells_from_logs(character)
            all_spells   = list(set(sheet_spells + log_spells))

            count = 0
            for spell in all_spells:
                if add_known_spell(character, spell):
                    count += 1

            sources = []
            if sheet_spells:
                sources.append(f"{len(sheet_spells)} from sheet")
            if log_spells:
                sources.append(f"{len(log_spells)} from logs")
            source_str = ", ".join(sources) or "none found"

            self.append_system(
                f"🔍 Auto-detect complete for {character}:\n"
                f"   {count} new spell(s) added ({source_str})"
            )
            self.after(0, self.refresh)
            self.set_status("Ready.")

        threading.Thread(target=task, daemon=True).start()

    def _long_rest(self):
        character = self.get_character()
        long_rest(character)
        set_concentration(character, None)
        self.append_system(
            f"🌙 Long rest: all spell slots restored for {character}.")
        self.refresh()

    def _set_subclass(self):
        from core.ai.spell_tracker import set_subclass, get_caster_type
        character = self.get_character()
        subclass  = self.subclass_entry.get().strip()
        set_subclass(character, subclass)

        import json
        from pathlib import Path
        try:
            name  = character.lower().replace(" ", "_")
            sheet = json.loads(
                Path(f"data/parsed/character_{name}.json").read_text())
            class_name   = sheet.get("class", "").lower()
            caster_type  = get_caster_type(class_name, subclass)
            type_labels  = {
                "full":  "Full caster",
                "half":  "Half caster",
                "third": "1/3 caster (subclass)",
                "none":  "Non-spellcaster"
            }
            self.caster_label.configure(
                text=f"→ {type_labels.get(caster_type, 'Unknown')}")
        except Exception:
            pass

        self.append_system(
            f"✨ Subclass set for {character}: "
            f"'{subclass or 'none'}'"
        )
        self.refresh()