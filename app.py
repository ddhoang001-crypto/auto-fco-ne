"""Giao diện Windows để hiệu chỉnh và chạy lượt nâng cấp thẻ."""

from __future__ import annotations

import copy
import json
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from core import (
    capture_window,
    check_first_step,
    enable_dpi_awareness,
    make_guard,
    run_profile,
    single_instance,
    validate_profile,
)
from options import (
    DEFAULT_MATERIAL_COUNT,
    DESTINATION_LEVELS,
    FLAG_KEYS,
    MAX_ATTEMPTS,
    MAX_MATERIALS,
    read_options,
)


BACKGROUND = "#edf3f7"
PANEL = "#ffffff"
INK = "#152838"
MUTED = "#42596b"
ACCENT = "#087e72"
HEADER = "#112d42"
BORDER = "#c8d7e2"
COUNTDOWN_MS = 5000
PROFILE_LIMIT = 24 * 1024 * 1024
PROFILE_PATH = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "FCUpgrade" / "profile.json"
MATERIAL_COUNTS = tuple(range(1, MAX_MATERIALS + 1))
RESULT_LABELS = {
    "success": "Thành công +1 cấp",
    "success_jump": "Thành công +2 cấp (tùy chọn)",
    "failure": "Thất bại",
}


def empty_profile() -> dict:
    return {"window": None, "levels": {}}


def read_profile(path: Path) -> dict:
    with path.open("rb") as handle:
        payload = handle.read(PROFILE_LIMIT + 1)
    if len(payload) > PROFILE_LIMIT:
        raise ValueError("Tệp hồ sơ vượt quá giới hạn 24 MB.")
    profile = json.loads(payload)
    if not isinstance(profile, dict) or "window" not in profile or not isinstance(profile.get("levels"), dict):
        raise ValueError("Tệp không đúng định dạng hồ sơ hiệu chỉnh.")
    window = profile.get("window")
    if window is not None:
        if not isinstance(window, dict) or not isinstance(window.get("title"), str):
            raise ValueError("Hồ sơ thiếu tên cửa sổ.")
        size = window.get("size")
        if not isinstance(size, list) or len(size) != 2 or any(
            type(dimension) is not int or dimension <= 0 for dimension in size
        ):
            raise ValueError("Kích thước cửa sổ trong hồ sơ không hợp lệ.")
    for key, settings in profile["levels"].items():
        if key not in {str(level) for level in range(1, 13)} or not isinstance(settings, dict):
            raise ValueError("Hồ sơ chứa cấp thẻ không hợp lệ.")
        if not isinstance(settings.get("steps"), list) or any(
            not isinstance(step, dict) for step in settings["steps"]
        ):
            raise ValueError("Danh sách bước thao tác không hợp lệ.")
        if any(type(step.get("uses_material", False)) is not bool for step in settings["steps"]):
            raise ValueError("Phân loại bước chọn phôi trong hồ sơ không hợp lệ.")
        if any(
            settings.get(kind) is not None and not isinstance(settings[kind], dict)
            for kind in RESULT_LABELS
        ):
            raise ValueError("Mẫu kết quả trong hồ sơ không hợp lệ.")
    read_options(profile)
    return profile


def write_profile(path: Path, profile: dict) -> None:
    payload = json.dumps(profile, ensure_ascii=False, indent=2)
    if len(payload.encode("utf-8")) > PROFILE_LIMIT:
        raise ValueError("Hồ sơ vượt quá 24 MB. Hãy dùng vùng nhận diện nhỏ hơn.")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(payload, encoding="utf-8")
    temporary.replace(path)


