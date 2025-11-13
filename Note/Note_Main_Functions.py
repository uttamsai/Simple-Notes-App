import customtkinter
import json
import os
import shutil
import uuid
from Note_Layout import NoteFrame
from Note_Functions import *
from datetime import datetime

NOTES_ROOT = "Notes_data"
os.makedirs(NOTES_ROOT, exist_ok=True)
TRASH_ROOT = os.path.join(NOTES_ROOT, "Trashed")
os.makedirs(TRASH_ROOT, exist_ok=True)

def _serialize_note(note: NoteFrame):
    # title & body
    body = note.note_input.get("1.0", "end").strip()
    title = body.splitlines()[0] if body else ""
    # tags
    tags = list(getattr(note, "selected_tags", []))
    # media paths
    media = [it.get("src") for it in getattr(note.gallery, "_items", []) if it.get("src")]

    return {
        "id": getattr(note, "note_id", None),
        "title": title,
        "body": body,
        "tags": tags,
        "media": [os.path.basename(it.get("src")) for it in getattr(note.gallery, "_items", []) if it.get("src")],
        "created_at": getattr(note, "note_created", None),
        "order": getattr(note, "note_order", None),
        "updated_at": datetime.now().isoformat(timespec="seconds"),
        "pinned": bool(getattr(note, "pinned_var", None).get() if hasattr(note, "pinned_var") else getattr(note, "pinned", False)),  # ← ADD
    }

def _on_note_change(grid, nf, reason=None):
    if isinstance(reason, str) and reason.startswith("media"):
        gal = getattr(nf, "gallery", None)
        if gal is not None:
            cnt = len(getattr(gal, "_items", []))
            prev = getattr(gal, "_last_count", cnt)
            gal._last_count = cnt
            edge = ((cnt == 0) != (prev == 0))  
            if edge:
                _move_between_sections(grid, nf)
                grid._card_w = None
                grid._last_len = None
                grid._last_cols = None
                schedule_relayout(grid, delay=80)
        return  

    if reason in ("pin", "section", "title", "added", "deleted", "archived", "tags"):
        _move_between_sections(grid, nf)
        grid._card_w = None
        grid._last_len = None
        grid._last_cols = None
        schedule_relayout(grid, delay=80)

def save_all_notes(grid):
    # gather both sections
    items = []
    items.extend(getattr(grid, "_items_pinned", []))
    items.extend(getattr(grid, "_items", []))

    for n in items:
        note_id = getattr(n, "note_id", None)
        note_dir = getattr(n, "note_dir", None)
        if not note_id or not note_dir:
            # assign IDs/dirs for notes that don't have them yet (works for pinned too)
            note_id = uuid.uuid4().hex
            note_dir = os.path.join(NOTES_ROOT, note_id)
            os.makedirs(os.path.join(note_dir, "media"), exist_ok=True)
            n.note_id = note_id
            n.note_dir = note_dir
            if hasattr(n, "gallery"):
                n.gallery._note_dir = note_dir

        os.makedirs(note_dir, exist_ok=True)
        data = _serialize_note(n)
        tmp = os.path.join(note_dir, "note.json.tmp")
        out = os.path.join(note_dir, "note.json")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, out)

