# gui/relationship_tab.py

import customtkinter as ctk
from core.memory.relationship_tracker import (
    get_character_relationships, add_relationship,
    remove_relationship, get_all_npcs
)

DISPOSITIONS = [
    "trusted_ally", "friendly", "neutral", "suspicious",
    "distrustful", "hostile", "feared", "indebted_to",
    "owes_favor", "romantic_interest", "mentor", "rival"
]

DISPOSITION_COLORS = {
    "trusted_ally":      "#44ff88",
    "friendly":          "#88ffaa",
    "neutral":           "#aaaaaa",
    "suspicious":        "#ffaa44",
    "distrustful":       "#ff8844",
    "hostile":           "#ff4444",
    "feared":            "#ff44aa",
    "indebted_to":       "#44aaff",
    "owes_favor":        "#aaffdd",
    "romantic_interest": "#ffaaff",
    "mentor":            "#ffdd44",
    "rival":             "#ff6644",
}

DISPOSITION_LABELS = {
    "trusted_ally":      "Trusted Ally",
    "friendly":          "Friendly",
    "neutral":           "Neutral",
    "suspicious":        "Suspicious",
    "distrustful":       "Distrustful",
    "hostile":           "Hostile",
    "feared":            "Feared",
    "indebted_to":       "Indebted To",
    "owes_favor":        "Owes Favor",
    "romantic_interest": "Romantic Interest",
    "mentor":            "Mentor",
    "rival":             "Rival",
}


