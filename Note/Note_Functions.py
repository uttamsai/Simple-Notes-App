import customtkinter
import os
import shutil
import uuid
import json
from tkinter import font as tkfont
from tkinter import filedialog
from PIL import Image, ImageDraw
from moviepy.video.io.VideoFileClip import VideoFileClip
HAS_MOVIEPY = True

NOTES_ROOT = "Notes_data"
ORPHAN_MEDIA_DIR = os.path.join(NOTES_ROOT, "_unsorted", "media")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tiff"}

"""
Gallery Functions
"""
# Gallery config: 5 across
THUMB_W, THUMB_H = 100, 75     # thumbnail size chosen to fit 5 across in ~560px
GAP_X, GAP_Y = 8, 8            # spacing between thumbnails
MAX_COLS = 5                   # fixed columns across

os.makedirs(ORPHAN_MEDIA_DIR, exist_ok=True)

def init_gallery(media_area, on_change=None, note_dir=None):
    """
    Create and return a gallery frame inside media_area.
    Stores its own image refs and labels on the frame instance.
    """
    gallery = customtkinter.CTkFrame(media_area, fg_color="transparent")
    gallery._media_area = media_area  # link parent for collapse
    gallery._on_change = on_change  # notify app to save when media changes
    gallery._note_dir = note_dir

    # default per-gallery sizing (caller can override after creation)
    gallery._thumb_w = THUMB_W
    gallery._thumb_h = THUMB_H
    gallery._gap_x = GAP_X
    gallery._gap_y = GAP_Y
    gallery._max_cols = MAX_COLS
    gallery._thumb_max_h = int(THUMB_H * 1.6)

    gallery._cell_w = None  # init
    gallery._items = []     # init
    return gallery

def expand_media_area(media_area, target_height=None):
    """
    Expand the collapsed image area the first time images are added.
    Uses media_area._target_expand_height if target_height is None.
    """
    if target_height is None:
        target_height = getattr(media_area, "_target_expand_height", 150)
    media_area.configure(height=target_height)
    media_area.pack_propagate(True)

