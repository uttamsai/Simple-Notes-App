import customtkinter as ctk
import json
import os
from Note.Note_Functions import NOTES_ROOT

TAGS_FILE = os.path.join(NOTES_ROOT, "tags.json")

# Colors
DEFAULT_BTN = "#292929"
DEFAULT_BTN_DISABLED = "#1e1e1e"
HOVER_BTN = "#232323"
AUX_BTN = "#3a3a3a"
SELECTED_BTN = "#4444aa"  # highlight color

def add_tag(self):
    t = self.entry.get().strip()
    if not t:
        return
    if any(t.lower() == k.lower() for k in self.tags.keys()):
        return
    self.tags[t] = []
    self.entry.delete(0, "end")
    save_tags(self)
    render(self)

def add_subtag(self, parent, row):
    real = next((k for k in self.tags.keys() if k.lower() == str(parent).lower()), None)
    if real is None:
        return
    w = getattr(self, "_inline_input", None)
    try:
        if w and w.winfo_exists():
            w.destroy()
    except Exception:
        pass
    wrap = ctk.CTkFrame(self.list_frame, fg_color="transparent")
    self._inline_input = wrap
    wrap.pack(fill="x", padx=(40, 0), pady=(4, 6), after=row)
    entry = ctk.CTkEntry(wrap, placeholder_text=f"Sub-tag for '{real}'")
    entry.pack(side="left", anchor="w", fill="x", expand=True)

    def submit():
        s = entry.get().strip()
        if not s:
            return
        existing = self.tags.get(real, [])
        if any(s.lower() == e.lower() for e in existing):
            wrap.destroy()
            return
        existing.append(s)
        self.tags[real] = existing
        save_tags(self)
        if hasattr(self, "_expanded"):
            self._expanded.add(real)
        render(self)

    add_button = ctk.CTkButton(wrap, text="Add", width=90, fg_color=AUX_BTN, hover_color=HOVER_BTN, command=submit)
    add_button.pack(side="left", padx=(6, 0))
    cancel_button = ctk.CTkButton(wrap, text="X", width=30, fg_color=AUX_BTN, hover_color=HOVER_BTN, command=wrap.destroy)
    cancel_button.pack(side="left", padx=(5, 6))
    entry.bind("<Return>", lambda _e: submit())
    entry.focus()

def delete_tag(self, t, sub=None):
    if sub is not None:
        parent = next((k for k in self.tags.keys() if k.lower() == str(t).lower()), None)
        if parent is None:
            return
        self.tags[parent] = [s for s in self.tags.get(parent, []) if s.lower() != str(sub).lower()]
        if hasattr(self, "_expanded") and not self.tags[parent]:
            self._expanded.discard(parent)
        # clear selection if it was the deleted subtag
        if self.selected == (parent, sub):
            self.selected = None
    else:
        real = next((k for k in self.tags.keys() if k.lower() == str(t).lower()), None)
        if real is not None:
            self.tags.pop(real, None)
            if hasattr(self, "_expanded"):
                self._expanded.discard(real)
            # clear selection if it was the deleted tag or a subtag under it
            if self.selected == real or (isinstance(self.selected, tuple) and self.selected[0] == real):
                self.selected = None
    save_tags(self)
    render(self)