class RelationshipTab(ctk.CTkFrame):
    def __init__(self, parent, get_character_fn,
                 append_system_fn, set_status_fn):
        super().__init__(parent, fg_color="transparent")
        self.get_character = get_character_fn
        self.append_system = append_system_fn
        self.set_status    = set_status_fn

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._build_ui()

    def _build_ui(self):
        self._build_header()
        self._build_relationship_list()
        self._build_add_relationship()

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="🤝 Relationships",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            header,
            text="Track NPC relationships — automatically injected into AI responses",
            font=ctk.CTkFont(size=11),
            text_color="#888888"
        ).grid(row=0, column=1, sticky="w", padx=10)

        ctk.CTkButton(
            header, text="↻ Refresh",
            width=90, height=28,
            fg_color="#333", hover_color="#555",
            command=self.refresh
        ).grid(row=0, column=2)

    def _build_relationship_list(self):
        self.rel_scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            label_text="Known NPCs")
        self.rel_scroll.grid(
            row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.rel_scroll.grid_columnconfigure(0, weight=1)

    def _build_add_relationship(self):
        add_frame = ctk.CTkFrame(self, corner_radius=8)
        add_frame.grid(
            row=2, column=0, sticky="ew", padx=10, pady=(4, 10))
        add_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            add_frame, text="NPC Name:",
            font=ctk.CTkFont(size=12)
        ).grid(row=0, column=0, padx=(10, 6), pady=(10, 4), sticky="w")

        self.npc_entry = ctk.CTkEntry(
            add_frame,
            placeholder_text="e.g. Captain Aldric",
            height=30, width=200
        )
        self.npc_entry.grid(row=0, column=1, sticky="ew",
                            padx=(0, 10), pady=(10, 4))

        ctk.CTkLabel(
            add_frame, text="Disposition:",
            font=ctk.CTkFont(size=12)
        ).grid(row=1, column=0, padx=(10, 6), pady=4, sticky="w")

        self.disposition_var = ctk.StringVar(value="neutral")
        ctk.CTkOptionMenu(
            add_frame,
            variable=self.disposition_var,
            values=[DISPOSITION_LABELS[d] for d in DISPOSITIONS],
            width=200,
            command=lambda v: self.disposition_var.set(
                next(k for k, lbl in DISPOSITION_LABELS.items()
                     if lbl == v))
        ).grid(row=1, column=1, sticky="w", padx=(0, 10), pady=4)

        ctk.CTkLabel(
            add_frame, text="Notes:",
            font=ctk.CTkFont(size=12)
        ).grid(row=2, column=0, padx=(10, 6), pady=4, sticky="nw")

        self.notes_entry = ctk.CTkEntry(
            add_frame,
            placeholder_text="e.g. secretly corrupt, saved my life, knows our secret...",
            height=30
        )
        self.notes_entry.grid(row=2, column=1, sticky="ew",
                              padx=(0, 10), pady=4)

        ctk.CTkButton(
            add_frame, text="➕ Add Relationship",
            width=160, height=32,
            command=self._add_relationship
        ).grid(row=3, column=0, columnspan=2, pady=(4, 10))

    def refresh(self):
        for w in self.rel_scroll.winfo_children():
            w.destroy()

        character     = self.get_character()
        relationships = get_character_relationships(character)

        if not relationships:
            ctk.CTkLabel(
                self.rel_scroll,
                text=(f"No relationships tracked for {character}.\n"
                      "Add NPCs below."),
                text_color="gray",
                font=ctk.CTkFont(size=12)
            ).pack(pady=20)
            return

        # Group by disposition category
        positive = [r for r in relationships
                    if r["disposition"] in
                    ["trusted_ally", "friendly", "indebted_to",
                     "owes_favor", "mentor", "romantic_interest"]]
        neutral  = [r for r in relationships
                    if r["disposition"] in ["neutral"]]
        negative = [r for r in relationships
                    if r["disposition"] in
                    ["suspicious", "distrustful", "hostile",
                     "feared", "rival"]]

        for group_label, group in [
            ("✅ Positive", positive),
            ("⚪ Neutral",  neutral),
            ("⚠️ Negative", negative),
        ]:
            if not group:
                continue
            ctk.CTkLabel(
                self.rel_scroll,
                text=group_label,
                font=ctk.CTkFont(size=12, weight="bold"),
                text_color="#aaaaaa"
            ).pack(anchor="w", padx=8, pady=(8, 2))

            for rel in group:
                self._build_rel_row(rel, character)

    def _build_rel_row(self, rel: dict, character: str):
        color = DISPOSITION_COLORS.get(rel["disposition"], "#aaaaaa")
        label = DISPOSITION_LABELS.get(rel["disposition"], rel["disposition"])

        row = ctk.CTkFrame(
            self.rel_scroll, corner_radius=6, fg_color="#2a2a3a")
        row.pack(fill="x", padx=4, pady=3)
        row.grid_columnconfigure(1, weight=1)

        # Color bar
        ctk.CTkFrame(
            row, width=4, corner_radius=2,
            fg_color=color
        ).grid(row=0, column=0, rowspan=2,
               sticky="ns", padx=(8, 6), pady=6)

        # NPC name
        ctk.CTkLabel(
            row,
            text=rel["npc_name"],
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w"
        ).grid(row=0, column=1, sticky="w", padx=(0, 8), pady=(6, 0))

        # Disposition + notes
        detail = label
        if rel.get("notes"):
            detail += f"  •  {rel['notes']}"

        ctk.CTkLabel(
            row,
            text=detail,
            font=ctk.CTkFont(size=11),
            text_color=color,
            anchor="w"
        ).grid(row=1, column=1, sticky="w", padx=(0, 8), pady=(0, 6))

        # First met
        if rel.get("first_met"):
            ctk.CTkLabel(
                row,
                text=f"Met: {rel['first_met']}",
                font=ctk.CTkFont(size=10),
                text_color="#555555"
            ).grid(row=0, column=2, padx=8, pady=(6, 0))

        # Edit disposition dropdown
        disp_var = ctk.StringVar(value=label)
        ctk.CTkOptionMenu(
            row,
            variable=disp_var,
            values=[DISPOSITION_LABELS[d] for d in DISPOSITIONS],
            width=150, height=26,
            command=lambda v, r=rel, c=character: self._update_disposition(
                c, r["npc_name"],
                next(k for k, lbl in DISPOSITION_LABELS.items() if lbl == v),
                r.get("notes", "")
            )
        ).grid(row=1, column=2, padx=8, pady=(0, 6))

        # Remove button
        ctk.CTkButton(
            row, text="✕",
            width=26, height=26,
            fg_color="#553333", hover_color="#772222",
            font=ctk.CTkFont(size=10),
            command=lambda n=rel["npc_name"], c=character: (
                remove_relationship(c, n),
                self.refresh(),
                self.append_system(f"🤝 Removed relationship: {n}")
            )
        ).grid(row=0, column=3, padx=(0, 8), pady=(6, 0))

    def _add_relationship(self):
        character = self.get_character()
        npc_name  = self.npc_entry.get().strip()
        if not npc_name:
            return

        disposition = self.disposition_var.get()
        notes       = self.notes_entry.get().strip()

        add_relationship(character, npc_name, disposition, notes)
        self.append_system(
            f"🤝 Added relationship for {character}:\n"
            f"   {npc_name} — {DISPOSITION_LABELS.get(disposition, disposition)}"
            + (f"\n   Notes: {notes}" if notes else "")
        )
        self.npc_entry.delete(0, "end")
        self.notes_entry.delete(0, "end")
        self.refresh()

    def _update_disposition(self, character: str, npc_name: str,
                             disposition: str, notes: str):
        add_relationship(character, npc_name, disposition, notes)
        self.append_system(
            f"🤝 Updated {npc_name}: "
            f"{DISPOSITION_LABELS.get(disposition, disposition)}")
        self.refresh()