def _cols_and_cell_w(gallery, gw):
    """Calculate how many thumbnails fit in the current width (no stretching)."""
    if gw <= 1:
        tw = getattr(gallery, "_thumb_w", THUMB_W)
        return 1, tw
    tw = getattr(gallery, "_thumb_w", THUMB_W)
    gx = getattr(gallery, "_gap_x", GAP_X)
    max_cols = getattr(gallery, "_max_cols", MAX_COLS)

    # How many thumbnails fit without exceeding gw
    cols = max(1, min(max_cols, (gw + gx) // (tw + gx)))
    # Fixed thumbnail width (no expansion)
    cell_w = tw
    return cols, cell_w

def _ensure_thumb(gallery, item, cell_w):
    max_h = getattr(gallery, "_thumb_max_h", 160)
    pil = item["pil"]
    new_h = max(1, int(pil.height * (cell_w / max(1, pil.width))))
    if new_h > max_h:
        new_w = int(pil.width * (max_h / max(1, pil.height)))
        resized = pil.resize((max(1, new_w), max_h), Image.LANCZOS)
    else:
        resized = pil.resize((cell_w, new_h), Image.LANCZOS)

    ctk_img = customtkinter.CTkImage(light_image=resized, dark_image=resized,
                                     size=(resized.width, resized.height))
    item["tk"] = ctk_img
    item["label"].configure(image=ctk_img, text="")

def request_gallery_layout(gallery, delay=80):
    """Debounce gallery relayout to avoid spamming on <Configure>."""
    job = getattr(gallery, "_relayout_job", None)
    if job:
        try:
            gallery.after_cancel(job)
        except Exception:
            pass
    gallery._relayout_job = gallery.after(delay, lambda g=gallery: relayout_gallery(g))

def relayout_gallery(gallery):
    gw = gallery.winfo_width()
    if gw <= 1:
        gallery.after(16, lambda: relayout_gallery(gallery))
        return

    cols, cell_w = _cols_and_cell_w(gallery, gw)
    needs_resize = (gallery._cell_w != cell_w)
    gallery._cell_w = cell_w

    if needs_resize:
        for item in gallery._items:
            _ensure_thumb(gallery, item, cell_w)
    
    for i, item in enumerate(gallery._items):
        r, c = divmod(i, cols)
        gx = getattr(gallery, "_gap_x", GAP_X)
        gy = getattr(gallery, "_gap_y", GAP_Y)
        item["widget"].grid(row=r, column=c,
                            padx=(0, gx if c < cols - 1 else 0),
                            pady=(0, gy),
                            sticky="w")
        
    for c in range(cols):
        gallery.grid_columnconfigure(c, weight=0)

"""
Thumbnail hover to open media also delete
"""
def _bind_hover_open(lbl, path):
    btn = None
    def show_button():
        nonlocal btn
        if btn is None:
            btn = customtkinter.CTkButton(
                master=lbl,
                text="✕",
                width=18,
                height=18,
                fg_color="#AA3333",
                hover_color="#CC4444",
                text_color="white",
                corner_radius=6,
                command=lambda: _delete_media(lbl.master.master, lbl, path)  # gallery, label, path
            )
            btn.place(relx=1.0, rely=1.0, anchor="se", x=-4, y=-4)

    def hide_button():
        nonlocal btn
        if btn:
            btn.destroy()
            btn = None

    def on_enter(e):
        show_button()

    def on_leave(e):
        # Check if cursor is still inside the label or the button
        widget = e.widget.winfo_containing(e.x_root, e.y_root)
        if widget not in (lbl, btn):
            hide_button()

    def on_double_click(e):
        os.startfile(path)

    def on_right_click(e):
        folder = os.path.dirname(path)
        try:
            os.startfile(folder)  # open folder in File Explorer
        except Exception as err:
            print(f"Could not open folder {folder}: {err}")

    lbl.bind("<Enter>", on_enter)
    lbl.bind("<Leave>", on_leave)
    lbl.bind("<Double-Button-1>", on_double_click)
    lbl.bind("<Button-3>", on_right_click) 

"""
Delete Media Function
"""
def _delete_media(gallery, lbl, path):
    try:
        if os.path.exists(path):
            folder = os.path.dirname(path)
            os.remove(path)
            # if folder is now empty, delete it too
            if os.path.isdir(folder) and not os.listdir(folder):
                os.rmdir(folder)
    except Exception as e:
        print(f"Error deleting {path}: {e}")

    # drop item from model and UI
    idx = next((i for i, it in enumerate(gallery._items) if it["label"] is lbl or it.get("src") == path), None)
    if idx is not None:
        it = gallery._items.pop(idx)
        it["widget"].destroy()

    # collapse if empty
    if not gallery._items:
        area = getattr(gallery, "_media_area", None)
        if area is not None:
            area.configure(height=0)
            area.pack_propagate(False)

    # reflow remaining
    request_gallery_layout(gallery, delay=80)

    # notify change
    cb = getattr(gallery, "_on_change", None)
    if callable(cb):
        try: 
            cb(getattr(gallery, "_note_frame", None), "media-delete")
        except TypeError:
            cb()

"""
Adding Media Functions
"""
#Helpers
def _is_image(path):
    return os.path.splitext(path)[1].lower() in IMAGE_EXTS

def _placeholder_thumb(label_text, w, h, bg=(68, 68, 68, 255), fg=(238, 238, 238, 255)):
    img = Image.new("RGBA", (w, h), bg)
    d = ImageDraw.Draw(img)
    text = (label_text or "").upper()[:8] or "FILE"
    tw, th = d.textlength(text), 12  # approximate height
    d.text(((w - tw) / 2, (h - th) / 2), text, fill=fg)
    return img

# Add Media Function which has multi select
def add_media(media_area, gallery):
    paths = filedialog.askopenfilenames(
        title="Select Images",
        filetypes=[
            ("All Supported", "*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tiff *.svg *.mp4 *.mov *.avi *.mkv *.webm *.wmv *.flv *.mp3 *.wav *.ogg *.flac *.m4a *.aac *.pdf *.doc *.docx *.xls *.xlsx *.ppt *.pptx *.txt *.rtf *.csv"),
            ("Images", "*.png *.jpg *.jpeg *.gif *.bmp *.webp *.tiff *.svg"),
            ("Videos", "*.mp4 *.mov *.avi *.mkv *.webm *.wmv *.flv"),
            ("Audio", "*.mp3 *.wav *.ogg *.flac *.m4a *.aac"),
            ("Documents", "*.pdf *.doc *.docx *.xls *.xlsx *.ppt *.pptx *.txt *.rtf *.csv"),
            ("All Files", "*.*"),
]
    )
    if not paths:
        return

    # expand on first add
    if not gallery._items:
        expand_media_area(media_area)

    cw = gallery._cell_w or _cols_and_cell_w(gallery, gallery.winfo_width())[1]

    # add all selected media
    for path in paths:
        ext = os.path.splitext(path)[1].lower()
        if _is_image(path):
            pil = Image.open(path).convert("RGBA")
        elif ext in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".wmv", ".flv"}:
            try:
                clip = VideoFileClip(path)
                frame = clip.get_frame(clip.duration / 2)  
                pil = Image.fromarray(frame)
                clip.close()
            except Exception:
                ph_h = max(60, int(cw * 0.75))
                pil = _placeholder_thumb(ext.replace(".", ""), cw, ph_h)
        else:
            ph_h = max(60, int(cw * 0.75))
            pil = _placeholder_thumb(ext.replace(".", ""), cw, ph_h)

        wrapper = customtkinter.CTkFrame(gallery, fg_color="transparent", border_width=0, corner_radius=5)
        lbl = customtkinter.CTkLabel(wrapper, text="")
        lbl.pack(padx=1, pady=1)

        base = getattr(gallery, "_note_dir", None)
        media_dir = os.path.join(base if base else os.path.join(NOTES_ROOT, "_unsorted"), "media")
        os.makedirs(media_dir, exist_ok=True)
        saved_path = os.path.join(media_dir, os.path.basename(path))
        # avoid overwrite collisions
        if os.path.exists(saved_path):
            stem, ext = os.path.splitext(saved_path)
            i = 1
            while os.path.exists(f"{stem}_{i}{ext}"):
                i += 1
            saved_path = f"{stem}_{i}{ext}"

        shutil.copy2(path, saved_path)
        item = {"pil": pil, "label": lbl, "widget": wrapper, "tk": None, "src": saved_path}
        gallery._items.append(item)
        _ensure_thumb(gallery, item, cw)
        _bind_hover_open(lbl, saved_path)

    # layout once after batch add
    request_gallery_layout(gallery, delay=80)

    # notify change
    cb = getattr(gallery, "_on_change", None)
    if callable(cb):
        try:
            cb(getattr(gallery, "_note_frame", None), "media-add")
        except TypeError:
            cb()

"""
Reopening saved notes
"""
def add_media_from_saved(gallery, path):
    # expand on first add
    if not gallery._items:
        expand_media_area(gallery._media_area)

    cw = gallery._cell_w or _cols_and_cell_w(gallery, gallery.winfo_width())[1]
    ext = os.path.splitext(path)[1].lower()

    # build a thumbnail (image/video/placeholder)
    if os.path.exists(path) and _is_image(path):
        pil = Image.open(path).convert("RGBA")
    elif os.path.exists(path) and ext in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".wmv", ".flv"}:
        try:
            clip = VideoFileClip(path)
            mid = max(0.0, (clip.duration or 1) / 2)
            frame = clip.get_frame(mid)
            pil = Image.fromarray(frame)
            clip.close()
        except Exception:
            ph_h = max(60, int(cw * 0.75))
            pil = _placeholder_thumb(ext.replace(".", ""), cw, ph_h)
    else:
        ph_h = max(60, int(cw * 0.75))
        pil = _placeholder_thumb(ext.replace(".", ""), cw, ph_h)

    wrapper = customtkinter.CTkFrame(gallery, fg_color="transparent", border_width=0, corner_radius=5)
    lbl = customtkinter.CTkLabel(wrapper, text="")
    lbl.pack(padx=1, pady=1)

    item = {"pil": pil, "label": lbl, "widget": wrapper, "tk": None, "src": path}
    gallery._items.append(item)
    _ensure_thumb(gallery, item, cw)
    _bind_hover_open(lbl, path)

    # layout once after batch add
    request_gallery_layout(gallery, delay=80)

