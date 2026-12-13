"""Tkinter + customtkinter palsu: tidak menggambar apa-apa, tapi menolak parameter yang tidak dikenal seperti aslinya,
supaya kode UI bisa dijalankan di sandbox tanpa layar."""
import itertools
import sys
import types

CALLS = {"messagebox": []}


class TclError(Exception):
    pass


class Var:
    DEFAULT = ""

    def __init__(self, master=None, value=None, name=None):
        self._v = self.DEFAULT if value is None else value
        self._traces = []

    def get(self):
        default = type(self).DEFAULT
        if isinstance(self._v, str) and isinstance(default, (int, float)) and not isinstance(default, bool):
            try:
                return type(default)(float(self._v))
            except ValueError:
                raise TclError(f"expected number but got {self._v!r}")
        return self._v

    def set(self, value):
        self._v = value
        for callback in list(self._traces):
            callback("name", "", "write")

    def trace_add(self, mode, callback):
        self._traces.append(callback)
        return "trace#%d" % len(self._traces)


class StringVar(Var):
    DEFAULT = ""


class IntVar(Var):
    DEFAULT = 0


class DoubleVar(Var):
    DEFAULT = 0.0


class BooleanVar(Var):
    DEFAULT = False


class FakeFont:
    def __init__(self, root=None, family="Segoe UI", size=10, weight="normal", **kw):
        self.cfg = {"family": family, "size": size, "weight": weight}

    def configure(self, **kw):
        self.cfg.update(kw)

    config = configure

    def copy(self):
        return FakeFont(**self.cfg)

    def actual(self, key=None):
        return self.cfg.get("family") if key == "family" else dict(self.cfg)

    def measure(self, text):
        return 7 * len(str(text))


_IDS = itertools.count(1)


class Widget:
    ALLOWED = None
    COLOR_KEYS = ()

    def __init__(self, master=None, *args, **kw):
        self.master = master
        self.children = []
        self._cfg = {}
        self._mgr = ""
        self._hidden = False
        self._bindings = {}
        self._afters = []
        self._exists = True
        self.id = next(_IDS)
        if master is not None and hasattr(master, "children"):
            master.children.append(self)
        self._validate(kw)
        self._cfg.update(kw)

    def _validate(self, kw):
        if self.ALLOWED is not None:
            bad = [k for k in kw if k not in self.ALLOWED]
            if bad:
                raise ValueError(f"{type(self).__name__}: unsupported argument(s) {bad}")
        for key in self.COLOR_KEYS:
            if key in kw and kw[key] == "":
                raise TclError(f'unknown color name ""  ({type(self).__name__} {key})')

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = {**cnf, **kw}
        self._validate(kw)
        self._cfg.update(kw)
        return None

    config = configure

    def cget(self, key):
        return self._cfg.get(key, "")

    def __getitem__(self, key):
        return self._cfg.get(key)

    def __setitem__(self, key, value):
        self._cfg[key] = value

    # ---- geometry managers
    def pack(self, **kw):
        if self._mgr == "grid":
            raise TclError("cannot use geometry manager pack inside a widget that already uses grid")
        self._mgr, self._hidden = "pack", False
        self._opts = kw

    def pack_forget(self):
        self._mgr = ""

    def grid(self, **kw):
        self._mgr, self._hidden = "grid", False
        self._opts = {**getattr(self, "_opts", {}), **kw}

    def grid_remove(self):
        self._hidden = True

    def grid_forget(self):
        self._mgr = ""

    def grid_configure(self, **kw):
        self._opts = {**getattr(self, "_opts", {}), **kw}

    def place(self, **kw):
        self._mgr = "place"

    def winfo_manager(self):
        return self._mgr

    def winfo_exists(self):
        return int(self._exists)

    def winfo_children(self):
        return list(self.children)

    def winfo_width(self):
        return 1000

    def winfo_height(self):
        return int(getattr(self, "_height", 700))

    winfo_reqwidth = lambda self: 300
    winfo_reqheight = lambda self: 40
    winfo_screenwidth = lambda self: 1920
    winfo_screenheight = lambda self: 1080
    winfo_fpixels = lambda self, v: 96.0

    def winfo_toplevel(self):
        node = self
        while getattr(node, "master", None) is not None:
            node = node.master
        return node

    def destroy(self):
        self._exists = False
        for child in list(self.children):
            child.destroy()
        if self.master is not None and hasattr(self.master, "children") and self in self.master.children:
            self.master.children.remove(self)

    def pack_propagate(self, flag=None):
        return None

    grid_propagate = pack_propagate

    def columnconfigure(self, *a, **k):
        return None

    rowconfigure = grid_columnconfigure = grid_rowconfigure = columnconfigure

    def tkraise(self, *a):
        return None

    lift = lower = focus_set = focus_force = focus = update_idletasks = update = tkraise

    def bind(self, sequence=None, func=None, add=None):
        self._bindings.setdefault(sequence, []).append(func)
        return "bind#1"

    def after(self, ms, func=None, *args):
        self._afters.append((ms, func, args))
        return "after#%d" % len(self._afters)

    def after_cancel(self, ident):
        return None

    def grab_set(self):
        return None

    grab_release = grab_set

    def wm_frame(self):
        return "0x1234"

    # ---- window methods (Tk / Toplevel)
    def title(self, text=None):
        if text is not None:
            self._title = text
        return getattr(self, "_title", "")

    def geometry(self, spec=None):
        return None

    def minsize(self, *a):
        return None

    def resizable(self, *a):
        return None

    def protocol(self, name, func=None):
        self._cfg["protocol_" + name] = func

    def transient(self, master=None):
        return None

    def iconphoto(self, *a):
        return None

    def iconbitmap(self, *a, **k):
        return None

    def iconify(self):
        return None

    def withdraw(self):
        return None

    def attributes(self, *a):
        return None

    def mainloop(self):
        return None

    def option_add(self, *a):
        return None