def load_saved_notes(grid, note_width=None, note_height=None):
    if not os.path.isdir(NOTES_ROOT):
        return

    loaded = []
    for entry_name in os.listdir(NOTES_ROOT):
        note_dir = os.path.join(NOTES_ROOT, entry_name)
        note_json = os.path.join(note_dir, "note.json")
        if not os.path.isfile(note_json):
            continue
        try:
            with open(note_json, "r", encoding="utf-8") as f:
                entry = json.load(f)
        except Exception as e:
            print(f"Could not load {note_json}: {e}")
            continue
        
        note_id = entry.get("id") or entry.get("note_id") or os.path.basename(note_dir)

        note = NoteFrame(
            grid,  # <-- master (parent) frame so it actually appears
            on_change=lambda nf, reason=None, g=grid: _on_note_change(g, nf, reason),
            on_delete=lambda n, g=grid: trash_note(g, n),
            note_id=note_id,
            note_dir=note_dir,
            note_width=note_width,
            note_height=note_height,
        )
        pinned = bool(entry.get("pinned", False))
        note.pinned_var.set(pinned)
        note.pinned = pinned

        # pin state
        pinned = bool(entry.get("pinned", False))
        try:
            note.pinned_var.set(pinned)
            note.pinned = pinned
        except Exception:
            note.pinned = pinned

        # body
        note.note_input.delete("1.0", "end")
        note.note_input.insert("1.0", entry.get("body", entry.get("title", "")))

        note.selected_tags = list(entry.get("tags", [])) if isinstance(entry.get("tags", []), list) else []
        tags_refresh_chips(note)
        
        # media (relative names)
        for rel in entry.get("media", []):
            p = os.path.join(note_dir, "media", rel) if not os.path.isabs(rel) else rel
            try:
                add_media_from_saved(note.gallery, p)
            except Exception as err:
                print(f"Failed to attach media {p}: {err}")

        # ordering metadata (fallbacks for legacy notes)
        try:
            file_time = datetime.fromtimestamp(os.path.getmtime(note_json)).isoformat(timespec="seconds")
        except Exception:
            file_time = None
        note.note_created = entry.get("created_at") or file_time or datetime.now().isoformat(timespec="seconds")
        note.note_order = entry.get("order")  # may be None on older notes

        loaded.append(note)

    # sort: explicit order first; then by created_at ISO time
    loaded.sort(key=lambda n: (
        getattr(n, "note_order", None) is None, 
        (getattr(n, "note_order", 1 << 30) or 1 << 30),
        getattr(n, "note_created", ""),
    ))

    _ensure_lists(grid)
    grid._items.clear()
    grid._items_pinned = []

    for note in loaded:
        _move_between_sections(grid, note)

    relayout_notes(grid)

"""
Delete Note
"""
def trash_note(grid, note: NoteFrame):
    # ensure note has id/dir
    note_id = getattr(note, "note_id", None) or uuid.uuid4().hex
    note_dir = getattr(note, "note_dir", None) or os.path.join(NOTES_ROOT, note_id)

    # make sure the folder exists and has the latest JSON before moving
    os.makedirs(os.path.join(note_dir, "media"), exist_ok=True)
    data = _serialize_note(note)
    tmp = os.path.join(note_dir, "note.json.tmp")
    out = os.path.join(note_dir, "note.json")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, out)

    # compute destination under Trashed (avoid collisions)
    dest = os.path.join(TRASH_ROOT, os.path.basename(note_dir))
    if os.path.exists(dest):
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        dest = f"{dest}_{stamp}"

    # move the whole folder
    try:
        shutil.move(note_dir, dest)
    except Exception as e:
        print(f"Trash move failed for {note_dir} → {dest}: {e}")
        return

    # remove from UI + persist remaining notes
    _ensure_lists(grid)
    if note in grid._items:
        grid._items.remove(note)
    if note in grid._items_pinned:
        grid._items_pinned.remove(note)
    try:
        note.destroy()
    except Exception:
        pass
    relayout_notes(grid)
    grid._card_w = None
    grid._last_cols = None

"""
Add Note
"""
def _move_between_sections(grid, note):
    _ensure_lists(grid)
    try:
        note.grid_forget()
    except Exception:
        pass

    target = grid._items_pinned if getattr(note, "pinned", False) else grid._items
    other  = grid._items if target is grid._items_pinned else grid._items_pinned

    if note in other:
        other.remove(note)
    if note not in target:
        target.insert(0, note)

    grid._card_w = None
    grid._last_len = None
    grid._last_cols = None

