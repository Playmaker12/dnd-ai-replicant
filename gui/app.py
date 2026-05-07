# gui/app.py

import threading
import customtkinter as ctk
from tkinter import filedialog

from core.parser.log_parser import parse_session_log, save_parsed_session
from core.memory.memory_store import store_utterances
from core.personality.personality_model import (
    build_personality_profile,
    save_personality_profile,
    load_personality_profile
)
from core.ai.decision_engine import (
    generate_response,
    clear_history,
    load_character_sheet
)
from core.ai.session_manager import (
    load_party, add_character, remove_character,
    get_party_status, generate_party_responses,
    clear_all_histories
)
from core.ai.hp_tracker import set_hp, get_hp, apply_damage, apply_healing
from gui.combat_tab import CombatTab
from pathlib import Path
from gui.spell_tab import SpellTab
from gui.inventory_tab import InventoryTab
from gui.relationship_tab import RelationshipTab

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# One color per party slot
PLAYER_COLORS = ["#88ffaa", "#ffdd88", "#ff88cc", "#88ddff", "#ddaaff"]


class ReplicantApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("D&D AI Player Replicant")
        self.geometry("1200x760")
        self.minsize(1000, 640)
        self.resizable(True, True)
        self.character_name = ctk.StringVar(value="Aria")
        self.character_name.trace_add("write", lambda *_: self._refresh_sidebar())
        self._build_ui()
        self._refresh_party_panel()
        self.after(300, self._run_startup_checks)
    
    def _run_startup_checks(self):
        def task():
            from core.startup import run_startup_checks
            self._append_system("⚔  D&D AI Player Replicant — starting up...")
            warnings = run_startup_checks()
            if warnings:
                for w in warnings:
                    self._append_system(w)
            else:
                self._append_system(
                    "✅ All systems ready.\n"
                    "   • Ollama connected\n"
                    "   • Required models found\n"
                    "   • Directories verified\n"
                    "   Load a session log or start prompting to begin."
                )
            self._set_status("Ready.")
        threading.Thread(target=task, daemon=True).start()

    # ── UI Construction ────────────────────────────────────
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=0)  # party panel
        self.grid_columnconfigure(1, weight=1)  # chat
        self.grid_columnconfigure(2, weight=0)  # profile sidebar
        self.grid_rowconfigure(2, weight=1)

        self._build_header()
        self._build_controls()
        self._build_party_panel()
        self._build_chat()
        self._build_sidebar()
        self._build_input()
        self._build_status()

    def _build_header(self):
        header = ctk.CTkFrame(self, height=60, corner_radius=0)
        header.grid(row=0, column=0, columnspan=3, sticky="ew")
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="⚔  D&D AI Player Replicant",
            font=ctk.CTkFont(size=20, weight="bold")
        ).grid(row=0, column=0, padx=20, pady=15)

        ctk.CTkLabel(
            header, text="Active Character:",
            font=ctk.CTkFont(size=13)
        ).grid(row=0, column=2, padx=(20, 5), pady=15)

        ctk.CTkEntry(
            header,
            textvariable=self.character_name,
            width=140,
            font=ctk.CTkFont(size=13)
        ).grid(row=0, column=3, padx=(0, 20), pady=15)

    def _build_controls(self):
        bar = ctk.CTkFrame(
            self, height=50, corner_radius=0, fg_color="transparent")
        bar.grid(row=1, column=0, columnspan=3,
                 sticky="ew", padx=10, pady=5)

        for label, cmd in [
            ("📂  Load Session Log",     self._load_log),
            ("🧠  Build Personality",    self._build_personality),
            ("🔄  Update Replicant",     self._update_replicant),
            ("📜  Load Character Sheet", self._load_character_sheet),
        ]:
            ctk.CTkButton(
                bar, text=label, width=185, command=cmd
            ).pack(side="left", padx=4)

        ctk.CTkButton(
            bar, text="💾  Export Session",
            width=175, command=self._export_session
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            bar, text="📖  Lore",
            width=100, command=self._open_lore_manager
        ).pack(side="left", padx=4)

        ctk.CTkButton(
            bar, text="🎬  New Scene", width=130,
            fg_color="#2a5a2a", hover_color="#1a3a1a",
            command=self._new_scene
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            bar, text="🗑  Clear Chat", width=120,
            fg_color="#555", hover_color="#333",
            command=self._clear_chat
        ).pack(side="right", padx=4)

        ctk.CTkButton(
            bar, text="⚙️  Models",
            width=100,
            fg_color="#333", hover_color="#555",
            command=self._open_model_settings
        ).pack(side="right", padx=4)

    def _build_party_panel(self):
        self.party_frame = ctk.CTkFrame(self, width=200, corner_radius=8)
        self.party_frame.grid(
            row=2, column=0, sticky="nsew", padx=(10, 4), pady=5)
        self.party_frame.grid_propagate(False)
        self.party_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.party_frame,
            text="🧙 Party",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, pady=(12, 4), padx=10)

        ctk.CTkFrame(
            self.party_frame, height=1, fg_color="#444"
        ).grid(row=1, column=0, sticky="ew", padx=10)

        # Scrollable member list
        self.party_list_frame = ctk.CTkScrollableFrame(
            self.party_frame, fg_color="transparent")
        self.party_list_frame.grid(
            row=2, column=0, sticky="nsew", padx=4, pady=4)
        self.party_frame.grid_rowconfigure(2, weight=1)

        # Add character row
        add_frame = ctk.CTkFrame(
            self.party_frame, fg_color="transparent")
        add_frame.grid(row=3, column=0, sticky="ew", padx=6, pady=(0, 8))
        add_frame.grid_columnconfigure(0, weight=1)

        self.new_char_entry = ctk.CTkEntry(
            add_frame,
            placeholder_text="New character...",
            height=28,
            font=ctk.CTkFont(size=12)
        )
        self.new_char_entry.grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.new_char_entry.bind("<Return>", lambda e: self._add_party_member())

        ctk.CTkButton(
            add_frame, text="+", width=28, height=28,
            command=self._add_party_member
        ).grid(row=0, column=1)

        # Party prompt button
        ctk.CTkButton(
            self.party_frame,
            text="📢 Prompt All",
            width=160, height=32,
            fg_color="#4a3a6a", hover_color="#3a2a5a",
            command=self._prompt_all
        ).grid(row=4, column=0, pady=(0, 10))

    def _build_chat(self):
        self.tab_view = ctk.CTkTabview(self)
        self.tab_view.grid(
            row=2, column=1, sticky="nsew", padx=4, pady=5)

        self.tab_view.add("💬 Chat")
        self.tab_view.add("⚔️ Combat")
        self.tab_view.add("✨ Spells")
        self.tab_view.add("🎒 Inventory")
        self.tab_view.add("🤝 Relations")

        # Chat box inside Chat tab
        chat_tab = self.tab_view.tab("💬 Chat")
        chat_tab.grid_columnconfigure(0, weight=1)
        chat_tab.grid_rowconfigure(0, weight=1)

        self.chat_box = ctk.CTkTextbox(
            chat_tab,
            font=ctk.CTkFont(family="Courier", size=13),
            wrap="word",
            state="disabled"
        )
        self.chat_box.grid(row=0, column=0, sticky="nsew")
        self.chat_box.tag_config("dm",     foreground="#88aaff")
        self.chat_box.tag_config("system", foreground="#888888")
        self.chat_box.tag_config("error",  foreground="#ff6666")
        for i, color in enumerate(PLAYER_COLORS):
            self.chat_box.tag_config(f"player_{i}", foreground=color)

        # Combat tab
        combat_tab = self.tab_view.tab("⚔️ Combat")
        combat_tab.grid_columnconfigure(0, weight=1)
        combat_tab.grid_rowconfigure(0, weight=1)

        self.combat_tab = CombatTab(
            combat_tab,
            get_character_fn=lambda: self.character_name.get().strip(),
            append_chat_fn=self._append_tagged,
            append_system_fn=self._append_system,
            set_status_fn=self._set_status,
            generate_response_fn=generate_response
        )
        self.combat_tab.grid(row=0, column=0, sticky="nsew")

        # Spell tab
        spell_tab_frame = self.tab_view.tab("✨ Spells")
        spell_tab_frame.grid_columnconfigure(0, weight=1)
        spell_tab_frame.grid_rowconfigure(0, weight=1)

        self.spell_tab = SpellTab(
            spell_tab_frame,
            get_character_fn=lambda: self.character_name.get().strip(),
            append_chat_fn=self._append_tagged,
            append_system_fn=self._append_system,
            set_status_fn=self._set_status,
            generate_response_fn=generate_response
        )
        self.spell_tab.grid(row=0, column=0, sticky="nsew")

        # Inventory tab
        inv_tab_frame = self.tab_view.tab("🎒 Inventory")
        inv_tab_frame.grid_columnconfigure(0, weight=1)
        inv_tab_frame.grid_rowconfigure(0, weight=1)

        self.inventory_tab = InventoryTab(
            inv_tab_frame,
            get_character_fn=lambda: self.character_name.get().strip(),
            append_system_fn=self._append_system,
            set_status_fn=self._set_status
        )
        self.inventory_tab.grid(row=0, column=0, sticky="nsew")

        # Relationship tab
        rel_tab_frame = self.tab_view.tab("🤝 Relations")
        rel_tab_frame.grid_columnconfigure(0, weight=1)
        rel_tab_frame.grid_rowconfigure(0, weight=1)

        self.relationship_tab = RelationshipTab(
            rel_tab_frame,
            get_character_fn=lambda: self.character_name.get().strip(),
            append_system_fn=self._append_system,
            set_status_fn=self._set_status
        )
        self.relationship_tab.grid(row=0, column=0, sticky="nsew")

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=260, corner_radius=8)
        self.sidebar.grid(
            row=2, column=2, sticky="nsew", padx=(4, 10), pady=5)
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.sidebar,
            text="Character Profile",
            font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=0, column=0, pady=(12, 4), padx=10)

        ctk.CTkFrame(
            self.sidebar, height=1, fg_color="#444"
        ).grid(row=1, column=0, sticky="ew", padx=10)

        self.profile_box = ctk.CTkTextbox(
            self.sidebar,
            font=ctk.CTkFont(size=12),
            wrap="word",
            state="disabled",
            fg_color="transparent"
        )
        self.profile_box.grid(
            row=2, column=0, sticky="nsew", padx=6, pady=6)
        self.sidebar.grid_rowconfigure(2, weight=1)

        ctk.CTkButton(
            self.sidebar,
            text="↻ Refresh", width=100, height=28,
            fg_color="#333", hover_color="#555",
            command=self._refresh_sidebar
        ).grid(row=3, column=0, pady=(0, 10))
       
        # HP tracker section
        ctk.CTkFrame(
            self.sidebar, height=1, fg_color="#444"
        ).grid(row=4, column=0, sticky="ew", padx=10, pady=(8, 4))

        ctk.CTkLabel(
            self.sidebar, text="HP Tracker",
            font=ctk.CTkFont(size=13, weight="bold")
        ).grid(row=5, column=0, pady=(4, 4))

        hp_row = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        hp_row.grid(row=6, column=0, sticky="ew", padx=8, pady=2)
        hp_row.grid_columnconfigure((0, 1, 2), weight=1)

        self.hp_current = ctk.CTkEntry(
            hp_row, placeholder_text="Cur",
            width=58, height=30,
            font=ctk.CTkFont(size=12)
        )
        self.hp_current.grid(row=0, column=0, padx=2)

        ctk.CTkLabel(
            hp_row, text="/",
            font=ctk.CTkFont(size=14)
        ).grid(row=0, column=1)

        self.hp_max = ctk.CTkEntry(
            hp_row, placeholder_text="Max",
            width=58, height=30,
            font=ctk.CTkFont(size=12)
        )
        self.hp_max.grid(row=0, column=2, padx=2)

        ctk.CTkButton(
            self.sidebar, text="Set HP",
            width=100, height=28,
            command=self._set_hp
        ).grid(row=7, column=0, pady=(4, 2))

        dmg_heal_row = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        dmg_heal_row.grid(row=8, column=0, sticky="ew", padx=8, pady=2)
        dmg_heal_row.grid_columnconfigure((0, 1), weight=1)

        self.dmg_amount = ctk.CTkEntry(
            dmg_heal_row, placeholder_text="Amt",
            width=60, height=28,
            font=ctk.CTkFont(size=12)
        )
        self.dmg_amount.grid(row=0, column=0, columnspan=2, pady=2)

        ctk.CTkButton(
            dmg_heal_row, text="⚔ Dmg",
            width=80, height=28,
            fg_color="#6a2a2a", hover_color="#8a3a3a",
            command=self._apply_damage
        ).grid(row=1, column=0, padx=2)

        ctk.CTkButton(
            dmg_heal_row, text="💚 Heal",
            width=80, height=28,
            fg_color="#2a5a2a", hover_color="#3a7a3a",
            command=self._apply_healing
        ).grid(row=1, column=1, padx=2)

        self.hp_label = ctk.CTkLabel(
            self.sidebar, text="HP: —",
            font=ctk.CTkFont(size=11),
            text_color="#aaaaaa"
        )
        self.hp_label.grid(row=9, column=0, pady=(4, 8))
        self._refresh_sidebar()

    def _build_input(self):
        input_frame = ctk.CTkFrame(self, fg_color="transparent")
        input_frame.grid(
            row=3, column=0, columnspan=3,
            sticky="ew", padx=10, pady=5)
        input_frame.grid_columnconfigure(0, weight=1)

        self.prompt_entry = ctk.CTkEntry(
            input_frame,
            placeholder_text="DM: Type your prompt here...",
            font=ctk.CTkFont(size=13),
            height=40
        )
        self.prompt_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.prompt_entry.bind("<Return>", lambda e: self._send_prompt())

        ctk.CTkButton(
            input_frame,
            text="Send ▶", width=100, height=40,
            command=self._send_prompt
        ).grid(row=0, column=1, padx=(0, 8))

        self.agentic_mode = ctk.BooleanVar(value=False)
        self.agentic_btn = ctk.CTkCheckBox(
            input_frame,
            text="🤖 Agentic",
            variable=self.agentic_mode,
            font=ctk.CTkFont(size=12),
            command=self._toggle_agentic
        )
        self.agentic_btn.grid(row=0, column=2, padx=(0, 8))

        self.passive_checks = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            input_frame,
            text="👁️ Passive",
            variable=self.passive_checks,
            font=ctk.CTkFont(size=12),
            command=self._toggle_passive
        ).grid(row=0, column=3, padx=(0, 8))

    def _build_status(self):
        self.status_var = ctk.StringVar(value="Ready.")
        ctk.CTkLabel(
            self,
            textvariable=self.status_var,
            font=ctk.CTkFont(size=11),
            text_color="gray"
        ).grid(row=4, column=0, columnspan=3,
               sticky="w", padx=14, pady=(0, 8))

    # ── Party Panel ────────────────────────────────────────
    def _refresh_party_panel(self):
        for widget in self.party_list_frame.winfo_children():
            widget.destroy()

        party = load_party()
        if not party:
            ctk.CTkLabel(
                self.party_list_frame,
                text="No party members.\nAdd one below.",
                font=ctk.CTkFont(size=11),
                text_color="gray"
            ).pack(pady=10)
            return

        status_list = get_party_status()
        for i, member in enumerate(status_list):
            color = PLAYER_COLORS[i % len(PLAYER_COLORS)]
            self._build_party_member_row(member, i, color)

    def _build_party_member_row(self, member: dict, index: int, color: str):
        row = ctk.CTkFrame(
            self.party_list_frame, corner_radius=6, fg_color="#2a2a3a")
        row.pack(fill="x", padx=4, pady=3)
        row.grid_columnconfigure(0, weight=1)

        name_label = ctk.CTkLabel(
            row,
            text=member["name"],
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color=color,
            cursor="hand2"
        )
        name_label.grid(row=0, column=0, sticky="w", padx=8, pady=(6, 0))
        name_label.bind(
            "<Button-1>",
            lambda e, n=member["name"]: self._select_character(n)
        )

        details = f"{member['class']}  |  {member['play_style']}"
        ctk.CTkLabel(
            row,
            text=details,
            font=ctk.CTkFont(size=10),
            text_color="#888888"
        ).grid(row=1, column=0, sticky="w", padx=8, pady=(0, 4))

        icons = (
            ("P" if member["has_profile"] else "·", "#88ffaa", "#555"),
            ("S" if member["has_sheet"]  else "·", "#ffdd88", "#555"),
        )
        for j, (icon, active_color, inactive_color) in enumerate(icons):
            has = member["has_profile"] if j == 0 else member["has_sheet"]
            ctk.CTkLabel(
                row,
                text=icon,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=active_color if has else inactive_color,
                width=18
            ).grid(row=0, column=j + 1, padx=(0, 4), pady=(6, 0))

        ctk.CTkButton(
            row,
            text="✕", width=22, height=22,
            fg_color="#553333", hover_color="#772222",
            font=ctk.CTkFont(size=10),
            command=lambda n=member["name"]: self._remove_party_member(n)
        ).grid(row=0, column=3, padx=(0, 6), pady=(4, 0))

    def _add_party_member(self):
        name = self.new_char_entry.get().strip()
        if not name:
            return
        self.new_char_entry.delete(0, "end")
        add_character(name)
        self._append_system(f"➕ Added '{name}' to party.")
        self._refresh_party_panel()

    def _remove_party_member(self, name: str):
        remove_character(name)
        self._append_system(f"➖ Removed '{name}' from party.")
        self._refresh_party_panel()

    def _prompt_all(self):
        prompt = self.prompt_entry.get().strip()
        if not prompt:
            self._append_system("⚠️  Type a prompt first, then click Prompt All.")
            return
        self.prompt_entry.delete(0, "end")
        self._append_tagged(f"\nDM:\n{prompt}\n", "dm")

        def task():
            self._set_status("Generating responses for all party members...")
            try:
                if self.agentic_mode.get():
                    from core.ai.decision_engine import generate_agentic_response
                    responses = []
                    party = load_party()
                    for name in party:
                        try:
                            reply = generate_agentic_response(name, prompt)
                            responses.append({"name": name, "response": reply})
                        except Exception as e:
                            responses.append(
                                {"name": name, "response": f"[Error: {e}]"})
                else:
                    responses = generate_party_responses(prompt)

                for i, r in enumerate(responses):
                    tag = f"player_{i % len(PLAYER_COLORS)}"
                    self._append_tagged(
                        f"\n{r['name']}:\n{r['response']}\n", tag)
                self._set_status("Ready.")
                self.after(0, self._refresh_party_panel)
            except Exception as e:
                self._append_tagged(f"❌ Error: {e}\n", "error")
                self._set_status("Error.")

        threading.Thread(target=task, daemon=True).start()

    # ── Sidebar ────────────────────────────────────────────
    def _select_character(self, name: str):
        self.character_name.set(name)
        self._refresh_sidebar()
        self._update_hp_label(name)
        self._append_system(f"🎯 Active character switched to: {name}")
        if hasattr(self, 'relationship_tab'):
            self.after(0, self.relationship_tab.refresh)

    def _refresh_sidebar(self):
        character = self.character_name.get().strip()
        profile = load_personality_profile(character)
        sheet = load_character_sheet(character)
        lines = []

        if profile and "play_style" in profile:
            lines += [
                f"Name:     {profile.get('character_name', character)}",
                f"Style:    {profile.get('play_style', '—')}",
                f"Social:   {profile.get('social_approach', '—')}",
                f"Tendency: {profile.get('decision_tendency', '—')}",
                "", "Traits:",
            ]
            for t in profile.get("key_traits", []):
                lines.append(f"  • {t}")
            lines += ["", "Summary:", profile.get("summary", "—")]
        else:
            lines.append(
                "No personality profile.\nLoad a log and\nbuild personality.")

        if sheet:
            lines += [
                "", "── Sheet ──────────────",
                f"Class:  {sheet.get('class', '—')}",
                f"Species: {sheet.get('species') or sheet.get('race', '—')}",
                f"Level:  {sheet.get('level', '—')}",
                f"BG:     {sheet.get('background', '—')}",
                "", "Ability Scores:",
            ]
            for ability, score in sheet.get("ability_scores", {}).items():
                lines.append(f"  {ability[:3]}: {score}")
        else:
            lines += ["", "No character sheet."]

        self.profile_box.configure(state="normal")
        self.profile_box.delete("1.0", "end")
        self.profile_box.insert("end", "\n".join(lines))
        self.profile_box.configure(state="disabled")

    # ── Actions ────────────────────────────────────────────
    def _load_log(self):
        path = filedialog.askopenfilename(
            title="Select Session Log",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if not path:
            return

        def task():
            try:
                self._set_status("Parsing session log...")

                # Copy log into data/logs/ so updater can track it
                import shutil
                src = Path(path)
                dst = Path("data/logs") / src.name
                if src.resolve() != dst.resolve():
                    shutil.copy2(src, dst)
                    print(f"[log] Copied '{src.name}' to data/logs/")

                session = parse_session_log(str(dst))
                save_parsed_session(session)
                character = self.character_name.get().strip()
                store_utterances(session, character)
                self._append_system(
                    f"✅ Loaded '{path}'\n"
                    f"   Speakers: {session['speakers']}\n"
                    f"   Utterances: {session['total_utterances']}\n"
                    f"   Memories stored for: {character}"
                )
                self._set_status("Session log loaded.")
            except Exception as e:
                self._append_tagged(f"❌ Error: {e}\n", "error")
                self._set_status("Error.")

        threading.Thread(target=task, daemon=True).start()

    def _build_personality(self):
        def task():
            character = self.character_name.get().strip()
            self._set_status(f"Building personality for {character}...")
            self._append_system(f"🧠 Analyzing memories for {character}...")
            try:
                profile = build_personality_profile(character)
                if not profile:
                    self._append_system(
                        "❌ No memories found. Load a session log first.")
                    return
                save_personality_profile(profile)
                self._append_system(
                    f"✅ Personality built for {character}:\n"
                    f"   Style:    {profile.get('play_style', '?')}\n"
                    f"   Social:   {profile.get('social_approach', '?')}\n"
                    f"   Tendency: {profile.get('decision_tendency', '?')}\n"
                    f"   Traits:   {', '.join(profile.get('key_traits', []))}"
                )
                self._set_status("Personality built.")
                self.after(0, self._refresh_sidebar)
                self.after(0, self._refresh_party_panel)
            except Exception as e:
                self._append_tagged(f"❌ Error: {e}\n", "error")
                self._set_status("Error.")

        threading.Thread(target=task, daemon=True).start()

    def _update_replicant(self):
        def task():
            character = self.character_name.get().strip()
            self._set_status(f"Running full update for {character}...")
            self._append_system(f"🔄 Starting update pipeline for {character}...")
            try:
                from core.memory.updater import full_update
                summary = full_update(character)
                self._append_system(
                    f"✅ Update complete:\n"
                    f"   New logs ingested: {summary['new_logs_ingested']}\n"
                    f"   Total memories:    {summary['total_memories']}\n"
                    f"   Profile updated:   {summary['profile_updated']}"
                )
                self._set_status("Update complete.")
                self.after(0, self._refresh_sidebar)
                self.after(0, self._refresh_party_panel)
            except Exception as e:
                self._append_tagged(f"❌ Update error: {e}\n", "error")
                self._set_status("Error.")

        threading.Thread(target=task, daemon=True).start()

    def _load_character_sheet(self):
        path = filedialog.askopenfilename(
            title="Select D&D Beyond Character Sheet PDF",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if not path:
            return

        def task():
            try:
                self._set_status("Parsing character sheet PDF...")
                from core.parser.pdf_parser import (
                    parse_character_sheet, save_character_sheet)
                sheet = parse_character_sheet(path)
                save_character_sheet(sheet)
                scores = sheet.get("ability_scores", {})
                score_str = "  ".join(
                    f"{k[:3]}: {v}" for k, v in scores.items()
                ) or "Not detected"
                self._append_system(
                    f"📜 Sheet parsed:\n"
                    f"   Name:  {sheet.get('name', 'Not detected')}\n"
                    f"   Class: {sheet.get('class', 'Not detected')}\n"
                    f"   Species: {sheet.get('species') or sheet.get('race', 'Not detected')}\n"                    f"   Level: {sheet.get('level', 'Not detected')}\n"
                    f"   Scores: {score_str}"
                )
                self._set_status("Character sheet loaded.")
                self.after(0, self._refresh_sidebar)
                self.after(0, self._refresh_party_panel)
            except Exception as e:
                self._append_tagged(f"❌ PDF error: {e}\n", "error")
                self._set_status("Error.")

        threading.Thread(target=task, daemon=True).start()

    def _new_scene(self):
        character = self.character_name.get().strip()
        clear_history(character)
        self._append_system(
            f"🎬 New scene. History cleared for {character}.")
        self._set_status("New scene started.")

    def _send_prompt(self):
        prompt = self.prompt_entry.get().strip()
        if not prompt:
            return
        self.prompt_entry.delete(0, "end")
        character = self.character_name.get().strip()

        party = load_party()
        color_index = party.index(character) if character in party else 0
        player_tag = f"player_{color_index % len(PLAYER_COLORS)}"

        self._append_tagged(f"\nDM:\n{prompt}\n", "dm")

        def task():
            self._set_status(f"Generating response for {character}...")
            try:
                passive = self.passive_checks.get()
                if self.agentic_mode.get():
                    from core.ai.decision_engine import generate_agentic_response
                    response = generate_agentic_response(
                        character, prompt, use_passive=passive)
                else:
                    response = generate_response(
                        character, prompt, use_passive=passive)
                self._append_tagged(
                    f"\n{character}:\n{response}\n", player_tag)
                self._set_status("Ready.")
                if hasattr(self, 'inventory_tab'):
                    self.after(0, self.inventory_tab.refresh)
                if hasattr(self, 'spell_tab'):
                    self.after(0, self.spell_tab.refresh)
            except Exception as e:
                self._append_tagged(f"❌ Error: {e}\n", "error")
                self._set_status("Error.")

        threading.Thread(target=task, daemon=True).start()
    
    def _export_session(self):
        from core.parser.session_exporter import export_chat_log

        # Get full chat box content
        self.chat_box.configure(state="normal")
        content = self.chat_box.get("1.0", "end").strip()
        self.chat_box.configure(state="disabled")

        if not content:
            self._append_system("⚠️  Nothing to export. Chat is empty.")
            return

        try:
            path = export_chat_log(content)
            self._append_system(
                f"💾 Session exported to:\n   {path}\n"
                f"   You can re-ingest this file using 'Load Session Log'."
            )
            self._set_status("Session exported.")
        except Exception as e:
            self._append_tagged(f"❌ Export error: {e}\n", "error")
            self._set_status("Export failed.")
    
    def _set_hp(self):
        character = self.character_name.get().strip()
        try:
            current = int(self.hp_current.get().strip())
            maximum = int(self.hp_max.get().strip())
            set_hp(character, current, maximum)
            self._update_hp_label(character)
            self._append_system(
                f"❤️  HP set for {character}: {current}/{maximum}")
        except ValueError:
            self._append_system("⚠️  Enter valid numbers for HP.")

    def _apply_damage(self):
        character = self.character_name.get().strip()
        try:
            amount = int(self.dmg_amount.get().strip())
            entry = apply_damage(character, amount)
            self._update_hp_label(character)
            self._append_system(
                f"⚔️  {character} took {amount} damage: "
                f"{entry['current']}/{entry['maximum']} HP")
            self.dmg_amount.delete(0, "end")
        except ValueError:
            self._append_system("⚠️  Enter a valid damage amount.")

    def _apply_healing(self):
        character = self.character_name.get().strip()
        try:
            amount = int(self.dmg_amount.get().strip())
            entry = apply_healing(character, amount)
            self._update_hp_label(character)
            self._append_system(
                f"💚 {character} healed {amount}: "
                f"{entry['current']}/{entry['maximum']} HP")
            self.dmg_amount.delete(0, "end")
        except ValueError:
            self._append_system("⚠️  Enter a valid healing amount.")

    def _update_hp_label(self, character: str):
        hp = get_hp(character)
        if hp:
            pct = hp["current"] / hp["maximum"] if hp["maximum"] > 0 else 0
            if pct <= 0.25:
                color = "#ff4444"
            elif pct <= 0.50:
                color = "#ffaa44"
            else:
                color = "#88ff88"
            self.hp_label.configure(
                text=f"HP: {hp['current']}/{hp['maximum']}",
                text_color=color
            )
        else:
            self.hp_label.configure(text="HP: —", text_color="#aaaaaa")

    # ── Chat Helpers ───────────────────────────────────────
    def _append_tagged(self, text: str, tag: str):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", text, tag)
        self.chat_box.configure(state="disabled")
        self.chat_box.see("end")

    def _append_system(self, text: str):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"\n[system] {text}\n", "system")
        self.chat_box.configure(state="disabled")
        self.chat_box.see("end")

    def _clear_chat(self):
        self.chat_box.configure(state="normal")
        self.chat_box.delete("1.0", "end")
        self.chat_box.configure(state="disabled")

    def _set_status(self, msg: str):
        self.status_var.set(msg)

    def _open_lore_manager(self):
        from core.memory.lore_store import (
            add_lore_entry, get_all_lore_entries, delete_lore_entry)

        win = ctk.CTkToplevel(self)
        win.title("World Lore Manager")
        win.geometry("640x560")
        win.grab_set()
        win.grid_columnconfigure(0, weight=1)
        win.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            win, text="📖 World Lore Manager",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, pady=(14, 6), padx=16, sticky="w")

        # Input area
        input_frame = ctk.CTkFrame(win, fg_color="transparent")
        input_frame.grid(row=1, column=0, sticky="ew", padx=14, pady=4)
        input_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(input_frame, text="Title:").grid(
            row=0, column=0, sticky="w", padx=(0, 8))
        title_entry = ctk.CTkEntry(input_frame, width=220)
        title_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8))

        categories = ["general", "npc", "location", "faction", "item", "history"]
        cat_var = ctk.StringVar(value="general")
        cat_menu = ctk.CTkOptionMenu(
            input_frame, variable=cat_var,
            values=categories, width=110)
        cat_menu.grid(row=0, column=2)

        ctk.CTkLabel(input_frame, text="Content:").grid(
            row=1, column=0, sticky="nw", padx=(0, 8), pady=(6, 0))
        content_box = ctk.CTkTextbox(input_frame, height=80)
        content_box.grid(
            row=1, column=1, columnspan=2,
            sticky="ew", pady=(6, 0))

        def save_entry():
            title = title_entry.get().strip()
            content = content_box.get("1.0", "end").strip()
            if not title or not content:
                return
            add_lore_entry(title, content, cat_var.get())
            title_entry.delete(0, "end")
            content_box.delete("1.0", "end")
            refresh_list()
            self._append_system(
                f"📖 Lore added: '{title}' [{cat_var.get()}]")

        ctk.CTkButton(
            win, text="➕ Add Lore Entry",
            command=save_entry
        ).grid(row=2, column=0, pady=6)

        # Lore list
        ctk.CTkFrame(win, height=1, fg_color="#444").grid(
            row=3, column=0, sticky="ew", padx=14)

        scroll = ctk.CTkScrollableFrame(win, fg_color="transparent")
        scroll.grid(row=4, column=0, sticky="nsew", padx=14, pady=6)
        win.grid_rowconfigure(4, weight=1)
        scroll.grid_columnconfigure(0, weight=1)

        def refresh_list():
            for w in scroll.winfo_children():
                w.destroy()
            entries = get_all_lore_entries()
            if not entries:
                ctk.CTkLabel(
                    scroll, text="No lore entries yet.",
                    text_color="gray"
                ).pack(pady=10)
                return
            for entry in reversed(entries):
                row = ctk.CTkFrame(scroll, corner_radius=6, fg_color="#2a2a3a")
                row.pack(fill="x", pady=3)
                row.grid_columnconfigure(0, weight=1)

                ctk.CTkLabel(
                    row,
                    text=f"[{entry['category']}]  {entry['title']}",
                    font=ctk.CTkFont(size=12, weight="bold"),
                    anchor="w"
                ).grid(row=0, column=0, sticky="w", padx=10, pady=(6, 0))

                ctk.CTkLabel(
                    row,
                    text=entry["content"][:120] + (
                        "..." if len(entry["content"]) > 120 else ""),
                    font=ctk.CTkFont(size=11),
                    text_color="#aaaaaa",
                    anchor="w",
                    wraplength=460
                ).grid(row=1, column=0, sticky="w", padx=10, pady=(0, 6))

                ctk.CTkButton(
                    row, text="✕", width=24, height=24,
                    fg_color="#553333", hover_color="#772222",
                    font=ctk.CTkFont(size=10),
                    command=lambda uid=entry["id"]: (
                        delete_lore_entry(uid), refresh_list())
                ).grid(row=0, column=1, padx=8, pady=(6, 0))

        refresh_list()

    def _toggle_agentic(self):
        state = self.agentic_mode.get()
        self._append_system(
            f"🤖 Agentic mode {'ENABLED — AI will choose its own actions' if state else 'DISABLED — AI reacts to prompts only'}."
        )

    def _toggle_passive(self):
        state = self.passive_checks.get()
        self._append_system(
            f"👁️ Passive checks "
            f"{'ENABLED' if state else 'DISABLED'}."
        )
    
    def _open_model_settings(self):
        from core.ai.model_config import (
            load_config, set_model, get_available_models)

        win = ctk.CTkToplevel(self)
        win.title("Model Settings")
        win.geometry("500x420")
        win.grab_set()
        win.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            win, text="⚙️  Model Settings",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, pady=(16, 8), padx=20, sticky="w")

        ctk.CTkLabel(
            win,
            text="Configure which Ollama models to use for each role.",
            font=ctk.CTkFont(size=12),
            text_color="#aaaaaa"
        ).grid(row=1, column=0, padx=20, sticky="w")

        # Fetch available models
        available = get_available_models()
        config    = load_config()

        frame = ctk.CTkFrame(win, corner_radius=8)
        frame.grid(row=2, column=0, sticky="ew", padx=20, pady=16)
        frame.grid_columnconfigure(1, weight=1)

        roles = [
            ("narrative",  "🗣️  Narrative Model",
             "Used for character responses and roleplay",
             config.get("narrative_model", "llama3")),
            ("decision",   "🤖 Decision Model",
             "Used for action selection (faster = better)",
             config.get("decision_model", "llama3.2:3b")),
            ("embedding",  "🧠 Embedding Model",
             "Used for memory and lore retrieval",
             config.get("embedding_model", "nomic-embed-text")),
        ]

        dropdowns = {}
        for i, (role, label, desc, current) in enumerate(roles):
            ctk.CTkLabel(
                frame, text=label,
                font=ctk.CTkFont(size=13, weight="bold")
            ).grid(row=i*2, column=0, columnspan=2,
                   sticky="w", padx=12, pady=(12, 0))

            ctk.CTkLabel(
                frame, text=desc,
                font=ctk.CTkFont(size=11),
                text_color="#888888"
            ).grid(row=i*2, column=1, sticky="e", padx=12, pady=(12, 0))

            var = ctk.StringVar(value=current)
            dropdown = ctk.CTkOptionMenu(
                frame,
                variable=var,
                values=available if available else [current],
                width=280
            )
            dropdown.grid(row=i*2+1, column=0, columnspan=2,
                          sticky="ew", padx=12, pady=(4, 8))
            dropdowns[role] = var

        def save_settings():
            for role, var in dropdowns.items():
                set_model(role, var.get())
            self._append_system(
                f"⚙️  Model settings saved:\n"
                f"   Narrative: {dropdowns['narrative'].get()}\n"
                f"   Decision:  {dropdowns['decision'].get()}\n"
                f"   Embedding: {dropdowns['embedding'].get()}"
            )
            win.destroy()

        ctk.CTkButton(
            win, text="💾 Save Settings",
            width=160, height=36,
            command=save_settings
        ).grid(row=3, column=0, pady=12)

        # Current model info
        info_frame = ctk.CTkFrame(win, corner_radius=8, fg_color="#1a1a2a")
        info_frame.grid(row=4, column=0, sticky="ew", padx=20, pady=(0, 16))

        ctk.CTkLabel(
            info_frame,
            text=f"Available models: {len(available)}\n" +
                 "\n".join(f"  • {m}" for m in available[:8]),
            font=ctk.CTkFont(size=11),
            text_color="#888888",
            justify="left"
        ).pack(padx=12, pady=10, anchor="w")

def launch():
    app = ReplicantApp()
    app.mainloop()