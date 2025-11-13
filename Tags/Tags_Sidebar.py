import customtkinter as ctk
from .Tags_Functions import *

class TagsSidebar(ctk.CTkFrame):
    def __init__(self, master, on_select=None, min_width=300, width=None, **kwargs):
        w = width if width is not None else min_width
        super().__init__(master, fg_color="#131313", width=w, corner_radius=0, **kwargs)
        self.on_select = on_select or (lambda tag: None)
        self.tags = {}
        self._expanded = set()
        self._min_width = int(min_width)
        self.selected = None  # track selected tag or (parent, subtag)
        self.pack_propagate(False)

        self.header = ctk.CTkFrame(self, fg_color="transparent")
        self.header.pack(fill="x", padx=8, pady=(8, 4))

        # All Notes button (default selection)
        self.all_notes_btn = ctk.CTkButton(
            self,
            text="All Notes",
            corner_radius=8,
            fg_color=SELECTED_BTN,  # default selected color
            hover_color=HOVER_BTN,
            anchor="w",
            command=lambda: self.select_tag("All Notes")
        )
        self.all_notes_btn.pack(fill="x", padx=8, pady=(4, 0))
        self.selected = "All Notes"

        self.entry = ctk.CTkEntry(self.header, placeholder_text="New Tag")
        self.entry.pack(side="left", fill="x", expand=True)
        self.add_btn = ctk.CTkButton(self.header, text="Add", width=32, hover_color="#232323", fg_color="#292929", command=self.add_tag)
        self.add_btn.pack(side="left", padx=(6, 0))

        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="#191919")
        self.list_frame.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        self.bind("<Configure>", self._enforce_min_width)

        self.load_tags()
        self.render()

    def _enforce_min_width(self, event):
        if event.width < self._min_width:
            self.configure(width=self._min_width)

TagsSidebar.add_tag = add_tag
TagsSidebar.delete_tag = delete_tag
TagsSidebar.load_tags = load_tags
TagsSidebar.save_tags = save_tags
TagsSidebar.add_subtag = add_subtag
TagsSidebar.toggle_dropdown = toggle_dropdown
TagsSidebar.render = render
TagsSidebar.select_tag = select_tag 

if __name__ == "__main__":
    app = ctk.CTk()
    app.geometry("400x500")

    def on_tag_selected(tag):
        print("selected:", tag)

    sidebar = TagsSidebar(app, on_select=on_tag_selected, min_width=320)
    sidebar.pack(fill="both", expand=True)
    app.mainloop()
