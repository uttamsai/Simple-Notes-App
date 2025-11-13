import customtkinter
from tkinter import font as tkfont

from Note_Functions import *

"""
Note Layout Class
"""
class NoteFrame(customtkinter.CTkFrame):
    def __init__(self, master, on_change=None, on_delete=None, note_id=None, note_dir=None,
                 note_width=None, note_height=None, **kwargs):
        super().__init__(
            master,
            fg_color="#292929",
            border_color="#444444",
            border_width=2,
            corner_radius=15,
            **kwargs
        )

        # Scaling config
        W = int(note_width) if note_width else 560

        TITLE_H = 40
        NOTE_H  = 60
        BODY_FS  = 15
        TAG_H   = 30
        BTN_W   = 100
        BTN_H   = 30
        MEDIA_EXPAND_H = 150

        self.configure(width=W + 20)

        """
        Media Area (starts collapsed)
        """
        self.media_area = customtkinter.CTkFrame(
          master=self,
          width=W,
          height=0,
          fg_color="#444444",
          corner_radius=10,
          )
        self.media_area._target_expand_height = MEDIA_EXPAND_H
        self.media_area.pack_propagate(False)   # keep it collapsed at height=0
        self.media_area.pack(padx=10, pady=(10, 5), fill="x")

        # note ids
        self.note_id = note_id
        self.note_dir = note_dir
        self._on_delete = on_delete
        self.pinned = False

        # Create the gallery inside media_area (5 across)
        self.gallery = init_gallery(self.media_area, on_change=on_change, note_dir=self.note_dir)
        self.gallery._note_frame = self
        # Make the gallery frame visible inside the media area
        self.gallery.pack(fill="x", padx=4, pady=8, anchor="nw")

        # Reflow thumbnails whenever the gallery resizes
        self.gallery.bind("<Configure>", lambda e, g=self.gallery: request_gallery_layout(g, delay=80))

        # gallery sizing
        self.gallery._thumb_w = 100
        self.gallery._thumb_h = 75
        self.gallery._thumb_max_h = int(self.gallery._thumb_h * 1.6)
        self.gallery._gap_x = 8
        self.gallery._gap_y = 8
        self.gallery._max_cols = 5

        # re-layout once with new scaling
        self.gallery.after(0, lambda g=self.gallery: relayout_gallery(g))

        """
        # Pin checkbox
        """
        self.pinned_var = customtkinter.BooleanVar(value=bool(getattr(self, "pinned", False)))
        self.pinned = bool(self.pinned_var.get())

        def _toggle_pin():
            # update the note’s pin state
            self.pinned = bool(self.pinned_var.get())
            # tell the outside world *which* note changed
            if on_change:
                on_change(self, "pin")

        self.pin_check = customtkinter.CTkCheckBox(
            master=self,
            text="Pin Note",
            variable=self.pinned_var,
            onvalue=True,
            offvalue=False,
            command=_toggle_pin,
            fg_color="#444444",
            hover_color="#161616",
            border_color="#444444",
            text_color="white",
        )
        self.pin_check.pack(padx=10, pady=(0, 6), anchor="w")

        """
        Note Input
        """
        self.note_input = customtkinter.CTkTextbox(
            master=self,
            width=W,
            height=TITLE_H + NOTE_H + 40,
            fg_color="#444444",
            corner_radius=10,
            text_color="white",
            font=customtkinter.CTkFont(size=BODY_FS),
            wrap="word",
        )
        self.note_input.pack(padx=10, pady=(10, 10), fill="x")
        self.note_input.bind("<KeyRelease>", lambda e: on_change(self, "text") if on_change else None)

        """
        Tag Bar
        """
        self.tag_bar = customtkinter.CTkFrame(
            master=self,
            width=W,
            height=TAG_H,
            fg_color="#444444",
            corner_radius=10,
        )
        self.tag_bar.pack(padx=10, pady=(5, 10), fill="x")
        tags_init(self)

        """
        Button Bar
        """
        self.button_bar = customtkinter.CTkFrame(
            master=self,
            width=W,
            fg_color="#444444",
            corner_radius=10,
        )
        self.button_bar.pack(padx=10, pady=(5, 10), fill="x")

        """
        Tag Button
        """
        self.edit_tags_button = customtkinter.CTkButton(
            master=self.button_bar,
            width=BTN_W, 
            height=BTN_H,
            fg_color="#292929",
            hover_color="#161616",
            corner_radius=10,
            text="Edit Tag(s)",
            text_color="white",
            font=customtkinter.CTkFont(size=12),
            command=lambda: tags_open_dropdown(self),
        )
        self.edit_tags_button.pack(side="left", padx=(10, 5), pady=5)

        """
        Media Button
        """
        self.add_media_button = customtkinter.CTkButton(
            master=self.button_bar,
            width=BTN_W, 
            height=BTN_H,
            fg_color="#292929",
            hover_color="#161616",
            corner_radius=10,
            text="Add Media",
            text_color="white",
            font=customtkinter.CTkFont(size=12),
            command=lambda: add_media(self.media_area, self.gallery),  # uses functions block
        )
        self.add_media_button.pack(side="left", padx=5, pady=5)

        """
        Delete Button
        """
        self.delete_button = customtkinter.CTkButton(
            master=self.button_bar,
            width=BTN_W, 
            height=BTN_H,
            fg_color="#ff6666",
            corner_radius=10,
            text="Delete Note",
            text_color="white",
            font=customtkinter.CTkFont(size=12),
            command=lambda n=self: (self._on_delete(n) if self._on_delete else None),
        )

        self.delete_button.pack(side="right", padx=(5, 10), pady=5)

"""
Test
"""
if __name__ == "__main__":
    app = customtkinter.CTk()
    app.geometry("1200x800")
    app.title("Note Frame Layout Test")

    note = NoteFrame(app)
    note.pack(expand=True)

    app.mainloop()