def add_note_card(grid, note_width=None, note_height=None):
    new_id = uuid.uuid4().hex
    note_dir = os.path.join(NOTES_ROOT, new_id)
    os.makedirs(os.path.join(note_dir, "media"), exist_ok=True)

    current_max = -1
    for n in getattr(grid, "_items", []):
        o = getattr(n, "note_order", None)
        if isinstance(o, int) and o > current_max:
            current_max = o
    next_order = current_max + 1

    note = NoteFrame(
        grid,
        on_change=lambda nf, reason=None, g=grid: _on_note_change(g, nf, reason),
        on_delete=lambda n, g=grid: trash_note(g, n),
        note_id=new_id,
        note_dir=note_dir,
        note_width=note_width,
        note_height=note_height,
    )
    note.note_order = next_order
    note.note_created = datetime.now().isoformat(timespec="seconds")

    # Auto-apply the currently selected tag from the sidebar (if any)
    sel = getattr(grid, "_tag_selection_raw", None)
    # tags_init already created note.selected_tags, but this ensures we start fresh for a new note
    note.selected_tags = []
    if sel and not (isinstance(sel, str) and sel.strip().lower() == "all notes"):
        if isinstance(sel, tuple) and len(sel) == 2:
            parent, sub = sel
            # Store as "Parent > Sub" so it works with your existing tag logic
            tag_str = f"{parent} > {sub}"
            note.selected_tags.append(tag_str)
        else:
            note.selected_tags.append(str(sel))
    # Refresh the chips so the tag shows on the new note
    tags_refresh_chips(note)

    note.grid_propagate(False)
    _move_between_sections(grid, note)
    grid._card_w = None
    grid._last_cols = None
    schedule_relayout(grid, delay=16)

"""
Search Filter
"""
def set_filter(grid, text):
    """Store current search query and trigger a relayout."""
    grid._search_query = (text or "").lower().strip()
    schedule_relayout(grid, delay=0)

def _note_text_lower(note):
    body = note.note_input.get("1.0", "end").strip()
    return body.lower()

def _matches_filter(note, grid):
    q = getattr(grid, "_search_query", "")
    if not q:
        return True
    return q in _note_text_lower(note)

"""
Grid Layout
"""
MAX_COLUMNS = 4  # number of notes per row

def _ensure_lists(grid):
    if not hasattr(grid, "_items"):
        grid._items = []
    if not hasattr(grid, "_items_pinned"):
        grid._items_pinned = []

def schedule_relayout(grid, delay=80):
    job = getattr(grid, "_relayout_job", None)
    if job:
        try:
            grid.after_cancel(job)
        except Exception:
            pass
    grid._relayout_job = grid.after(delay, lambda g=grid: relayout_notes(g))

def set_tag_filter(grid, selection):
    # Remember the raw selection from the sidebar so new notes can inherit it
    grid._tag_selection_raw = selection

    if not selection or (isinstance(selection, str) and selection.strip().lower() == "all notes"):
        grid._tag_filter = None
        schedule_relayout(grid, delay=0)
        return

    if isinstance(selection, tuple) and len(selection) == 2:
        p, s = selection
        grid._tag_filter = (str(p).strip().lower(), str(s).strip().lower())
    else:
        grid._tag_filter = (str(selection).strip().lower(), None)

    schedule_relayout(grid, delay=0)

def _matches_tag(note, grid):
    tf = getattr(grid, "_tag_filter", None)
    if tf is None:
        return True  # no tag filter

    # note tags to lowercase
    raw = [str(t).strip().lower() for t in getattr(note, "selected_tags", []) if str(t).strip()]

    parent, sub = tf
    if sub is None:
        # parent
        for t in raw:
            if t == parent:
                return True
            if t.startswith(parent + " >"):
                return True
        return False
    else:
        # exact subtag match
        target = f"{parent} > {sub}"
        return target in raw

