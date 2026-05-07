# gui/inventory_tab.py

import customtkinter as ctk
from core.ai.inventory_tracker import (
    load_inventory, save_inventory, add_item, remove_item,
    update_currency, get_total_weight, get_carry_capacity
)


CURRENCY_COLORS = {
    "cp": "#b87333",  # copper
    "sp": "#aaaaaa",  # silver
    "ep": "#88ccaa",  # electrum
    "gp": "#ffdd44",  # gold
    "pp": "#ccaaff",  # platinum
}

CURRENCY_NAMES = {
    "cp": "Copper", "sp": "Silver",
    "ep": "Electrum", "gp": "Gold", "pp": "Platinum"
}


class InventoryTab(ctk.CTkFrame):
    def __init__(self, parent, get_character_fn,
                 append_system_fn, set_status_fn):
        super().__init__(parent, fg_color="transparent")
        self.get_character  = get_character_fn
        self.append_system  = append_system_fn
        self.set_status     = set_status_fn

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_ui()

    # ── UI ─────────────────────────────────────────────────
    def _build_ui(self):
        self._build_header()
        self._build_currency()
        self._build_item_list()
        self._build_add_item()

    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 4))
        header.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            header,
            text="🎒 Inventory",
            font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w")

        self.weight_label = ctk.CTkLabel(
            header, text="Weight: 0 / 0 lbs",
            font=ctk.CTkFont(size=12),
            text_color="#aaaaaa"
        )
        self.weight_label.grid(row=0, column=1, padx=10)

        ctk.CTkButton(
            header, text="↻ Refresh",
            width=90, height=28,
            fg_color="#333", hover_color="#555",
            command=self.refresh
        ).grid(row=0, column=2)

    def _build_currency(self):
        self.currency_frame = ctk.CTkFrame(self, corner_radius=8)
        self.currency_frame.grid(
            row=1, column=0, sticky="ew", padx=10, pady=4)

        ctk.CTkLabel(
            self.currency_frame,
            text="Currency",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor="w", padx=10, pady=(8, 4))

        self.currency_inner = ctk.CTkFrame(
            self.currency_frame, fg_color="transparent")
        self.currency_inner.pack(fill="x", padx=8, pady=(0, 8))

    def _build_item_list(self):
        self.item_scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent",
            label_text="Items")
        self.item_scroll.grid(
            row=2, column=0, sticky="nsew", padx=10, pady=4)
        self.item_scroll.grid_columnconfigure(0, weight=1)

    def _build_add_item(self):
        add_frame = ctk.CTkFrame(self, corner_radius=8)
        add_frame.grid(
            row=3, column=0, sticky="ew", padx=10, pady=(4, 10))
        add_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            add_frame, text="Add Item:",
            font=ctk.CTkFont(size=12)
        ).grid(row=0, column=0, padx=(10, 6), pady=8)

        self.item_name_entry = ctk.CTkEntry(
            add_frame,
            placeholder_text="Item name...",
            height=30, width=200
        )
        self.item_name_entry.grid(
            row=0, column=1, sticky="ew", padx=(0, 6), pady=8)

        ctk.CTkLabel(
            add_frame, text="Qty:",
            font=ctk.CTkFont(size=12)
        ).grid(row=0, column=2, padx=(0, 4))

        self.item_qty_entry = ctk.CTkEntry(
            add_frame, width=50, height=30,
            placeholder_text="1"
        )
        self.item_qty_entry.grid(row=0, column=3, padx=(0, 6))

        ctk.CTkLabel(
            add_frame, text="Wt(lb):",
            font=ctk.CTkFont(size=12)
        ).grid(row=0, column=4, padx=(0, 4))

        self.item_weight_entry = ctk.CTkEntry(
            add_frame, width=60, height=30,
            placeholder_text="auto"
        )
        self.item_weight_entry.grid(row=0, column=5, padx=(0, 6))

        ctk.CTkButton(
            add_frame, text="➕ Add",
            width=80, height=30,
            command=self._add_item
        ).grid(row=0, column=6, padx=(0, 10))

        self.item_name_entry.bind("<Return>", lambda e: self._add_item())

    # ── Refresh ────────────────────────────────────────────
    def refresh(self):
        character = self.get_character()
        inv = load_inventory(character)
        self._refresh_currency(character, inv)
        self._refresh_items(character, inv)
        self._refresh_weight(character, inv)

    def _refresh_weight(self, character: str, inv: dict):
        total  = get_total_weight(inv)
        cap    = get_carry_capacity(character)
        pct    = total / cap if cap > 0 else 0
        color  = ("#ff4444" if pct > 1.0
                  else "#ffaa44" if pct > 0.75
                  else "#aaaaaa")
        self.weight_label.configure(
            text=f"Weight: {total:.1f} / {cap:.0f} lbs",
            text_color=color
        )

    def _refresh_currency(self, character: str, inv: dict):
        for w in self.currency_inner.winfo_children():
            w.destroy()

        currency = inv.get("currency",
                           {"cp":0,"sp":0,"ep":0,"gp":0,"pp":0})

        for i, (code, name) in enumerate(CURRENCY_NAMES.items()):
            col_frame = ctk.CTkFrame(
                self.currency_inner, fg_color="#2a2a3a",
                corner_radius=6)
            col_frame.grid(row=0, column=i, padx=4, pady=4, sticky="ew")
            self.currency_inner.grid_columnconfigure(i, weight=1)

            ctk.CTkLabel(
                col_frame, text=name,
                font=ctk.CTkFont(size=10),
                text_color=CURRENCY_COLORS[code]
            ).pack(pady=(6, 0))

            ctk.CTkLabel(
                col_frame,
                text=str(currency.get(code, 0)),
                font=ctk.CTkFont(size=18, weight="bold"),
                text_color=CURRENCY_COLORS[code]
            ).pack()

            btn_row = ctk.CTkFrame(col_frame, fg_color="transparent")
            btn_row.pack(pady=(4, 6))

            ctk.CTkButton(
                btn_row, text="+",
                width=30, height=24,
                fg_color="#2a5a2a", hover_color="#3a7a3a",
                font=ctk.CTkFont(size=14),
                command=lambda c=code, ch=character:
                    self._adjust_currency(ch, c, +1)
            ).pack(side="left", padx=2)

            ctk.CTkButton(
                btn_row, text="−",
                width=30, height=24,
                fg_color="#5a2a2a", hover_color="#7a3a3a",
                font=ctk.CTkFont(size=14),
                command=lambda c=code, ch=character:
                    self._adjust_currency(ch, c, -1)
            ).pack(side="left", padx=2)

            # Bulk entry
            entry = ctk.CTkEntry(
                col_frame, width=60, height=24,
                placeholder_text="set"
            )
            entry.pack(pady=(0, 6))
            entry.bind(
                "<Return>",
                lambda e, c=code, ch=character, en=entry:
                    self._set_currency(ch, c, en)
            )

    def _refresh_items(self, character: str, inv: dict):
        for w in self.item_scroll.winfo_children():
            w.destroy()

        items = inv.get("items", [])
        if not items:
            ctk.CTkLabel(
                self.item_scroll,
                text="No items. Add some below.",
                text_color="gray",
                font=ctk.CTkFont(size=12)
            ).pack(pady=20)
            return

        # Header row
        hdr = ctk.CTkFrame(
            self.item_scroll, fg_color="transparent")
        hdr.pack(fill="x", padx=4, pady=(0, 2))
        hdr.grid_columnconfigure(0, weight=1)

        for col, (text, width) in enumerate([
            ("Item", 0), ("Qty", 50), ("Weight", 60), ("Notes", 100)
        ]):
            ctk.CTkLabel(
                hdr, text=text,
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color="#aaaaaa",
                width=width if width else 0,
                anchor="w"
            ).grid(row=0, column=col, sticky="w", padx=6)

        for item in items:
            self._build_item_row(item, character, inv)

    def _build_item_row(self, item: dict, character: str, inv: dict):
        row = ctk.CTkFrame(
            self.item_scroll, corner_radius=6, fg_color="#2a2a3a")
        row.pack(fill="x", padx=4, pady=2)
        row.grid_columnconfigure(0, weight=1)

        # Name
        ctk.CTkLabel(
            row,
            text=item["name"],
            font=ctk.CTkFont(size=13),
            anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=10, pady=6)

        # Qty
        ctk.CTkLabel(
            row,
            text=str(item["qty"]),
            font=ctk.CTkFont(size=13),
            width=40, anchor="center"
        ).grid(row=0, column=1, padx=4)

        # Weight
        ctk.CTkLabel(
            row,
            text=f"{item['weight'] * item['qty']:.1f}lb",
            font=ctk.CTkFont(size=11),
            text_color="#888888",
            width=55, anchor="center"
        ).grid(row=0, column=2, padx=4)

        # Notes
        ctk.CTkLabel(
            row,
            text=item.get("notes", ""),
            font=ctk.CTkFont(size=11),
            text_color="#888888",
            anchor="w"
        ).grid(row=0, column=3, sticky="w", padx=4)

        # Buttons
        btn_frame = ctk.CTkFrame(row, fg_color="transparent")
        btn_frame.grid(row=0, column=4, padx=(4, 8))

        ctk.CTkButton(
            btn_frame, text="+",
            width=28, height=26,
            fg_color="#2a5a2a", hover_color="#3a7a3a",
            font=ctk.CTkFont(size=13),
            command=lambda n=item["name"], c=character:
                (add_item(c, n, 1), self.refresh())
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            btn_frame, text="−",
            width=28, height=26,
            fg_color="#5a3a1a", hover_color="#7a5a2a",
            font=ctk.CTkFont(size=13),
            command=lambda n=item["name"], c=character:
                (remove_item(c, n, 1), self.refresh())
        ).pack(side="left", padx=2)

        ctk.CTkButton(
            btn_frame, text="🗑",
            width=28, height=26,
            fg_color="#553333", hover_color="#772222",
            font=ctk.CTkFont(size=11),
            command=lambda n=item["name"], q=item["qty"],
                           c=character:
                (remove_item(c, n, q), self.refresh())
        ).pack(side="left", padx=2)

    # ── Actions ────────────────────────────────────────────
    def _add_item(self):
        character = self.get_character()
        name = self.item_name_entry.get().strip()
        if not name:
            return

        try:
            qty = int(self.item_qty_entry.get().strip() or "1")
        except ValueError:
            qty = 1

        try:
            weight = float(self.item_weight_entry.get().strip() or "0")
        except ValueError:
            weight = 0.0

        self.item_name_entry.delete(0, "end")
        self.item_qty_entry.delete(0, "end")
        self.item_weight_entry.delete(0, "end")

        add_item(character, name, qty, weight)
        self.append_system(f"🎒 Added: {name} x{qty}")
        self.refresh()

    def _adjust_currency(self, character: str, code: str, amount: int):
        kwargs = {code: amount}
        update_currency(character, **kwargs)
        self.refresh()

    def _set_currency(self, character: str, code: str, entry):
        try:
            val = int(entry.get().strip())
        except ValueError:
            return
        entry.delete(0, "end")

        inv = load_inventory(character)
        inv["currency"][code] = max(0, val)
        save_inventory(character, inv)
        self.refresh()