def tags_init(note):
    # storage + clear helper
    if not hasattr(note, "selected_tags"):
        note.selected_tags = []
    
    try:
        note.tag_bar.pack_propagate(False)
    except Exception:
        pass

    def _clear_tag_bar():
        for w in note.tag_bar.winfo_children():
            w.destroy()
    note._clear_tag_bar = _clear_tag_bar

    # initial render
    tags_refresh_chips(note)

def _load_all_tags():
    """Read tags.json and return dict: {parent: [sub1, sub2, ...]}."""
    try:
        with open(os.path.join(NOTES_ROOT, "tags.json"), "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            fixed = {}
            for k, v in data.items():
                pk = str(k).strip()
                if not pk:
                    continue
                fixed[pk] = [str(s).strip() for s in (v or []) if str(s).strip()]
            return fixed
        elif isinstance(data, list):
            return {str(t).strip(): [] for t in data if str(t).strip()}
    except Exception:
        pass
    return {}

def tags_refresh_chips(note):
    """Render chips grouped: 'Main > sub1, sub2'. Also supports parents alone."""
    note._clear_tag_bar()

    raw = list(getattr(note, "selected_tags", []))
    if not raw:
        hint = customtkinter.CTkLabel(note.tag_bar, text="No tags", text_color="#bbbbbb")
        hint.pack(side="left", padx=8, pady=4)
        return

    # group
    groups = {}
    for t in raw:
        if ">" in t:
            parent, sub = [p.strip() for p in t.split(">", 1)]
            groups.setdefault(parent, set()).add(sub)
        else:
            groups.setdefault(t, set())

    # build one chip per parent
    for parent in sorted(groups.keys(), key=str.lower):
        subs = sorted(groups[parent], key=str.lower)
        label = parent if not subs else f"{parent} > {', '.join(subs)}"

        chip = customtkinter.CTkFrame(note.tag_bar, fg_color="#3a3a3a", corner_radius=12)
        chip.pack(side="left", padx=4, pady=4)
        lbl = customtkinter.CTkLabel(chip, text=label, padx=8, pady=4)
        lbl.pack(side="left")

def tags_remove_group(note, parent):
    """Remove parent and all its subtags."""
    keep = []
    for t in getattr(note, "selected_tags", []):
        if t == parent:
            continue
        if t.startswith(parent + " >"):
            continue
        keep.append(t)
    note.selected_tags = keep
    tags_refresh_chips(note)

    cb = getattr(note, "gallery", None)
    on_change = getattr(cb, "_on_change", None)
    if callable(on_change):
        try:
            on_change(note, "tags")
        except TypeError:
            on_change()

def tags_remove(note, tag_str):
    note.selected_tags = [x for x in note.selected_tags if x != tag_str]
    tags_refresh_chips(note)

    cb = getattr(note, "gallery", None)
    on_change = getattr(cb, "_on_change", None)
    if callable(on_change):
        try:
            on_change(note, "tags")
        except TypeError:
            on_change()

"""
Tags dropdown menu
"""
def tags_open_dropdown(note):
    # Close if already open
    if getattr(note, "_tag_dropdown", None) and note._tag_dropdown.winfo_exists():
        note._tag_dropdown.destroy()
        note._tag_dropdown = None
        return

    tags_map = _load_all_tags()

    # popup shell
    win = customtkinter.CTkToplevel(note)
    note._tag_dropdown = win
    root = note.winfo_toplevel()
    win.transient(root)
    win.grab_set()
    win.lift()
    win.focus_force()
    win.attributes("-topmost", True)
    win.after(10, lambda: win.attributes("-topmost", False))
    win.bind("<FocusOut>", lambda e: win.lift())
    win.protocol("WM_DELETE_WINDOW", lambda: (win.grab_release(), win.destroy()))
    win.title("Select Tags")
    win.geometry("400x400") 
    win.configure(fg_color="#191919")

    # container
    wrap = customtkinter.CTkFrame(win, fg_color="#191919", corner_radius=8,
                                  border_width=1, border_color="#444444")
    wrap.pack(fill="both", expand=True)

    # search
    search = customtkinter.CTkEntry(wrap, placeholder_text="Filter tags...")
    search.pack(fill="x", padx=8, pady=(8, 4))

    # list area
    list_frame = customtkinter.CTkScrollableFrame(wrap, fg_color="#191919", height=260)
    list_frame.pack(fill="both", expand=True, padx=8, pady=(4, 8))

    vars_map = {}
    parent_subs = {} 

    def _val_parent(p): return p
    def _val_sub(p, s): return f"{p} > {s}"

    selected = set(getattr(note, "selected_tags", []))

    rows = []
    for parent in sorted(tags_map.keys(), key=str.lower):
        subs = sorted(tags_map[parent], key=str.lower)
        parent_subs[parent] = subs

        # parent checkbox
        pv = customtkinter.BooleanVar(value=_val_parent(parent) in selected)
        vars_map[_val_parent(parent)] = pv

        prow = customtkinter.CTkFrame(list_frame, fg_color="transparent")
        prow.pack(fill="x", padx=6, pady=2)
        pcb = customtkinter.CTkCheckBox(
            prow, text=parent, variable=pv,
            fg_color="#444444", hover_color="#222222", border_color="#666666",
            command=lambda p=parent: _on_parent_toggle(p)
        )
        pcb.pack(side="left", anchor="w")
        rows.append((prow, parent, None))

        # sub checkboxes
        for s in subs:
            val = _val_sub(parent, s)
            sv = customtkinter.BooleanVar(value=val in selected)
            vars_map[val] = sv

            srow = customtkinter.CTkFrame(list_frame, fg_color="transparent")
            srow.pack(fill="x", padx=22, pady=2)
            scb = customtkinter.CTkCheckBox(
                srow, text=f"• {s}", variable=sv,
                fg_color="#444444", hover_color="#222222", border_color="#666666",
                command=lambda p=parent, sub=s: _on_sub_toggle(p, sub)
            )
            scb.pack(side="left", anchor="w")
            rows.append((srow, parent, s))

    def _apply_now():
        chosen = [k for k, v in vars_map.items() if v.get()]
        # ensure parents exist for any "Parent > Sub"
        parents = {v.split(">", 1)[0].strip() for v in chosen if ">" in v}
        for p in parents:
            if p not in chosen:
                chosen.append(p)
        note.selected_tags = sorted(chosen, key=str.lower)
        tags_refresh_chips(note)
        # notify change (so save/filters can react)
        cb = getattr(note, "gallery", None)
        on_change = getattr(cb, "_on_change", None)
        if callable(on_change):
            try:
                on_change(note, "tags")
            except TypeError:
                on_change()

    def _on_parent_toggle(parent):
        # Unchecking parent clears all its subs; checking parent leaves subs as-is
        if not vars_map[parent].get():
            for s in parent_subs.get(parent, []):
                vars_map[f"{parent} > {s}"].set(False)
        _apply_now()

    def _on_sub_toggle(parent, sub):
        # Checking any sub ensures parent is checked
        if vars_map[f"{parent} > {sub}"].get():
            vars_map[parent].set(True)
        _apply_now()

    # filter 
    def _do_filter(_e=None):
        q = (search.get() or "").strip().lower()
        for row, p, s in rows:
            text = f"{p} {s or ''}".lower()
            show = (q in text)
            try:
                if show: row.pack(fill="x", padx=row.pack_info().get("padx", 0), pady=2)
                else:    row.pack_forget()
            except Exception:
                pass
    search.bind("<KeyRelease>", _do_filter)

    # close behaviors
    win.lift()
    win.focus()
    win.bind("<Escape>",   lambda _e: win.destroy())