def relayout_notes(grid):
    _ensure_lists(grid)

    # All notes (master lists)
    pinned_all = grid._items_pinned
    others_all = grid._items

    # Apply current search filter
    visible_pinned = [n for n in pinned_all if _matches_filter(n, grid) and _matches_tag(n, grid)]
    visible_others = [n for n in others_all if _matches_filter(n, grid) and _matches_tag(n, grid)]
    total_visible = len(visible_pinned) + len(visible_others)

    # Early width check
    gw = grid.winfo_width()
    if gw <= 1:
        schedule_relayout(grid, delay=80)
        return

    # Compute card width
    pad_x = 30
    card_w = getattr(grid, "_card_w", None)
    if card_w is None:
        try:
            sample = (pinned_all[0] if pinned_all else (others_all[0] if others_all else None))
            card_w = max(1, (sample.winfo_reqwidth() or 1)) + pad_x if sample else 300 + pad_x
        except Exception:
            card_w = 300 + pad_x
        grid._card_w = card_w

    cols = max(1, min(MAX_COLUMNS, gw // card_w))
    # Avoid short-circuiting when query/visibility OR tag filter changed
    last_cols  = getattr(grid, "_last_cols", None)
    last_len   = getattr(grid, "_last_len", None)
    last_query = getattr(grid, "_last_query", None)
    last_tag   = getattr(grid, "_last_tag_filter", None)
    cur_query  = getattr(grid, "_search_query", "")
    cur_tag    = getattr(grid, "_tag_filter", None)
    if (
        cols == last_cols and
        total_visible == last_len and
        cur_query == last_query and
        cur_tag == last_tag
    ):
        return
    
    # Clear grid placements for ALL notes first (both matching & non-matching)
    visible_set = set(visible_pinned + visible_others)
    for n in pinned_all + others_all:
        if n not in visible_set:
            try:
                n.grid_forget()
            except Exception:
                pass

    # Reset column weights
    for c in range(MAX_COLUMNS + 3):
        grid.grid_columnconfigure(c, weight=0)
    grid.grid_columnconfigure(0, weight=1)          # left spacer
    grid.grid_columnconfigure(cols + 1, weight=1)   # right spacer

    row = 0

    # Helper to show/hide a label
    def _place_label(attr_name, text):
        lbl = getattr(grid, attr_name, None)
        if lbl is None:
            setattr(grid, attr_name, customtkinter.CTkLabel(
                grid, text=text, font=customtkinter.CTkFont(size=14, weight="bold")
            ))
            lbl = getattr(grid, attr_name)
        lbl.configure(text=text)
        lbl.grid(row=row, column=1, columnspan=1, sticky="w", padx=10, pady=(10, 0))
        return lbl

    # Pinned section
    if visible_pinned:
        _place_label("_lbl_pinned", "PINNED")
        row += 1
        for idx, note in enumerate(visible_pinned):
            r, c = divmod(idx, cols)
            note.grid(row=row + r, column=c + 1, padx=5, pady=5, sticky="n")
        row += (len(visible_pinned) + cols - 1) // cols
    elif hasattr(grid, "_lbl_pinned"):
        grid._lbl_pinned.grid_forget()

    # Others section
    if visible_others:
        if visible_pinned:
            _place_label("_lbl_others", "OTHERS")
            row += 1
        else:
            # No pinned section → ensure leftover OTHERS label is hidden
            if hasattr(grid, "_lbl_others"):
                grid._lbl_others.grid_forget()
        for idx, note in enumerate(visible_others):
            r, c = divmod(idx, cols)
            note.grid(row=row + r, column=c + 1, padx=5, pady=5, sticky="n")
    else:
        # No other notes → hide OTHERS label
        if hasattr(grid, "_lbl_others"):
            grid._lbl_others.grid_forget()

    # Empty / No-results state
    has_any_notes = (len(pinned_all) + len(others_all)) > 0
    if total_visible == 0 and has_any_notes and cur_query:
        if not hasattr(grid, "_lbl_empty"):
            grid._lbl_empty = customtkinter.CTkLabel(
                grid,
                text="No results match your search.",
                font=customtkinter.CTkFont(size=13, weight="normal")
            )
        grid._lbl_empty.grid(row=row, column=1, columnspan=cols, padx=10, pady=20, sticky="w")
    else:
        if hasattr(grid, "_lbl_empty"):
            grid._lbl_empty.grid_forget()

    # Cache layout state
    grid._last_cols        = cols
    grid._last_len         = total_visible
    grid._last_query       = cur_query
    grid._last_tag_filter  = cur_tag

    # Keep scrollregion in sync
    try:
        grid.update_idletasks()
        if hasattr(grid, "_parent_canvas") and grid._parent_canvas is not None:
            canv = grid._parent_canvas
            canv.configure(scrollregion=canv.bbox("all"))
    except Exception:
        pass