class CalibrationDialog(tk.Toplevel):
    """Đánh dấu một vùng nhận diện và một điểm click trên ảnh chụp."""

    def __init__(self, parent, screenshot, kind, label, on_save, *, uses_material=False):
        super().__init__(parent)
        self.title("Hiệu chỉnh – " + (RESULT_LABELS.get(kind) or "Bước thao tác"))
        self.transient(parent)
        self.configure(background=BACKGROUND)
        self.screenshot = screenshot
        self.kind = kind
        self.on_save = on_save
        self.mode = tk.StringVar(value="guard")
        self.label = tk.StringVar(value=label)
        self.use_point = tk.BooleanVar(value=kind == "step")
        self.uses_material = tk.BooleanVar(value=uses_material)
        self.box = None
        self.point = None
        self.drag_start = None

        options = ttk.Frame(self, padding=(14, 10), style="Body.TFrame")
        options.pack(fill="x")
        if kind == "step":
            ttk.Label(options, text="Tên bước", style="Body.TLabel").pack(side="left")
            entry = ttk.Entry(options, width=26, textvariable=self.label)
            entry.pack(side="left", padx=(8, 16))
            ttk.Checkbutton(options, text="Chọn phôi", variable=self.uses_material).pack(
                side="left", padx=(0, 16)
            )
        ttk.Radiobutton(options, text="Kéo vùng nhận diện", variable=self.mode, value="guard").pack(
            side="left", padx=(0, 12)
        )
        self.point_button = ttk.Radiobutton(
            options, text="Chọn điểm click", variable=self.mode, value="point"
        )
        self.point_button.pack(side="left")
        if kind in ("success", "success_jump", "failure"):
            ttk.Checkbutton(
                options,
                text="Click để đóng kết quả",
                variable=self.use_point,
                command=self._toggle_point,
            ).pack(side="left", padx=(12, 0))
        hint = {
            "step": "Khoanh vùng chữ hoặc nút xác định màn hình cần thấy trước khi click.",
            "success": "Khoanh vùng chứa cả dấu hiệu thành công và cấp thẻ mới.",
            "success_jump": "Khoanh vùng chứa dấu hiệu thành công và cấp thẻ tăng hai mức.",
            "failure": "Khoanh vùng thông báo thất bại. Bật «Click để đóng kết quả» và chọn nút đóng "
                       "nếu muốn chế độ đập liên tục tiếp tục sau khi thất bại.",
        }[kind]
        ttk.Label(self, text=hint, style="Body.TLabel").pack(anchor="w", padx=14, pady=(0, 8))

        preview = screenshot.copy()
        preview.thumbnail(
            (max(300, min(self.winfo_screenwidth() - 80, 1280)), max(200, self.winfo_screenheight() - 230)),
            Image.Resampling.LANCZOS,
        )
        self.preview_size = preview.size
        self.photo = ImageTk.PhotoImage(preview, master=self)
        self.canvas = tk.Canvas(
            self,
            width=preview.width,
            height=preview.height,
            highlightthickness=0,
            cursor="crosshair",
            background=INK,
        )
        self.canvas.pack(padx=14)
        self.canvas.create_image(0, 0, image=self.photo, anchor="nw")
        self.canvas.bind("<ButtonPress-1>", self._press)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)

        footer = ttk.Frame(self, padding=(14, 10), style="Body.TFrame")
        footer.pack(fill="x")
        self.selection = tk.StringVar(value="Chưa chọn vùng nhận diện")
        ttk.Label(footer, textvariable=self.selection, style="Body.TLabel").pack(side="left")
        ttk.Button(footer, text="Lưu mẫu", style="Accent.TButton", command=self._save).pack(side="right")
        ttk.Button(footer, text="Hủy", command=self.destroy).pack(side="right", padx=8)
        self._toggle_point()
        self.grab_set()

    def _toggle_point(self):
        self.point_button.state(["!disabled"] if self.use_point.get() else ["disabled"])
        if not self.use_point.get():
            self.mode.set("guard")
            self.canvas.delete("point")
            self.point = None
        self._describe()

    def _canvas_position(self, event):
        width, height = self.preview_size
        return max(0, min(event.x, width - 1)), max(0, min(event.y, height - 1))

    def _original_position(self, x, y):
        width, height = self.preview_size
        return (x * self.screenshot.width // width, y * self.screenshot.height // height)

    def _press(self, event):
        position = self._canvas_position(event)
        if self.mode.get() == "point":
            self.point = list(self._original_position(*position))
            self.canvas.delete("point")
            x, y = position
            self.canvas.create_oval(x - 7, y - 7, x + 7, y + 7, outline="#ffcd55", width=3, tags="point")
            self._describe()
            return
        self.drag_start = position
        self._drag(event)

    def _drag(self, event):
        if self.drag_start is None:
            return
        self.canvas.delete("selection")
        self.canvas.create_rectangle(
            *self.drag_start, *self._canvas_position(event), outline="#23edbd", width=3, tags="selection"
        )

    def _release(self, event):
        if self.drag_start is None:
            return
        x0, y0 = self._original_position(*self.drag_start)
        x1, y1 = self._original_position(*self._canvas_position(event))
        self.drag_start = None
        left, right = sorted((x0, x1))
        top, bottom = sorted((y0, y1))
        self.box = [left, top, right - left + 1, bottom - top + 1]
        self._describe()
        if self.use_point.get() and self.point is None and right - left >= 11 and bottom - top >= 9:
            self.mode.set("point")

    def _describe(self):
        region = f"Vùng {self.box[2]} × {self.box[3]} px" if self.box else "Chưa chọn vùng"
        point = f"Điểm {self.point[0]}, {self.point[1]}" if self.point else "Chưa chọn điểm"
        self.selection.set(f"{region}  ·  {point}" if self.use_point.get() else region)

    def _save(self):
        if not self.box or self.box[2] < 12 or self.box[3] < 10:
            messagebox.showerror("Vùng nhận diện", "Khoanh vùng ít nhất 12 × 10 px.", parent=self)
            return
        if self.box[2] > 600 or self.box[3] > 600:
            messagebox.showerror("Vùng nhận diện", "Khoanh vùng tối đa 600 × 600 px.", parent=self)
            return
        if self.use_point.get() and self.point is None:
            messagebox.showerror("Điểm click", "Chọn vị trí sẽ click trên ảnh.", parent=self)
            return
        label = self.label.get().strip()
        if self.kind == "step" and not label:
            messagebox.showerror("Tên bước", "Nhập tên để dễ nhận ra bước thao tác.", parent=self)
            return
        try:
            item = {
                "guard": make_guard(self.screenshot, self.box),
                "point": self.point if self.use_point.get() else None,
            }
        except (ValueError, RuntimeError) as error:
            messagebox.showerror("Không tạo được mẫu", str(error), parent=self)
            return
        if self.kind == "step":
            item["label"] = label
            item["uses_material"] = self.uses_material.get()
        self.on_save(item)
        self.destroy()


class UpgradeApp:
    def __init__(self, root):
        self.root = root
        self.root.title("FC Online · Nâng cấp thẻ")
        self.root.geometry("900x650")
        self.root.minsize(790, 570)
        self.root.configure(background=BACKGROUND)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self.profile = empty_profile()
        self.level = tk.StringVar(value="1")
        self.start = tk.StringVar(value="1")
        self.target = tk.StringVar(value="13")
        self.max_attempts = tk.StringVar(value="50")
        self.window_summary = tk.StringVar()
        self.result_summary = tk.StringVar()
        self.status = tk.StringVar(value="Sẵn sàng")
        self.option_toggles = {key: tk.BooleanVar(value=False) for key in FLAG_KEYS}
        self.floor_level = tk.StringVar(value="1")
        self.material_counts = {str(level): tk.StringVar() for level in DESTINATION_LEVELS}
        self.bulk_count = tk.StringVar(value=str(DEFAULT_MATERIAL_COUNT))
        self.running = False
        self.capturing = False
        self.closing = False
        self.stop_event = threading.Event()
        self.messages = queue.Queue()

        self._style()
        self._layout()
        error = self._load_default()
        self._load_options()
        self._refresh()
        if error:
            self._log(error)
        self.root.after(80, self._poll)

    def _style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=INK)
        style.configure("TButton", padding=(10, 6), background=PANEL)
        style.map("TButton", background=[("active", "#dce9ef")])
        style.configure("Accent.TButton", background=ACCENT, foreground=PANEL, padding=(12, 7))
        style.map(
            "Accent.TButton",
            background=[("disabled", "#aebfc8"), ("active", "#09685f")],
            foreground=[("disabled", INK)],
        )
        style.configure("Body.TFrame", background=BACKGROUND)
        style.configure("Body.TLabel", background=BACKGROUND)
        style.configure("Muted.TLabel", background=BACKGROUND, foreground=MUTED)
        style.configure("TRadiobutton", background=BACKGROUND)
        style.configure("TCheckbutton", background=BACKGROUND)
        style.configure("TNotebook", background=BACKGROUND, borderwidth=0)
        style.configure("TNotebook.Tab", background="#dce7ee", padding=(18, 8))
        style.map("TNotebook.Tab", background=[("selected", PANEL)])

    def _layout(self):
        header = tk.Frame(self.root, background=HEADER, padx=24, pady=15)
        header.pack(fill="x")
        tk.Label(
            header,
            text="Nâng cấp thẻ FC Online",
            foreground=PANEL,
            background=HEADER,
            font=("Segoe UI Semibold", 23),
        ).pack(anchor="w")
        tk.Label(
            header,
            textvariable=self.window_summary,
            foreground="#c5d7e3",
            background=HEADER,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(3, 0))

        self.tabs = ttk.Notebook(self.root)
        self.tabs.pack(fill="both", expand=True, padx=18, pady=(14, 0))
        self.setup_tab = ttk.Frame(self.tabs, padding=14, style="Body.TFrame")
        self.rules_tab = ttk.Frame(self.tabs, padding=14, style="Body.TFrame")
        self.run_tab = ttk.Frame(self.tabs, padding=14, style="Body.TFrame")
        self.tabs.add(self.setup_tab, text="Hiệu chỉnh")
        self.tabs.add(self.rules_tab, text="Quy tắc phôi")
        self.tabs.add(self.run_tab, text="Lượt chạy")
        self._editor()
        self._rules()
        self._controls()

        footer = ttk.Frame(self.root, style="Body.TFrame", padding=(20, 7))
        footer.pack(fill="x")
        ttk.Label(footer, textvariable=self.status, style="Muted.TLabel").pack(side="left")
        ttk.Label(footer, text="F8 để dừng", style="Muted.TLabel").pack(side="right")

    def _editor(self):
        row = ttk.Frame(self.setup_tab, style="Body.TFrame")
        row.pack(fill="x")
        ttk.Label(row, text="Cấp thẻ hiện tại", style="Body.TLabel").pack(side="left")
        combo = ttk.Combobox(row, textvariable=self.level, values=list(range(1, 13)), width=4, state="readonly")
        combo.pack(side="left", padx=(8, 14))
        combo.bind("<<ComboboxSelected>>", lambda _: self._refresh())
        ttk.Button(row, text="Sao chép từ cấp trước", command=self._copy_previous).pack(side="left")
        ttk.Button(row, text="Nhập hồ sơ", command=self._import).pack(side="right")
        ttk.Button(row, text="Xuất hồ sơ", command=self._export).pack(side="right", padx=6)
        ttk.Button(row, text="Hồ sơ mới", command=self._new).pack(side="right")

        ttk.Label(
            self.setup_tab,
            text="Mở màn hình cần ghi trong FC Online. Sau khi bấm chụp, bạn có 5 giây để chuyển về game.",
            style="Muted.TLabel",
            wraplength=720,
        ).pack(anchor="w", pady=(10, 8))
        listing = ttk.Frame(self.setup_tab, style="Body.TFrame")
        listing.pack(fill="both", expand=True)
        self.step_list = tk.Listbox(
            listing, height=6, exportselection=False, borderwidth=0, highlightthickness=1,
            highlightbackground=BORDER, font=("Segoe UI", 11), background=PANEL,
            foreground=INK, selectbackground="#c9e8e3", selectforeground=INK,
        )
        self.step_list.pack(fill="both", expand=True, side="left")
        scrollbar = ttk.Scrollbar(listing, orient="vertical", command=self.step_list.yview)
        scrollbar.pack(fill="y", side="left")
        self.step_list.configure(yscrollcommand=scrollbar.set)
        self.step_list.bind("<Double-Button-1>", lambda _: self._edit_step())

        buttons = ttk.Frame(listing, style="Body.TFrame", padding=(10, 0, 0, 0))
        buttons.pack(side="left", fill="y")
        ttk.Button(
            buttons, text="Chụp bước mới", style="Accent.TButton", command=self._add_step
        ).pack(fill="x", pady=(0, 3))
        ttk.Button(buttons, text="Chụp lại bước", command=self._edit_step).pack(fill="x", pady=3)
        ttk.Button(buttons, text="Dời lên", command=lambda: self._move_step(-1)).pack(fill="x", pady=3)
        ttk.Button(buttons, text="Dời xuống", command=lambda: self._move_step(1)).pack(fill="x", pady=3)
        ttk.Button(buttons, text="Xóa bước", command=self._delete_step).pack(fill="x", pady=3)

        ttk.Label(self.setup_tab, textvariable=self.result_summary, style="Body.TLabel").pack(
            anchor="w", pady=(12, 6)
        )
        outcomes = ttk.Frame(self.setup_tab, style="Body.TFrame")
        outcomes.pack(fill="x")
        for key, label in RESULT_LABELS.items():
            button = ttk.Button(outcomes, text=label, command=lambda kind=key: self._capture(kind))
            button.pack(side="left", padx=(0, 6))
            if key == "success_jump":
                self.jump_button = button
        self.remove_jump_button = ttk.Button(outcomes, text="Xóa mẫu +2", command=self._clear_jump)
        self.remove_jump_button.pack(side="left")

        ttk.Label(
            self.setup_tab,
            text="Xếp các bước theo thứ tự trong game. Đặt tên bước bấm nút Nâng cấp cuối là «Xác nhận nâng cấp».",
            style="Muted.TLabel",
            wraplength=720,
        ).pack(anchor="w", pady=(6, 0))

    def _rules(self):
        ttk.Checkbutton(
            self.rules_tab, text="Áp dụng số phôi theo cấp đích",
            variable=self.option_toggles["enforce_material_counts"], command=self._save_options,
        ).pack(anchor="w")
        ttk.Label(
            self.rules_tab,
            text="Khi bật quy tắc, số bước Chọn phôi trong Hiệu chỉnh phải bằng số phôi đã đặt. "
                 "Ví dụ lượt nâng từ +6 lên +7 dùng quy tắc của +7.",
            style="Muted.TLabel", wraplength=720,
        ).pack(anchor="w", pady=(6, 15))

        counts = ttk.Frame(self.rules_tab, style="Body.TFrame")
        counts.pack(anchor="w")
        for index, (level, value) in enumerate(self.material_counts.items()):
            row, column = divmod(index, 6)
            holder = ttk.Frame(counts, padding=(0, 0, 16, 12), style="Body.TFrame")
            holder.grid(row=row, column=column, sticky="w")
            ttk.Label(holder, text=f"Lên +{level}", style="Body.TLabel").pack(anchor="w", pady=(0, 3))
            combo = ttk.Combobox(holder, textvariable=value, values=MATERIAL_COUNTS, width=5,
                                 state="readonly")
            combo.pack(anchor="w")
            combo.bind("<<ComboboxSelected>>", lambda _: self._save_options())

        bulk = ttk.Frame(self.rules_tab, style="Body.TFrame")
        bulk.pack(anchor="w", pady=(5, 0))
        ttk.Label(bulk, text="Số phôi mỗi lượt", style="Body.TLabel").pack(side="left")
        ttk.Combobox(bulk, textvariable=self.bulk_count, values=MATERIAL_COUNTS, width=5,
                     state="readonly").pack(side="left", padx=(8, 10))
        ttk.Button(bulk, text="Điền cho mọi cấp", command=self._fill_material_counts).pack(side="left")

    def _controls(self):
        row = ttk.Frame(self.run_tab, style="Body.TFrame")
        row.pack(fill="x")
        for caption, variable, top in (
            ("Thẻ hiện tại", self.start, 13),
            ("Mức mục tiêu", self.target, 13),
        ):
            holder = ttk.Frame(row, style="Body.TFrame", padding=(0, 0, 20, 0))
            holder.pack(side="left")
            ttk.Label(holder, text=caption, style="Body.TLabel").pack(anchor="w", pady=(0, 4))
            ttk.Combobox(holder, textvariable=variable, values=list(range(1, top + 1)), width=7,
                         state="readonly").pack(anchor="w")
        holder = ttk.Frame(row, style="Body.TFrame", padding=(0, 0, 20, 0))
        holder.pack(side="left")
        ttk.Label(holder, text="Số lượt tối đa", style="Body.TLabel").pack(anchor="w", pady=(0, 4))
        ttk.Spinbox(holder, textvariable=self.max_attempts, from_=1, to=MAX_ATTEMPTS, width=7).pack(anchor="w")

        continuous = ttk.Frame(self.run_tab, style="Body.TFrame")
        continuous.pack(fill="x", pady=(12, 0))
        ttk.Checkbutton(
            continuous, text="Đập liên tục (thất bại vẫn tiếp tục)",
            variable=self.option_toggles["continue_on_failure"], command=self._save_options,
        ).pack(side="left")
        ttk.Label(continuous, text="Dừng nếu tụt dưới", style="Body.TLabel").pack(side="left", padx=(18, 6))
        floor_combo = ttk.Combobox(continuous, textvariable=self.floor_level, values=list(range(1, 13)),
                                   width=4, state="readonly")
        floor_combo.pack(side="left")
        floor_combo.bind("<<ComboboxSelected>>", lambda _: self._save_options())

        ttk.Label(
            self.run_tab,
            text="Chọn cấp của thẻ đang mở. Khi cửa sổ thu nhỏ, chuyển sang FC Online trong 5 giây. "
                 "Khi tắt Đập liên tục, lượt chạy dừng ở lần thất bại đầu tiên. Khi bật, công cụ đóng "
                 "thông báo thất bại, đọc lại cấp thẻ và nâng tiếp; cần hiệu chỉnh mọi cấp từ mức "
                 "«Dừng nếu tụt dưới» đến ngay dưới mục tiêu.",
            style="Muted.TLabel",
            wraplength=720,
        ).pack(anchor="w", pady=(10, 10))
        result_options = ttk.Frame(self.run_tab, style="Body.TFrame")
        result_options.pack(fill="x", pady=(0, 10))
        for key, caption in (
            ("beep_on_result", "Âm báo kết quả"),
            ("save_result_images", "Lưu ảnh kết quả"),
        ):
            ttk.Checkbutton(
                result_options, text=caption, variable=self.option_toggles[key], command=self._save_options,
            ).pack(side="left", padx=(0, 18))
        actions = ttk.Frame(self.run_tab, style="Body.TFrame")
        actions.pack(fill="x")
        self.check_button = ttk.Button(actions, text="Kiểm tra nhận diện", command=lambda: self._start_run(False))
        self.check_button.pack(side="left")
        self.run_button = ttk.Button(
            actions, text="Bắt đầu nâng cấp", style="Accent.TButton", command=lambda: self._start_run(True)
        )
        self.run_button.pack(side="left", padx=8)
        self.stop_button = ttk.Button(actions, text="Dừng", command=self._stop, state="disabled")
        self.stop_button.pack(side="left")

        ttk.Label(self.run_tab, text="Nhật ký", style="Body.TLabel").pack(anchor="w", pady=(14, 4))
        log_frame = ttk.Frame(self.run_tab, style="Body.TFrame")
        log_frame.pack(fill="both", expand=True)
        self.log = tk.Text(
            log_frame, height=10, state="disabled", wrap="word", font=("Segoe UI", 10),
            relief="flat", background=PANEL, foreground=INK, padx=10, pady=7,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.log.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log.yview)
        scroll.pack(side="right", fill="y")
        self.log.configure(yscrollcommand=scroll.set)

    def _settings(self):
        return self.profile["levels"].get(self.level.get(), {})

    def _has_settings(self):
        has_calibration = any(
            item.get("steps") or any(item.get(kind) for kind in RESULT_LABELS)
            for item in self.profile["levels"].values()
        )
        return has_calibration or read_options(self.profile) != read_options({})

    def _load_default(self):
        if PROFILE_PATH.exists():
            try:
                self.profile = read_profile(PROFILE_PATH)
            except (OSError, ValueError) as error:
                return f"Không đọc được hồ sơ đã lưu. {error}"
        return None

    def _persist(self):
        try:
            write_profile(PROFILE_PATH, self.profile)
        except (OSError, ValueError) as error:
            messagebox.showerror("Không lưu được hồ sơ", str(error), parent=self.root)
            return
        self.status.set("Đã lưu hồ sơ")

    def _load_options(self):
        options = read_options(self.profile)
        for key, value in self.option_toggles.items():
            value.set(options[key])
        self.floor_level.set(str(options["floor_level"]))
        for level, value in self.material_counts.items():
            value.set(str(options["material_counts"][level]))

    def _save_options(self):
        options = {key: value.get() for key, value in self.option_toggles.items()}
        options["floor_level"] = int(self.floor_level.get())
        options["material_counts"] = {
            level: int(value.get()) for level, value in self.material_counts.items()
        }
        self.profile["options"] = options
        self._persist()

    def _fill_material_counts(self):
        count = self.bulk_count.get()
        for value in self.material_counts.values():
            value.set(count)
        self._save_options()

    def _refresh(self, select=None):
        settings = self._settings()
        window = self.profile["window"]
        if window is None:
            self.window_summary.set("Chưa gắn cửa sổ game")
        else:
            self.window_summary.set(f'{window["title"]}  ·  {window["size"][0]} × {window["size"][1]} px')
        self.step_list.delete(0, tk.END)
        steps = settings.get("steps", [])
        for line, item in enumerate(steps, start=1):
            label = str(item.get("label") or "Bước thao tác")
            if item.get("uses_material"):
                label += "  ·  Chọn phôi"
            self.step_list.insert(tk.END, f"{line:02d}    {label}")
        if select is not None and steps:
            index = min(select, len(steps) - 1)
            self.step_list.selection_set(index)
            self.step_list.see(index)

        required = ["success", "failure"]
        result_status = [
            f'{RESULT_LABELS[kind]}: {"đã chụp" if settings.get(kind) else "chưa chụp"}'
            for kind in required
        ]
        if settings.get("success_jump"):
            result_status.append("Đã chụp mẫu +2 cấp")
        self.result_summary.set("  ·  ".join(result_status))
        self.jump_button.state(["!disabled"] if int(self.level.get()) <= 11 else ["disabled"])
        self.remove_jump_button.state(["!disabled"] if settings.get("success_jump") else ["disabled"])

    def _import(self):
        if self.capturing:
            return
        file = filedialog.askopenfilename(
            title="Nhập hồ sơ", filetypes=[("Hồ sơ hiệu chỉnh", "*.json")], parent=self.root
        )
        if not file:
            return
        try:
            self.profile = read_profile(Path(file))
        except (OSError, ValueError) as error:
            messagebox.showerror("Không nhập được hồ sơ", str(error), parent=self.root)
            return
        self._persist()
        self._load_options()
        self._refresh()

    def _export(self):
        file = filedialog.asksaveasfilename(
            title="Xuất hồ sơ", defaultextension=".json", initialfile="fc-upgrade.json",
            filetypes=[("Hồ sơ hiệu chỉnh", "*.json")], parent=self.root,
        )
        if not file:
            return
        try:
            write_profile(Path(file), self.profile)
        except (OSError, ValueError) as error:
            messagebox.showerror("Không xuất được hồ sơ", str(error), parent=self.root)
            return
        self.status.set("Đã xuất hồ sơ")

    def _new(self):
        if self.capturing:
            return
        if self._has_settings() and not messagebox.askyesno(
            "Tạo hồ sơ mới",
            "Thay thế hồ sơ hiện tại? Bạn có thể xuất hồ sơ trước khi thay thế.",
            parent=self.root,
        ):
            return
        self.profile = empty_profile()
        self._persist()
        self._load_options()
        self._refresh()

    def _copy_previous(self):
        if self.capturing:
            return
        current = int(self.level.get())
        previous = self.profile["levels"].get(str(current - 1))
        if not previous or not previous.get("steps"):
            self.status.set("Chưa có bước thao tác ở cấp trước")
            return
        settings = self._settings()
        if settings.get("steps") and not messagebox.askyesno(
            "Sao chép các bước", "Thay thế danh sách bước của cấp đang chọn?", parent=self.root
        ):
            return
        current_settings = self.profile["levels"].setdefault(self.level.get(), {"steps": []})
        current_settings["steps"] = copy.deepcopy(previous["steps"])
        self._persist()
        self._refresh()
        self.status.set("Đã sao chép. Chụp lại các bước có dấu hiệu thay đổi theo cấp.")

    def _selection(self):
        selected = self.step_list.curselection()
        if not selected:
            self.status.set("Chọn một bước trong danh sách")
            return None
        return selected[0]

    def _add_step(self):
        new_index = len(self._settings().get("steps", []))
        if new_index >= 40:
            self.status.set("Mỗi cấp hỗ trợ tối đa 40 bước.")
            return
        self._capture("step", label=f"Bước {new_index + 1}")

    def _edit_step(self):
        index = self._selection()
        if index is not None:
            step = self._settings()["steps"][index]
            self._capture("step", index, step.get("label", ""), uses_material=step.get("uses_material", False))

    def _move_step(self, direction):
        if self.capturing:
            return
        index = self._selection()
        if index is None:
            return
        steps = self._settings()["steps"]
        destination = index + direction
        if 0 <= destination < len(steps):
            steps[destination], steps[index] = steps[index], steps[destination]
            self._persist()
            self._refresh(destination)

    def _delete_step(self):
        if self.capturing:
            return
        index = self._selection()
        if index is not None:
            self._settings()["steps"].pop(index)
            self._persist()
            self._refresh(index)

    def _clear_jump(self):
        if self.capturing:
            return
        settings = self._settings()
        if settings.pop("success_jump", None) is not None:
            self._persist()
            self._refresh()

    def _capture(self, kind, index=None, label="", *, uses_material=False):
        if self.running or self.capturing or (kind == "success_jump" and int(self.level.get()) > 11):
            return
        self.capturing = True
        level_key = self.level.get()
        self.status.set("Đang đợi bạn chuyển sang cửa sổ game…")
        self.root.iconify()

        def capture():
            try:
                window, screenshot = capture_window()
            except Exception as error:
                self.capturing = False
                self.root.deiconify()
                self.status.set("Chụp cửa sổ thất bại")
                messagebox.showerror("Không chụp được cửa sổ", str(error), parent=self.root)
                return
            self.capturing = False
            self.root.deiconify()
            self.root.lift()
            bound = self.profile["window"]
            if bound is not None and bound != window:
                self.status.set("Cửa sổ không khớp hồ sơ")
                messagebox.showerror(
                    "Cửa sổ không khớp",
                    "Hãy mở đúng cửa sổ game ở kích thước đã hiệu chỉnh. Khi đổi kích thước, tạo hồ sơ mới.",
                    parent=self.root,
                )
                return
            if window["title"] == self.root.title():
                self.status.set("Hãy chuyển sang cửa sổ game trong 5 giây")
                return

            def save(item):
                self.profile["window"] = window
                settings = self.profile["levels"].setdefault(level_key, {"steps": []})
                if kind != "step":
                    settings[kind] = item
                elif index is None:
                    settings["steps"].append(item)
                else:
                    settings["steps"][index] = item
                self._persist()
                self._refresh(index if index is not None else len(settings["steps"]) - 1)

            self.status.set("Đang hiệu chỉnh mẫu")
            CalibrationDialog(self.root, screenshot, kind, label, save, uses_material=uses_material)

        self.root.after(COUNTDOWN_MS, capture)

    def _log(self, text):
        self.status.set(text)
        self.log.configure(state="normal")
        self.log.insert(tk.END, text + "\n")
        self.log.configure(state="disabled")
        self.log.see(tk.END)

    def _start_run(self, real_run):
        if self.running or self.capturing:
            return
        start, target = int(self.start.get()), int(self.target.get())
        try:
            max_attempts = int(self.max_attempts.get())
        except ValueError:
            max_attempts = 0
        if not 1 <= max_attempts <= MAX_ATTEMPTS:
            self._log(f"Số lượt tối đa phải là số từ 1 đến {MAX_ATTEMPTS}.")
            return
        if start == 13:
            self._log("Thẻ đã ở mức +13.")
            return
        if real_run and start >= target:
            self._log("Mức mục tiêu phải cao hơn cấp thẻ hiện tại và không vượt quá +13.")
            return
        if not self.profile["window"] or not self.profile["levels"].get(str(start), {}).get("steps"):
            self._log(f"Hãy hiệu chỉnh cửa sổ và bước đầu cho thẻ +{start}.")
            return
        if real_run:
            try:
                validate_profile(self.profile, start, target)
            except (RuntimeError, ValueError) as error:
                self._log(str(error))
                return
        self.running = True
        self.stop_event.clear()
        self.check_button.state(["disabled"])
        self.run_button.state(["disabled"])
        self.stop_button.state(["!disabled"])
        snapshot = copy.deepcopy(self.profile)
        self._log("Bạn có 5 giây để chuyển sang cửa sổ FC Online.")
        self.root.iconify()

        def work():
            def callback(message):
                self.messages.put(("status", str(message)))

            try:
                if real_run:
                    run_profile(snapshot, start, target, max_attempts, self.stop_event, callback)
                else:
                    check_first_step(snapshot, start, self.stop_event, callback)
            except Exception as error:
                self.messages.put(("status", str(error)))
            finally:
                self.messages.put(("done", None))

        def launch():
            if self.stop_event.is_set():
                self.messages.put(("done", None))
                return
            threading.Thread(target=work, daemon=True).start()

        self.root.after(COUNTDOWN_MS, launch)

    def _stop(self):
        if self.running:
            self.stop_event.set()
            self._log("Đã yêu cầu dừng.")

    def _poll(self):
        while True:
            try:
                kind, message = self.messages.get_nowait()
            except queue.Empty:
                break
            if kind == "status":
                self._log(message)
                continue
            self.running = False
            if self.closing:
                self.root.destroy()
                return
            self.stop_button.state(["disabled"])
            self.check_button.state(["!disabled"])
            self.run_button.state(["!disabled"])
            self.root.deiconify()
            self.root.lift()
        self.root.after(80, self._poll)

    def _close(self):
        if self.running:
            self.closing = True
            self._stop()
        else:
            self.root.destroy()


def main():
    enable_dpi_awareness()
    with single_instance() as available:
        root = tk.Tk()
        if not available:
            root.withdraw()
            messagebox.showinfo(
                "Công cụ đang mở", "Hãy dùng cửa sổ nâng cấp thẻ đang mở.", parent=root
            )
            root.destroy()
            return
        UpgradeApp(root)
        root.mainloop()


if __name__ == "__main__":
    main()
