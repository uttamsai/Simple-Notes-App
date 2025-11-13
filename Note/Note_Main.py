import customtkinter
import sys, os
sys.path.append(os.path.dirname(os.path.dirname(__file__)))  # allow importing sibling folder "Tags"
from Tags.Tags_Sidebar import TagsSidebar
from Note_Main_Functions import *

app = customtkinter.CTk()
app.geometry("1500x800")
app.title("Simple Notes App")

# Configure grid weights for resizing
app.grid_rowconfigure(1, weight=1)
app.grid_columnconfigure(0, weight=0)
app.grid_columnconfigure(1, weight=1)

# Note Default Size
NOTE_DEFAULT_WIDTH  = int(os.environ.get("NOTE_DEFAULT_WIDTH", "275"))
NOTE_DEFAULT_HEIGHT = None

# Header frame
header_frame = customtkinter.CTkFrame(app, fg_color="#131313", height=100, corner_radius=0, border_width=0)
header_frame.grid(row=0, column=0, columnspan=2, sticky="ew", padx=0, pady=0)

# Inner layout frame to align items horizontally
header_inner = customtkinter.CTkFrame(header_frame, fg_color="transparent")
header_inner.pack(fill="x", pady=20, padx=20)
 
# Collapse Button
collapse_button = customtkinter.CTkButton(
    master=header_inner,
    text="☰",
    width=40,
    height=30,
    fg_color="#292929",
    corner_radius=8,
    font=customtkinter.CTkFont(size=18),
    command=lambda: toggle_sidebar()
)
collapse_button.pack(side="left", padx=(0, 15))

def toggle_sidebar():
    if sidebar_wrap.winfo_ismapped():
        sidebar_wrap.grid_remove()
    else:
        sidebar_wrap.grid()

# Add note Button 
add_note_button = customtkinter.CTkButton(
    master=header_inner,
    text="Add Note",
    width=100,
    height=30,
    fg_color="#292929",
    corner_radius=10,
    font=customtkinter.CTkFont(size=14),
    command=lambda: add_note_card(body_frame, note_width=NOTE_DEFAULT_WIDTH, note_height=NOTE_DEFAULT_HEIGHT)
)
add_note_button.pack(side="left")

# Search BarTextBox
search_entry = customtkinter.CTkEntry(
    master=header_inner,
    placeholder_text="Search notes...",
    width=350,
    height=30,
    corner_radius=10,
    fg_color="#292929",
    text_color="white",
    placeholder_text_color="#aaaaaa",
    border_color="#444444",
    font=customtkinter.CTkFont(size=14),
)
search_entry.pack(side="left", expand=True, padx=20)
search_entry.bind("<KeyRelease>", lambda e: set_filter(body_frame, search_entry.get()))

# Sidebar Frame
sidebar_wrap = customtkinter.CTkFrame(app, width=360)
sidebar_wrap.grid(row=1, column=0, sticky="ns")
sidebar_wrap.grid_propagate(False)
sidebar = TagsSidebar(
    sidebar_wrap,
    on_select=lambda t: set_tag_filter(body_frame, t),
    min_width=360,
    width=360
)
sidebar.pack(fill="both", expand=True)

# Body frame
body_frame = customtkinter.CTkScrollableFrame(
    app,
    fg_color="#292929",
)
body_frame.bind("<Configure>", lambda e: schedule_relayout(body_frame, delay=80))
body_frame.grid(row=1, column=1, sticky="nsew")
set_tag_filter(body_frame, "All Notes")

# Load saved notes on startup
try:
    load_saved_notes(body_frame, note_width=NOTE_DEFAULT_WIDTH, note_height=NOTE_DEFAULT_HEIGHT)
except Exception as e:
    print("Load error:", e)

"""
Save on close
"""
def _on_close():
    try:
        save_all_notes(body_frame)
    except Exception as e:
        print("Save on exit error:", e)
    finally:
        app.destroy()

app.protocol("WM_DELETE_WINDOW", _on_close)

app.mainloop()