def load_tags(self):
    if not os.path.exists(TAGS_FILE):
        self.tags = {}
        return
    try:
        with open(TAGS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            tags = {str(t).strip(): [] for t in data if str(t).strip()}
            self.tags = {k: v for k, v in tags.items() if k}
            return
        if isinstance(data, dict):
            fixed = {}
            for k, v in data.items():
                key = str(k).strip()
                if not key or key.lower() in (kk.lower() for kk in fixed):
                    continue
                subs = []
                if isinstance(v, list):
                    for s in v:
                        s = str(s).strip()
                        if s and s.lower() not in (ss.lower() for ss in subs):
                            subs.append(s)
                fixed[key] = subs
            self.tags = fixed
        else:
            self.tags = {}
    except Exception:
        self.tags = {}

def save_tags(self):
    try:
        with open(TAGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.tags, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def _color_button_selected(widget, selected=True):
    try:
        widget.configure(fg_color=SELECTED_BTN if selected else DEFAULT_BTN)
    except Exception:
        pass

def select_tag(self, selection):
    # selection: "Tag" or ("Tag", "Subtag")
    self.selected = selection
    self.on_select(selection)
    render(self)

def toggle_dropdown(self, tag, dropdown_button, dropdown_wrap, subtags, row):
    visible = getattr(dropdown_wrap, "_visible", False)
    if visible:
        for w in dropdown_wrap.winfo_children():
            w.destroy()
        dropdown_wrap.pack_forget()
        dropdown_wrap._visible = False
        dropdown_button.configure(text="+")
        if hasattr(self, "_expanded"):
            self._expanded.discard(tag)
        return

    indent = ctk.CTkFrame(dropdown_wrap, fg_color="transparent")
    indent.pack(fill="x", padx=(34, 0), pady=(4, 6))
    for s in sorted(subtags, key=str.lower):
        sub_row = ctk.CTkFrame(indent, fg_color="transparent")
        sub_row.pack(fill="x", pady=3)
        sub_tag_button = ctk.CTkButton(
            sub_row,
            text=f"• {s}",
            anchor="w",
            corner_radius=10,
            fg_color=DEFAULT_BTN,
            hover_color=HOVER_BTN,
            height=28,
            command=lambda st=s, pt=tag: select_tag(self, (pt, st))
        )
        sub_tag_button.pack(side="left", fill="x", expand=True)

        # apply selected color if this subtag is the selection
        is_selected_sub = self.selected == (tag, s)
        _color_button_selected(sub_tag_button, is_selected_sub)

        delete_button = ctk.CTkButton(
            sub_row,
            text="X",
            width=28,
            fg_color=AUX_BTN,
            hover_color=HOVER_BTN,
            command=lambda st=s, pt=tag: self.delete_tag(pt, sub=st)
        )
        delete_button.pack(side="right", padx=6)

    dropdown_wrap.pack(fill="x", padx=(6, 0), after=row)
    dropdown_wrap._visible = True
    dropdown_button.configure(text="-")
    if hasattr(self, "_expanded"):
        self._expanded.add(tag)

def render(self):
    # clear the scrollable list first
    for w in self.list_frame.winfo_children():
        w.destroy()

    # keep "All Notes" visually highlighted
    if hasattr(self, "all_notes_btn"):
        _color_button_selected(self.all_notes_btn, self.selected == "All Notes")

    for tag in sorted(self.tags.keys(), key=str.lower):
        row = ctk.CTkFrame(self.list_frame, fg_color="transparent")
        row.pack(fill="x", pady=2)

        dropdown_button = ctk.CTkButton(row, text="+", width=28, hover_color=HOVER_BTN, fg_color=AUX_BTN)
        dropdown_button.pack(side="left", padx=6)

        subtags = self.tags.get(tag, [])
        dropdown_wrap = ctk.CTkFrame(self.list_frame, fg_color="transparent")  # always create

        if subtags:
            dropdown_button.configure(
                command=lambda t=tag, b=dropdown_button, w=dropdown_wrap, s=subtags, r=row:
                    self.toggle_dropdown(t, b, w, s, r)
            )
        else:
            dropdown_button.configure(state="disabled", fg_color=DEFAULT_BTN_DISABLED)

        selection_button = ctk.CTkButton(
            row,
            text=tag,
            corner_radius=8,
            fg_color=DEFAULT_BTN,
            hover_color=HOVER_BTN,
            anchor="w",
            command=lambda t=tag: select_tag(self, t)
        )
        selection_button.pack(side="left", fill="x", expand=True)

        # parent highlighted if selected itself, or if a subtag under it is selected
        is_selected_parent = (self.selected == tag) or (isinstance(self.selected, tuple) and self.selected[0] == tag)
        _color_button_selected(selection_button, is_selected_parent)

        sub_tag_button = ctk.CTkButton(
            row,
            text="Add Sub-Tag",
            width=60,
            fg_color=AUX_BTN,
            hover_color=HOVER_BTN,
            command=lambda t=tag, r=row: self.add_subtag(t, r)
        )
        sub_tag_button.pack(side="left", padx=(6, 0))

        delete_button = ctk.CTkButton(
            row,
            text="X",
            width=30,
            fg_color=AUX_BTN,
            hover_color=HOVER_BTN,
            command=lambda t=tag: self.delete_tag(t)
        )
        delete_button.pack(side="left", padx=6)

        # Auto reopen if this parent was expanded before
        if subtags and hasattr(self, "_expanded") and tag in self._expanded:
            self.toggle_dropdown(tag, dropdown_button, dropdown_wrap, subtags, row)