# ------------------------------------------------------------------ 原生 tk
class Label(Widget):
    ALLOWED = {"text", "background", "bg", "foreground", "fg", "font", "wraplength", "justify", "anchor", "borderwidth",
               "bd", "highlightthickness", "padx", "pady", "image", "cursor", "relief", "width", "height",
               "textvariable", "compound", "state", "takefocus"}
    COLOR_KEYS = ("background", "bg", "foreground", "fg")


class Frame(Widget):
    pass


class Toplevel(Widget):
    pass


class Text(Widget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.content = ""

    def insert(self, index, text, *tags):
        self.content += text

    def index(self, spec):
        return f"{self.content.count(chr(10)) + 1}.0"

    def delete(self, a, b=None):
        if str(a) == "1.0" and b not in (None, "end"):
            keep = self.content.split("\n")[int(float(str(b).split(".")[0])) - 1:]
            self.content = "\n".join(keep)
        else:
            self.content = ""

    def get(self, a, b=None):
        return self.content

    def see(self, i):
        return None

    def tag_configure(self, *a, **k):
        return None

    tag_add = tag_configure
    yview = tag_configure


class Listbox(Widget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.items, self.sel = [], ()

    def insert(self, index, *items):
        self.items.extend(items)

    def delete(self, a, b=None):
        self.items, self.sel = [], ()

    def curselection(self):
        return self.sel

    def selection_set(self, i):
        self.sel = (i,)

    def selection_clear(self, a, b=None):
        self.sel = ()

    def see(self, i):
        return None

    def yview(self, *a):
        return None


class PhotoImage:
    def __init__(self, master=None, data=None, **kw):
        self.data = data


class Tk(Widget):
    def __init__(self, *a, **k):
        super().__init__(None)
        self.tk = types.SimpleNamespace(call=lambda *args: "1.3333333333333333")
        self._height = 800
        self.report_callback_exception = None


# ------------------------------------------------------------------ ttk
class TtkWidget(Widget):
    def set(self, *a):
        return None

    def state(self, *a):
        return []

    def start(self, *a):
        return None

    stop = start


class Treeview(TtkWidget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.rows, self.sel = {}, ()

    def column(self, *a, **k):
        return None

    heading = column

    def insert(self, parent, index, iid=None, values=()):
        self.rows[iid] = values

    def delete(self, *ids):
        self.rows.clear()

    def get_children(self, item=None):
        return list(self.rows)

    def selection(self):
        return self.sel

    def selection_set(self, item):
        self.sel = (item,)

    def exists(self, item):
        return item in self.rows

    def see(self, item):
        return None

    def yview(self, *a):
        return None


class Combobox(TtkWidget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self._index = -1

    def current(self, index=None):
        if index is None:
            return self._index
        self._index = index

    def get(self):
        values = self._cfg.get("values") or []
        return values[self._index] if 0 <= self._index < len(values) else ""


class Notebook(TtkWidget):
    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        self.tabs_added, self.selected = [], None

    def add(self, child, **kw):
        self.tabs_added.append(child)
        if self.selected is None:
            self.selected = child

    def select(self, tab=None):
        if tab is None:
            return str(self.selected)
        self.selected = tab

    def tab(self, *a, **k):
        return None


class Style:
    def __init__(self, master=None):
        pass

    def theme_use(self, name=None):
        return None

    def configure(self, *a, **k):
        return None

    map = layout = element_create = configure


def build_modules():
    tkinter = types.ModuleType("tkinter")
    tkfont = types.ModuleType("tkinter.font")
    ttk = types.ModuleType("tkinter.ttk")
    messagebox = types.ModuleType("tkinter.messagebox")
    tkinter.TclError = TclError
    for cls in (Tk, Toplevel, Frame, Label, Text, Listbox, PhotoImage, StringVar, IntVar, DoubleVar, BooleanVar):
        setattr(tkinter, cls.__name__, cls)
    tkinter.Canvas = Frame
    tkfont.Font = FakeFont
    tkfont.families = lambda root=None: ("Segoe UI", "Microsoft JhengHei UI")
    _named = {}
    tkfont.nametofont = lambda name: _named.setdefault(name, FakeFont())
    for name in ("Frame", "Label", "Button", "Checkbutton", "Entry", "Spinbox", "Scrollbar", "Progressbar",
                 "Separator", "Radiobutton"):
        setattr(ttk, name, type(name, (TtkWidget,), {}))
    ttk.Combobox, ttk.Notebook = Combobox, Notebook
    ttk.Treeview, ttk.Style = Treeview, Style

    def make_box(kind, result):
        def box(*a, **k):
            CALLS["messagebox"].append((kind, a, k))
            return result
        return box
    for kind, result in (("showinfo", "ok"), ("showerror", "ok"), ("showwarning", "ok"), ("askyesno", True),
                         ("askyesnocancel", True), ("askokcancel", True)):
        setattr(messagebox, kind, make_box(kind, result))
    tkinter.font, tkinter.ttk, tkinter.messagebox = tkfont, ttk, messagebox
    return {"tkinter": tkinter, "tkinter.font": tkfont, "tkinter.ttk": ttk, "tkinter.messagebox": messagebox}


# ------------------------------------------------------------------ customtkinter（參數清單照 5.2.x 的說明文件）
class CTkBase(Widget):
    CORE = {"width", "height", "corner_radius", "border_width", "bg_color", "fg_color", "border_color",
            "background_corner_colors", "overwrite_preferred_drawing_method"}

    def __init__(self, master=None, *args, **kw):
        super().__init__(master, **kw)
        self.value = None

    def configure(self, require_redraw=False, **kw):
        self._validate(kw)
        self._cfg.update(kw)
        return None

    def bind(self, sequence=None, command=None, add=True):
        if not (add == "+" or add is True):
            raise ValueError("'add' argument can only be '+' or True to preserve internal callbacks")
        return super().bind(sequence, command, add)


class CTk(CTkBase):
    ALLOWED = {"fg_color"}

    def __init__(self, fg_color=None, **kw):
        super().__init__(None, fg_color=fg_color)
        self.tk = types.SimpleNamespace(call=lambda *args: "1.3333333333333333")
        self._height = 800
        self.report_callback_exception = None

    def bind(self, sequence=None, func=None, add=None):
        return Widget.bind(self, sequence, func, add)


class CTkToplevel(CTkBase):
    ALLOWED = {"fg_color"}

    def __init__(self, master=None, *args, fg_color=None, **kw):
        super().__init__(master, fg_color=fg_color)

    def bind(self, sequence=None, func=None, add=None):
        return Widget.bind(self, sequence, func, add)


class CTkFrame(CTkBase):
    ALLOWED = CTkBase.CORE

    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        Frame(self)                      # CTkFrame 裡面有一個畫布；winfo_children() 會看到它，不能亂 destroy


class CTkScrollableFrame(CTkBase):
    ALLOWED = CTkBase.CORE | {"scrollbar_fg_color", "scrollbar_button_color", "scrollbar_button_hover_color",
                              "label_fg_color", "label_text_color", "label_text", "label_font", "label_anchor",
                              "orientation"}


class CTkButton(CTkBase):
    ALLOWED = CTkBase.CORE | {"border_spacing", "hover_color", "text_color", "text_color_disabled",
                              "round_width_to_even_numbers", "round_height_to_even_numbers", "text", "font",
                              "textvariable", "image", "state", "hover", "command", "compound", "anchor"}


class CTkEntry(CTkBase):
    ALLOWED = CTkBase.CORE | {"text_color", "placeholder_text_color", "textvariable", "placeholder_text", "font",
                              "state", "exportselection", "insertborderwidth", "insertofftime", "insertontime",
                              "insertwidth", "justify", "selectborderwidth", "show", "takefocus", "validate",
                              "validatecommand", "xscrollcommand"}


class CTkSwitch(CTkBase):
    ALLOWED = CTkBase.CORE | {"switch_width", "switch_height", "button_length", "progress_color", "button_color",
                              "button_hover_color", "text_color", "text_color_disabled", "text", "font",
                              "textvariable", "onvalue", "offvalue", "variable", "hover", "command", "state"}


class CTkCheckBox(CTkBase):
    ALLOWED = CTkBase.CORE | {"checkbox_width", "checkbox_height", "hover_color", "checkmark_color", "text_color",
                              "text_color_disabled", "text", "font", "textvariable", "state", "hover", "command",
                              "onvalue", "offvalue", "variable"}


class CTkOptionMenu(CTkBase):
    ALLOWED = {"width", "height", "corner_radius", "bg_color", "fg_color", "button_color", "button_hover_color",
               "text_color", "text_color_disabled", "dropdown_fg_color", "dropdown_hover_color",
               "dropdown_text_color", "font", "dropdown_font", "values", "variable", "state", "hover", "command",
               "dynamic_resizing", "anchor"}

    def __init__(self, master=None, **kw):
        super().__init__(master, **kw)
        values = kw.get("values") or ["CTkOptionMenu"]
        self.value = values[0]

    def set(self, value):
        self.value = value

    def get(self):
        return self.value


class CTkProgressBar(CTkBase):
    ALLOWED = CTkBase.CORE | {"progress_color", "orientation", "mode", "determinate_speed", "indeterminate_speed",
                              "variable"}

    def set(self, value):
        self.value = value


class CTkScrollbar(CTkBase):
    ALLOWED = {"width", "height", "corner_radius", "border_spacing", "minimum_pixel_length", "bg_color", "fg_color",
               "button_color", "button_hover_color", "hover", "command", "orientation"}

    def set(self, first, last):
        return None


class CTkFontFake:
    def __init__(self, master=None, family=None, size=None, weight=None, slant="roman", underline=False,
                 overstrike=False):
        self.family, self.size, self.weight = family, size, weight


def build_ctk():
    module = types.ModuleType("customtkinter")
    for cls in (CTk, CTkToplevel, CTkFrame, CTkScrollableFrame, CTkButton, CTkEntry, CTkSwitch, CTkCheckBox,
                CTkOptionMenu, CTkProgressBar, CTkScrollbar):
        setattr(module, cls.__name__, cls)
    module.CTkFont = CTkFontFake
    module.set_appearance_mode = lambda mode: None
    return module


def install(with_ctk=True):
    for name, module in build_modules().items():
        sys.modules[name] = module
    if with_ctk:
        sys.modules["customtkinter"] = build_ctk()
    else:
        sys.modules.pop("customtkinter", None)
