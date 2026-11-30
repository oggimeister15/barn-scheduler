# app.py
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import calendar
from functools import partial
import csv
import os
import sys
import tempfile
from tkinter.filedialog import asksaveasfilename

from database import (
    initialize_database,
    get_all_staff,
    get_availability_for_month,
    set_availability,
    save_schedule_for_day,
    load_schedule_for_month,
)
from models import Staff
from scheduler import fill_openings


# ============================================================
# MAIN APPLICATION CLASS
# ============================================================

class BarnSchedulerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Barn Scheduler Pro")
        # Start at a size that fits common laptop displays; users can still resize/maximize.
        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        start_w = min(1280, max(900, screen_w - 80))
        start_h = min(760, max(600, screen_h - 100))
        self.geometry(f"{start_w}x{start_h}")
        self.minsize(900, 600)
        self.pages = {}

        initialize_database()

        self._build_layout()
        self._create_pages()
        self.show_page("Dashboard")

    def get_all_staff_names(self):
        return [row[1] for row in get_all_staff()]

    def get_staff_id_by_name(self, name):
        for staff_id, staff_name, *rest in get_all_staff():
            if staff_name == name:
                return staff_id
        return None

    def get_availability_for_staff_month(self, staff_id, year, month):
        raws = get_availability_for_month(year, month)
        return {date: code for sid, date, code in raws if sid == staff_id}

    def _build_layout(self):
        self.sidebar = tk.Frame(self, bg="#2f3b52", width=220)
        self.sidebar.pack(side="left", fill="y")

        right = tk.Frame(self, bg="#f5f5f5")
        right.pack(side="right", fill="both", expand=True)

        self.header = tk.Frame(right, bg="#ffffff", height=60)
        self.header.pack(side="top", fill="x")

        self.header_label = tk.Label(
            self.header,
            text="Barn Scheduler Pro",
            font=("Segoe UI", 16, "bold"),
            bg="#ffffff",
            fg="#333333",
        )
        self.header_label.pack(side="left", padx=20, pady=10)

        self.content = tk.Frame(right, bg="#f5f5f5")
        self.content.pack(side="top", fill="both", expand=True)

        btn_cfg = {
            "bg": "#2f3b52",
            "fg": "#ffffff",
            "activebackground": "#3f4b68",
            "activeforeground": "#ffffff",
            "bd": 0,
            "font": ("Segoe UI", 11),
            "anchor": "w",
            "padx": 20,
            "pady": 10,
        }

        tk.Button(self.sidebar, text="Dashboard", command=lambda: self.show_page("Dashboard"), **btn_cfg).pack(fill="x")
        tk.Button(self.sidebar, text="Staff", command=lambda: self.show_page("Staff"), **btn_cfg).pack(fill="x")
        tk.Button(self.sidebar, text="Availability", command=lambda: self.show_page("Availability"), **btn_cfg).pack(fill="x")
        tk.Button(self.sidebar, text="Manual Schedule", command=lambda: self.show_page("Manual"), **btn_cfg).pack(fill="x")
        tk.Button(self.sidebar, text="Printable Schedule", command=lambda: self.show_page("Printable"), **btn_cfg).pack(fill="x")

    def _create_pages(self):
        self.pages["Dashboard"] = DashboardPage(self.content, self)
        self.pages["Staff"] = StaffPage(self.content, self)
        self.pages["Availability"] = AvailabilityPage(self.content, self)
        self.pages["Manual"] = ManualPage(self.content, self)
        self.pages["Printable"] = PrintableSchedulePage(self.content, self)

        for page in self.pages.values():
            page.frame.place(relx=0, rely=0, relwidth=1, relheight=1)

    def show_page(self, name: str):
        page = self.pages.get(name)
        if page:
            self.header_label.config(text=f"Barn Scheduler Pro — {name}")
            page.frame.lift()
            if hasattr(page, "on_show"):
                page.on_show()


# ============================================================
# DASHBOARD PAGE
# ============================================================

class DashboardPage:
    def __init__(self, parent, app: BarnSchedulerApp):
        self.app = app
        self.frame = tk.Frame(parent, bg="#f5f5f5")

        label = tk.Label(
            self.frame,
            text="Welcome to Barn Scheduler Pro",
            font=("Segoe UI", 18, "bold"),
            bg="#f5f5f5",
            fg="#333333",
        )
        label.pack(pady=40)

        info = tk.Label(
            self.frame,
            text="Use the sidebar to manage staff, availability, and build schedules.",
            font=("Segoe UI", 12),
            bg="#f5f5f5",
            fg="#555555",
        )
        info.pack()


# ============================================================
# STAFF PAGE
# ============================================================

class StaffPage:
    def __init__(self, parent, app: BarnSchedulerApp):
        self.app = app
        self.frame = tk.Frame(parent, bg="#f5f5f5")

        label = tk.Label(
            self.frame,
            text="Staff Management",
            font=("Segoe UI", 14, "bold"),
            bg="#f5f5f5",
            fg="#333333",
        )
        label.pack(pady=20)

        form = tk.Frame(self.frame, bg="#f5f5f5")
        form.pack(pady=20)

        tk.Label(form, text="Name:", bg="#f5f5f5").grid(row=0, column=0, sticky="w")
        self.name_entry = tk.Entry(form)
        self.name_entry.grid(row=0, column=1, padx=10, pady=5)

        self.manager_var = tk.BooleanVar()
        self.assistant_var = tk.BooleanVar()
        self.staff_var = tk.BooleanVar(value=True)

        tk.Checkbutton(
            form,
            text="Manager",
            variable=self.manager_var,
            bg="#f5f5f5",
            command=self._on_position_change,
        ).grid(row=1, column=2, sticky="w")

        tk.Checkbutton(
            form,
            text="Assistant",
            variable=self.assistant_var,
            bg="#f5f5f5",
            command=self._on_position_change,
        ).grid(row=2, column=2, sticky="w")

        tk.Checkbutton(
            form,
            text="Staff",
            variable=self.staff_var,
            bg="#f5f5f5",
            command=self._on_position_change,
        ).grid(row=3, column=2, sticky="w")

        self.fixed_weekdays_var = tk.BooleanVar()
        self.fixed_weekends_var = tk.BooleanVar()
        self.morning_only_var = tk.BooleanVar()
        self.afternoon_only_var = tk.BooleanVar()
        self.fixed_schedule_var = tk.BooleanVar()

        self.active_var = tk.BooleanVar(value=True)
        self.inactive_var = tk.BooleanVar(value=False)

        self.weekday_vars = {
            "Mon": tk.BooleanVar(),
            "Tue": tk.BooleanVar(),
            "Wed": tk.BooleanVar(),
            "Thu": tk.BooleanVar(),
            "Fri": tk.BooleanVar(),
            "Sat": tk.BooleanVar(),
            "Sun": tk.BooleanVar(),
        }

        tk.Checkbutton(
            form,
            text="Fixed Weekdays",
            variable=self.fixed_weekdays_var,
            bg="#f5f5f5",
        ).grid(row=1, column=0, sticky="w")

        tk.Checkbutton(
            form,
            text="Fixed Weekends",
            variable=self.fixed_weekends_var,
            bg="#f5f5f5",
        ).grid(row=1, column=1, sticky="w")

        tk.Checkbutton(
            form,
            text="Morning Only",
            variable=self.morning_only_var,
            bg="#f5f5f5",
        ).grid(row=2, column=0, sticky="w")

        tk.Checkbutton(
            form,
            text="Afternoon Only",
            variable=self.afternoon_only_var,
            bg="#f5f5f5",
        ).grid(row=2, column=1, sticky="w")

        tk.Checkbutton(
            form,
            text="Fixed Schedule (Guaranteed)",
            variable=self.fixed_schedule_var,
            bg="#f5f5f5",
        ).grid(row=3, column=0, columnspan=2, sticky="w")

        tk.Checkbutton(
            form,
            text="Active",
            variable=self.active_var,
            command=self._set_active_state,
            bg="#f5f5f5",
        ).grid(row=4, column=0, sticky="w")

        tk.Checkbutton(
            form,
            text="Inactive",
            variable=self.inactive_var,
            command=self._set_inactive_state,
            bg="#f5f5f5",
        ).grid(row=4, column=1, sticky="w")

        for i, day in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            tk.Checkbutton(
                form,
                text=day,
                variable=self.weekday_vars[day],
                bg="#f5f5f5",
            ).grid(row=5 + i // 4, column=i % 4, sticky="w")

        btns = tk.Frame(form, bg="#f5f5f5")
        btns.grid(row=7, column=0, columnspan=3, pady=10, sticky="w")

        tk.Button(btns, text="Add Staff", command=self.add_staff).pack(side="left", padx=5)
        tk.Button(btns, text="Edit Selected", command=self.edit_selected_staff).pack(side="left", padx=5)
        tk.Button(btns, text="Delete Selected", command=self.delete_selected_staff).pack(side="left", padx=5)
        tk.Button(btns, text="Clear Form", command=self.clear_form).pack(side="left", padx=5)

        self.tree = ttk.Treeview(
            self.frame,
            columns=(
                "id",
                "name",
                "position",
                "fixed_schedule",
                "fixed_weekdays",
                "fixed_weekends",
                "fixed_morning",
                "fixed_afternoon",
                "active",
            ),
            show="headings",
        )
        headers = {
            "id": "ID",
            "name": "Name",
            "position": "Position",
            "fixed_schedule": "Fixed Schedule",
            "fixed_weekdays": "Fixed Weekdays",
            "fixed_weekends": "Fixed Weekends",
            "fixed_morning": "Morning Only",
            "fixed_afternoon": "Afternoon Only",
            "active": "Active",
        }
        for col in self.tree["columns"]:
            self.tree.heading(col, text=headers[col])
            self.tree.column(col, width=110, anchor="center")
        self.tree.column("id", width=50, anchor="center")
        self.tree.pack(fill="both", expand=True, padx=20, pady=20)
        self.tree.bind("<<TreeviewSelect>>", self.on_select_staff)

    def _on_position_change(self):
        if self.manager_var.get():
            self.assistant_var.set(False)
            self.staff_var.set(False)
        elif self.assistant_var.get():
            self.manager_var.set(False)
            self.staff_var.set(False)
        else:
            self.staff_var.set(True)

    def _set_active_state(self):
        if self.active_var.get():
            self.inactive_var.set(False)
        else:
            self.inactive_var.set(True)

    def _set_inactive_state(self):
        if self.inactive_var.get():
            self.active_var.set(False)
        else:
            self.active_var.set(True)

    def on_show(self):
        self.refresh_staff_list()

    def load_staff_list(self):
        staff_rows = get_all_staff()
        return [Staff.from_row(row) for row in staff_rows]

    def _get_position_value(self) -> int:
        if self.manager_var.get():
            return 0
        if self.assistant_var.get():
            return 1
        return 2

    def add_staff(self):
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showerror("Input Error", "Name cannot be empty.")
            return

        fixed_weekdays = self.fixed_weekdays_var.get()
        fixed_weekends = self.fixed_weekends_var.get()
        fixed_morning = self.morning_only_var.get()
        fixed_afternoon = self.afternoon_only_var.get()
        fixed_schedule = self.fixed_schedule_var.get()
        position = self._get_position_value()

        weekday_flags = {
            "monday": self.weekday_vars["Mon"].get(),
            "tuesday": self.weekday_vars["Tue"].get(),
            "wednesday": self.weekday_vars["Wed"].get(),
            "thursday": self.weekday_vars["Thu"].get(),
            "friday": self.weekday_vars["Fri"].get(),
            "saturday": self.weekday_vars["Sat"].get(),
            "sunday": self.weekday_vars["Sun"].get(),
        }
        active = self.active_var.get()

        from database import add_staff as db_add_staff
        db_add_staff(
            name,
            fixed_weekdays,
            fixed_weekends,
            fixed_morning,
            fixed_afternoon,
            active,
            **weekday_flags,
            fixed_schedule=fixed_schedule,
            position=position,
        )

        messagebox.showinfo("Success", f"Staff '{name}' added successfully.")
        self.refresh_staff_list()
        self.clear_form()

    def edit_selected_staff(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Selection Error", "No staff selected for update.")
            return

        staff_id = int(self.tree.item(selected[0])["values"][0])
        name = self.name_entry.get().strip()
        if not name:
            messagebox.showerror("Input Error", "Name cannot be empty.")
            return

        fixed_weekdays = self.fixed_weekdays_var.get()
        fixed_weekends = self.fixed_weekends_var.get()
        fixed_morning = self.morning_only_var.get()
        fixed_afternoon = self.afternoon_only_var.get()
        fixed_schedule = self.fixed_schedule_var.get()
        position = self._get_position_value()

        weekday_flags = {
            "monday": self.weekday_vars["Mon"].get(),
            "tuesday": self.weekday_vars["Tue"].get(),
            "wednesday": self.weekday_vars["Wed"].get(),
            "thursday": self.weekday_vars["Thu"].get(),
            "friday": self.weekday_vars["Fri"].get(),
            "saturday": self.weekday_vars["Sat"].get(),
            "sunday": self.weekday_vars["Sun"].get(),
        }
        active = self.active_var.get()

        from database import update_staff as db_update_staff
        db_update_staff(
            staff_id,
            name,
            fixed_weekdays,
            fixed_weekends,
            fixed_morning,
            fixed_afternoon,
            active,
            **weekday_flags,
            fixed_schedule=fixed_schedule,
            position=position,
        )

        messagebox.showinfo("Success", f"Staff '{name}' updated successfully.")
        self.refresh_staff_list()
        self.clear_form()

    def on_select_staff(self, event):
        selected = self.tree.selection()
        if not selected:
            return

        staff_id = int(self.tree.item(selected[0])["values"][0])
        staff_list = self.load_staff_list()
        staff = next((s for s in staff_list if s.id == staff_id), None)
        if not staff:
            return

        self.name_entry.delete(0, "end")
        self.name_entry.insert(0, staff.name)

        self.weekday_vars["Mon"].set(getattr(staff, "monday", False))
        self.weekday_vars["Tue"].set(getattr(staff, "tuesday", False))
        self.weekday_vars["Wed"].set(getattr(staff, "wednesday", False))
        self.weekday_vars["Thu"].set(getattr(staff, "thursday", False))
        self.weekday_vars["Fri"].set(getattr(staff, "friday", False))
        self.weekday_vars["Sat"].set(getattr(staff, "saturday", False))
        self.weekday_vars["Sun"].set(getattr(staff, "sunday", False))

        self.fixed_weekdays_var.set(staff.fixed_weekdays)
        self.fixed_weekends_var.set(staff.fixed_weekends)
        self.morning_only_var.set(staff.fixed_morning)
        self.afternoon_only_var.set(staff.fixed_afternoon)
        self.fixed_schedule_var.set(staff.fixed_schedule)

        self.active_var.set(staff.active)
        self.inactive_var.set(not staff.active)

        if staff.position == 0:
            self.manager_var.set(True)
            self.assistant_var.set(False)
            self.staff_var.set(False)
        elif staff.position == 1:
            self.manager_var.set(False)
            self.assistant_var.set(True)
            self.staff_var.set(False)
        else:
            self.manager_var.set(False)
            self.assistant_var.set(False)
            self.staff_var.set(True)

    def refresh_staff_list(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        staff_list = self.load_staff_list()
        for staff in staff_list:
            if staff.position == 0:
                pos_label = "Manager"
            elif staff.position == 1:
                pos_label = "Assistant"
            else:
                pos_label = "Staff"

            self.tree.insert(
                "",
                "end",
                values=(
                    staff.id,
                    staff.name,
                    pos_label,
                    int(staff.fixed_schedule),
                    int(staff.fixed_weekdays),
                    int(staff.fixed_weekends),
                    int(staff.fixed_morning),
                    int(staff.fixed_afternoon),
                    int(staff.active),
                ),
            )

    def delete_selected_staff(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showerror("Selection Error", "No staff selected for deletion.")
            return

        staff_id = int(self.tree.item(selected[0])["values"][0])
        from database import delete_staff as db_delete_staff

        db_delete_staff(staff_id)
        messagebox.showinfo("Success", f"Staff ID '{staff_id}' deleted successfully.")
        self.refresh_staff_list()

    def clear_form(self):
        self.name_entry.delete(0, "end")
        self.fixed_weekdays_var.set(False)
        self.fixed_weekends_var.set(False)
        self.morning_only_var.set(False)
        self.afternoon_only_var.set(False)
        self.fixed_schedule_var.set(False)
        self.active_var.set(True)
        self.inactive_var.set(False)
        self.manager_var.set(False)
        self.assistant_var.set(False)
        self.staff_var.set(True)
        for var in self.weekday_vars.values():
            var.set(False)


# ============================================================
# AVAILABILITY PAGE
# ============================================================

class AvailabilityPage:
    CYCLE_ORDER = ["AM", "AE", "AA", "UM", "UE", "UA", "OFF"]

    COLOR_MAP = {
        "AM": "#FFF7CC",
        "AE": "#FFE0B2",
        "AA": "#DFFFD6",
        "UM": "#D6E8FF",
        "UE": "#E6D6FF",
        "UA": "#E0E0E0",
        "OFF": "#BDBDBD",
        "": "#FFFFFF",
    }

    def __init__(self, parent, app: BarnSchedulerApp):
        self.app = app
        self.frame = tk.Frame(parent, bg="#f5f5f5")

        self.save_button = tk.Button(self.frame, text="Save Availability", command=self.save_month)
        self.save_button.pack(pady=10)

        title = tk.Label(
            self.frame,
            text="Availability Management",
            font=("Segoe UI", 14, "bold"),
            bg="#f5f5f5",
            fg="#333333",
        )
        title.pack(pady=20)

        controls = tk.Frame(self.frame, bg="#f5f5f5")
        controls.pack(pady=10)

        tk.Label(controls, text="Year:", bg="#f5f5f5").grid(row=0, column=0, sticky="w")
        self.year_var = tk.StringVar(value="2026")
        tk.Entry(controls, textvariable=self.year_var, width=6).grid(row=0, column=1, padx=5)

        tk.Label(controls, text="Month:", bg="#f5f5f5").grid(row=0, column=2, sticky="w")
        self.month_var = tk.StringVar(value="7")
        tk.Entry(controls, textvariable=self.month_var, width=4).grid(row=0, column=3, padx=5)

        tk.Label(controls, text="Staff:", bg="#f5f5f5").grid(row=0, column=4, sticky="w")
        self.staff_var = tk.StringVar()
        self.staff_dropdown = ttk.Combobox(controls, textvariable=self.staff_var, state="readonly", width=15)
        self.staff_dropdown.grid(row=0, column=5, padx=5)

        self.essential_month_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            controls,
            text="Essential Schedule (Month)",
            variable=self.essential_month_var,
            bg="#f5f5f5",
            command=self._on_essential_month_toggle,
        ).grid(row=0, column=6, padx=10, sticky="w")

        self.staff_dropdown.bind("<<ComboboxSelected>>", self._on_staff_changed)
        tk.Button(controls, text="Load Month", command=self.load_month).grid(row=0, column=7, padx=10)

        self.calendar_frame = tk.Frame(self.frame, bg="#f5f5f5")
        self.calendar_frame.pack(pady=10, fill="both", expand=True)

        self.day_cells = {}
        self._build_calendar_grid()

    def _build_calendar_grid(self):
        headers = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        for col, day in enumerate(headers):
            tk.Label(
                self.calendar_frame,
                text=day,
                bg="#f5f5f5",
                fg="#333333",
                font=("Segoe UI", 10, "bold"),
            ).grid(row=0, column=col, padx=5, pady=5)

        for r in range(1, 7):
            for c in range(7):
                cell = tk.Frame(self.calendar_frame, bg="#ffffff", bd=1, relief="solid")
                cell.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")

                date_label = tk.Label(cell, text="", bg="#ffffff", anchor="w")
                date_label.pack(fill="x")

                essential_day_var = tk.BooleanVar(value=False)
                essential_day_cb = tk.Checkbutton(
                    cell,
                    text="E",
                    variable=essential_day_var,
                    bg="#ffffff",
                    padx=0,
                    pady=0,
                )
                essential_day_cb.pack(anchor="e")

                code_label = tk.Label(cell, text="", bg="#ffffff", font=("Segoe UI", 9, "bold"), anchor="center")
                code_label.pack(pady=2)

                cell.bind("<Button-1>", partial(self._cycle_code, (r, c)))
                date_label.bind("<Button-1>", partial(self._cycle_code, (r, c)))
                essential_day_cb.bind("<Button-1>", lambda e: None)

                self.day_cells[(r, c)] = {
                    "frame": cell,
                    "date_label": date_label,
                    "code_label": code_label,
                    "code": "",
                    "essential_day_var": essential_day_var,
                    "date": None,
                }

        for i in range(7):
            self.calendar_frame.grid_columnconfigure(i, weight=1)
        for i in range(1, 7):
            self.calendar_frame.grid_rowconfigure(i, weight=1)

    def on_show(self):
        staff_rows = get_all_staff()
        staff_objs = [Staff.from_row(row) for row in staff_rows]

        self.staff_map = {s.name: s for s in staff_objs}
        self.staff_dropdown["values"] = list(self.staff_map.keys())

        if staff_objs:
            self.staff_var.set(staff_objs[0].name)
            self.load_month()

    def _on_staff_changed(self, event):
        self.load_month()

    def _on_essential_month_toggle(self):
        staff_name = self.staff_var.get()
        if not staff_name:
            return

        staff = self.staff_map.get(staff_name)
        if not staff:
            return

        from database import update_staff
        update_staff(staff.id, essential_month=self.essential_month_var.get())

    def _cycle_code(self, pos, event):
        r, c = pos
        cell = self.day_cells[(r, c)]
        if not cell["date"]:
            return

        current = cell["code"]
        idx = self.CYCLE_ORDER.index(current) if current in self.CYCLE_ORDER else -1
        new_code = self.CYCLE_ORDER[(idx + 1) % len(self.CYCLE_ORDER)]

        cell["code"] = new_code
        cell["frame"].config(bg=self.COLOR_MAP[new_code])
        cell["date_label"].config(bg=self.COLOR_MAP[new_code])
        cell["code_label"].config(text=new_code, bg=self.COLOR_MAP[new_code])

    def load_month(self):
        for cell in self.day_cells.values():
            cell["date_label"].config(text="")
            cell["code"] = ""
            cell["frame"].config(bg="#ffffff")
            cell["date_label"].config(bg="#ffffff")
            cell["essential_day_var"].set(False)
            cell["date"] = None

        try:
            year = int(self.year_var.get())
            month = int(self.month_var.get())
        except ValueError:
            messagebox.showerror("Input Error", "Year and Month must be integers.")
            return

        staff_name = self.staff_var.get()
        if not staff_name:
            return

        staff = self.staff_map.get(staff_name)
        self.essential_month_var.set(staff.essential_month)

        avail_rows = get_availability_for_month(year, month)
        avail_map = {(sid, d): (code, bool(ed)) for sid, d, code, ed in avail_rows}

        days_in_month = calendar.monthrange(year, month)[1]
        first_weekday = calendar.weekday(year, month, 1)
        start_col = (first_weekday + 1) % 7

        day = 1
        for r in range(1, 7):
            for c in range(7):
                cell = self.day_cells[(r, c)]
                if r == 1 and c < start_col:
                    continue
                if day > days_in_month:
                    continue

                date_str = f"{year}-{month:02d}-{day:02d}"
                cell["date"] = date_str
                cell["date_label"].config(text=str(day))

                key = (staff.id, date_str)
                if key in avail_map:
                    code, essential_day = avail_map[key]
                else:
                    code = self._default_code_for_staff_on_date(staff, year, month, day)
                    essential_day = False

                cell["code"] = code
                cell["essential_day_var"].set(essential_day)
                cell["frame"].config(bg=self.COLOR_MAP[code])
                cell["date_label"].config(bg=self.COLOR_MAP[code])
                cell["code_label"].config(text=code, bg=self.COLOR_MAP[code])

                day += 1

    def _default_code_for_staff_on_date(self, staff, year, month, day):
        from datetime import datetime as dt
        d = dt(year, month, day)
        dow_name = d.strftime("%A").lower()

        if not staff.active:
            return "UA"
        if not getattr(staff, dow_name, False):
            return "UA"
        if staff.morning_only:
            return "AM"
        if staff.afternoon_only:
            return "AE"
        return "AA"

    def save_month(self):
        staff_name = self.staff_var.get()
        staff = self.staff_map.get(staff_name)

        for cell in self.day_cells.values():
            date_str = cell["date"]
            if not date_str:
                continue

            code = cell["code"] or "UA"
            essential_day = cell["essential_day_var"].get()

            set_availability(staff.id, date_str, code, essential_day)

        messagebox.showinfo("Success", f"Availability saved for {staff.name}.")


# ============================================================
# MANUAL SCHEDULE PAGE
# ============================================================

class ManualPage:
    def __init__(self, parent, app: BarnSchedulerApp):
        self.app = app
        self.frame = tk.Frame(parent, bg="#f5f5f5")

        # --------------------------
        # Title
        # --------------------------
        tk.Label(
            self.frame,
            text="Manual Schedule",
            font=("Segoe UI", 16, "bold"),
            bg="#f5f5f5",
            fg="#333333",
        ).pack(pady=10)

        # --------------------------
        # Compact controls arranged in two rows so they fit laptop displays.
        # --------------------------
        controls = tk.Frame(self.frame, bg="#f5f5f5")
        controls.pack(pady=4, fill="x", padx=8)

        options_row = tk.Frame(controls, bg="#f5f5f5")
        options_row.pack(fill="x", pady=(0, 3))

        tk.Label(options_row, text="Year:", bg="#f5f5f5").pack(side="left")
        self.year_var = tk.StringVar(value="2026")
        tk.Entry(options_row, textvariable=self.year_var, width=6).pack(side="left", padx=(4, 12))

        tk.Label(options_row, text="Month:", bg="#f5f5f5").pack(side="left")
        self.month_var = tk.StringVar(value="7")
        tk.Entry(options_row, textvariable=self.month_var, width=4).pack(side="left", padx=(4, 12))

        self.use_three_morning_var = tk.BooleanVar(value=True)
        self.use_three_afternoon_var = tk.BooleanVar(value=True)

        tk.Checkbutton(
            options_row, text="Use 3 staff for morning", variable=self.use_three_morning_var,
            bg="#f5f5f5", command=self._update_third_slot_visibility,
        ).pack(side="left", padx=5)
        tk.Checkbutton(
            options_row, text="Use 3 staff for afternoon", variable=self.use_three_afternoon_var,
            bg="#f5f5f5", command=self._update_third_slot_visibility,
        ).pack(side="left", padx=5)

        actions_row = tk.Frame(controls, bg="#f5f5f5")
        actions_row.pack(fill="x")
        tk.Button(actions_row, text="Load Month", command=self.load_month).pack(side="left", padx=(0, 6))
        tk.Button(actions_row, text="Fill Schedule", command=self.fill_schedule).pack(side="left", padx=6)
        tk.Button(actions_row, text="Save Schedule", command=self.save_schedule).pack(side="left", padx=6)
        tk.Button(actions_row, text="Export CSV", command=self.export_csv).pack(side="left", padx=6)
        tk.Button(actions_row, text="Clear Schedule", command=self.clear_schedule).pack(side="left", padx=6)

        # --------------------------
        # Responsive, vertically scrollable calendar.
        # The embedded frame tracks the canvas width, so all seven days fit
        # without requiring horizontal scrolling.
        # --------------------------
        container = tk.Frame(self.frame, bg="#f5f5f5")
        container.pack(pady=4, fill="both", expand=True, padx=6)

        self.canvas = tk.Canvas(container, bg="#f5f5f5", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        v_scroll = tk.Scrollbar(container, orient="vertical", command=self.canvas.yview)
        v_scroll.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=v_scroll.set)

        self.calendar_container = tk.Frame(self.canvas, bg="#f5f5f5")
        self.calendar_window = self.canvas.create_window(
            (0, 0), window=self.calendar_container, anchor="nw"
        )
        self.calendar_container.bind(
            "<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas.bind("<Configure>", self._resize_calendar_width)

        # Mouse-wheel scrolling (Windows and macOS; Linux buttons included).
        self.canvas.bind_all("<MouseWheel>", self._on_calendar_mousewheel)
        self.canvas.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-1, "units"))
        self.canvas.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(1, "units"))

        # --------------------------
        # Data structures
        # --------------------------
        self.day_cells = {}      # (r, c) -> cell dict
        self.staff_list = []     # list of Staff objects
        self.staff_map = {}      # name -> Staff
        self.availability_map = {}  # (staff_id, date_str) -> code

        # Build calendar grid
        self._build_calendar_grid()

    # ------------------------------------------------------------
    # Responsive calendar grid
    # ------------------------------------------------------------
    def _resize_calendar_width(self, event):
        self.canvas.itemconfigure(self.calendar_window, width=max(1, event.width))

    def _on_calendar_mousewheel(self, event):
        # Do not steal wheel events from other pages/widgets unless Manual is visible.
        if self.app.header_label.cget("text").endswith("Manual"):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _build_calendar_grid(self):
        headers = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        for col, day in enumerate(headers):
            tk.Label(
                self.calendar_container, text=day, bg="#f5f5f5", fg="#333333",
                font=("Segoe UI", 9, "bold"),
            ).grid(row=0, column=col, padx=2, pady=3, sticky="ew")

        for r in range(1, 7):
            for c in range(7):
                cell = tk.Frame(self.calendar_container, bg="#ffffff", bd=1, relief="solid")
                cell.grid(row=r, column=c, padx=2, pady=2, sticky="nsew")
                cell.grid_propagate(False)
                cell.configure(height=224)

                date_label = tk.Label(
                    cell, text="", bg="#e9edf3", fg="#263449",
                    anchor="w", font=("Segoe UI", 9, "bold"), padx=5, pady=2,
                )
                date_label.pack(fill="x")

                # Stack AM and PM vertically so each dropdown gets the full day width.
                inner = tk.Frame(cell, bg="#ffffff")
                inner.pack(fill="both", expand=True, padx=4, pady=2)

                am_col = tk.Frame(inner, bg="#ffffff")
                am_col.pack(fill="x", pady=(0, 2))
                tk.Label(am_col, text="AM", bg="#ffffff", fg="#315b83",
                         font=("Segoe UI", 8, "bold")).pack(anchor="w")

                m_vars = [tk.StringVar() for _ in range(3)]
                m_cbs = [ttk.Combobox(am_col, textvariable=m_vars[i], width=17,
                                      state="readonly", font=("Segoe UI", 8)) for i in range(3)]
                for cb in m_cbs:
                    cb.pack(fill="x", pady=1)

                pm_col = tk.Frame(inner, bg="#ffffff")
                pm_col.pack(fill="x", pady=(1, 0))
                tk.Label(pm_col, text="PM", bg="#ffffff", fg="#8a5635",
                         font=("Segoe UI", 8, "bold")).pack(anchor="w")

                a_vars = [tk.StringVar() for _ in range(3)]
                a_cbs = [ttk.Combobox(pm_col, textvariable=a_vars[i], width=17,
                                      state="readonly", font=("Segoe UI", 8)) for i in range(3)]
                for cb in a_cbs:
                    cb.pack(fill="x", pady=1)

                self.day_cells[(r, c)] = {
                    "frame": cell, "date_label": date_label, "date": None,
                    "m_vars": m_vars, "m_cbs": m_cbs, "a_vars": a_vars, "a_cbs": a_cbs,
                }

        for i in range(7):
            self.calendar_container.grid_columnconfigure(i, weight=1, uniform="calendar_day")
        for i in range(1, 7):
            self.calendar_container.grid_rowconfigure(i, weight=0)

        self._update_third_slot_visibility()

    def _update_third_slot_visibility(self):
        for cell in self.day_cells.values():
            m3_cb = cell["m_cbs"][2]
            a3_cb = cell["a_cbs"][2]
            if self.use_three_morning_var.get():
                m3_cb.pack(fill="x", pady=1)
            else:
                m3_cb.pack_forget()
            if self.use_three_afternoon_var.get():
                a3_cb.pack(fill="x", pady=1)
            else:
                a3_cb.pack_forget()

    # ------------------------------------------------------------
    # Build dropdown options based on availability
    # ------------------------------------------------------------
    def _build_morning_options(self, date_str):
        options = ["", "None"]
        for staff in self.staff_list:
            code = self.availability_map.get((staff.id, date_str), "AA")
            if code in ("UA", "OFF", "UM"):
                continue
            label = staff.name
            if code == "AM":
                label += " (Morning Preferred)"
            elif code == "AE":
                label += " (Afternoon Preferred)"
            options.append(label)
        return options

    def _build_afternoon_options(self, date_str):
        options = ["", "None"]
        for staff in self.staff_list:
            code = self.availability_map.get((staff.id, date_str), "AA")
            if code in ("UA", "OFF", "UE"):
                continue
            label = staff.name
            if code == "AM":
                label += " (Morning Preferred)"
            elif code == "AE":
                label += " (Afternoon Preferred)"
            options.append(label)
        return options

    def _label_to_staff_id(self, label):
        if not label or label == "None":
            return None
        name = label.split(" (")[0]
        staff = self.staff_map.get(name)
        return staff.id if staff else None

    # ------------------------------------------------------------
    # Load month: staff, availability, and existing schedule
    # ------------------------------------------------------------
    def load_month(self):
        from database import get_all_staff, get_availability_for_month, load_schedule_for_month
        try:
            year = int(self.year_var.get())
            month = int(self.month_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Year and month must be integers.")
            return

        staff_rows = get_all_staff()
        self.staff_list = [Staff.from_row(row) for row in staff_rows]
        self.staff_map = {s.name: s for s in self.staff_list}

        avail_rows = get_availability_for_month(year, month)
        self.availability_map = {}
        for sid, date_str, code, essential_day in avail_rows:
            self.availability_map[(sid, date_str)] = code

        for cell in self.day_cells.values():
            cell["date_label"].config(text="")
            cell["date"] = None
            for var in cell["m_vars"] + cell["a_vars"]:
                var.set("")
            for cb in cell["m_cbs"] + cell["a_cbs"]:
                cb["values"] = ["", "None"]

        days_in_month = calendar.monthrange(year, month)[1]
        first_weekday = calendar.weekday(year, month, 1)
        start_col = (first_weekday + 1) % 7

        day = 1
        for r in range(1, 7):
            for c in range(7):
                cell = self.day_cells[(r, c)]
                if r == 1 and c < start_col:
                    continue
                if day > days_in_month:
                    continue

                date_str = f"{year}-{month:02d}-{day:02d}"
                cell["date"] = date_str
                cell["date_label"].config(text=str(day))

                m_opts = self._build_morning_options(date_str)
                a_opts = self._build_afternoon_options(date_str)
                for cb in cell["m_cbs"]:
                    cb["values"] = m_opts
                for cb in cell["a_cbs"]:
                    cb["values"] = a_opts

                day += 1

        rows = load_schedule_for_month(year, month)
        schedule_by_date = {}
        for row in rows:
            date = row[1]
            m1 = row[3] or ""
            m2 = row[5] or ""
            m3 = row[7] or ""
            a1 = row[9] or ""
            a2 = row[11] or ""
            a3 = row[13] or ""
            schedule_by_date[date] = {
                "morning": [m1, m2, m3],
                "afternoon": [a1, a2, a3],
            }

        for cell in self.day_cells.values():
            date_str = cell["date"]
            if not date_str:
                continue
            if date_str in schedule_by_date:
                m_vals = schedule_by_date[date_str]["morning"]
                a_vals = schedule_by_date[date_str]["afternoon"]
                for var, val in zip(cell["m_vars"], m_vals):
                    var.set(val)
                for var, val in zip(cell["a_vars"], a_vals):
                    var.set(val)

        self._update_third_slot_visibility()

    # ------------------------------------------------------------
    # Fill empty slots using scheduler.fill_openings()
    # ------------------------------------------------------------
    def fill_schedule(self):
        """
        ManualPage fill logic with barn-accurate priority and strict monthly AA balancing:

        Priority:
        1) Essential personnel (essential_day / essential_month)
        2) UM/UE hard constraints
        3) AM/AE hybrid hard/soft preference
        4) AA gap-fillers with monthly balancing
        5) Fixed schedule (outside essential)
        6) Position priority (Manager > Assistant > Staff)

        Third slots:
        - Morning and afternoon toggles are independent
        - Third slot is optional
        - Never mirrored across shifts
        """
        from tkinter import messagebox
        from datetime import datetime
        from database import get_all_staff, get_availability_for_month
        from models import Staff, Availability

        # -----------------------------
        # Parse year/month
        # -----------------------------
        try:
            year = int(self.year_var.get())
            month = int(self.month_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Year and month must be integers.")
            return

        # -----------------------------
        # Load staff + availability
        # -----------------------------
        staff_rows = get_all_staff()
        staff_list = [Staff.from_row(row) for row in staff_rows]
        staff_by_id = {s.id: s for s in staff_list}

        raw_avail = get_availability_for_month(year, month)
        avail_map = {}
        for sid, d, code, essential_day in raw_avail:
            avail_map[(int(sid), d)] = Availability(
                staff_id=int(sid),
                date=d,
                code=code,
                essential_day=bool(essential_day),
            )

        # -----------------------------
        # Helpers
        # -----------------------------
        def staff_matches_fixed_rule(staff: Staff, date_str: str, shift: str) -> bool:
            if not staff.active:
                return False
            if not staff.fixed_schedule:
                return False

            d = datetime.fromisoformat(date_str)
            dow = d.strftime("%A").lower()
            if not getattr(staff, dow, False):
                return False

            if shift == "morning" and staff.afternoon_only:
                return False
            if shift == "afternoon" and staff.morning_only:
                return False

            return True

        def can_work(staff: Staff, date_str: str, shift: str) -> bool:
            if not staff.active:
                return False

            av = avail_map.get((staff.id, date_str))

            # Hard unavailable
            if av and av.is_hard_unavailable(shift):
                return False

            # Required shift (UM/UE/AM/AE)
            if av:
                req = av.required_shift()
                if req == "morning" and shift != "morning":
                    return False
                if req == "afternoon" and shift != "afternoon":
                    return False
                if req is None and av.code.upper() in ("UA", "OFF"):
                    return False

            # Staff-level restrictions
            if shift == "morning" and staff.afternoon_only:
                return False
            if shift == "afternoon" and staff.morning_only:
                return False

            return True

        def is_aa_for_date(staff: Staff, date_str: str) -> bool:
            av = avail_map.get((staff.id, date_str))
            return bool(av and av.code.upper() == "AA")

        def position_score(staff: Staff) -> int:
            # Manager (2) > Assistant (1) > Staff (0)
            # In DB: position 0=Manager, 1=Assistant, 2=Staff
            if staff.position == 0:
                return 3
            if staff.position == 1:
                return 2
            return 1

        # -----------------------------
        # Build initial assignments from UI
        # -----------------------------
        existing_assignments = {}
        for cell in self.day_cells.values():
            date_str = cell["date"]
            if not date_str:
                continue

            m_ids = [self._label_to_staff_id(var.get()) for var in cell["m_vars"]]
            a_ids = [self._label_to_staff_id(var.get()) for var in cell["a_vars"]]

            # Respect independent third-slot toggles
            if not self.use_three_morning_var.get():
                m_ids[2] = None
            if not self.use_three_afternoon_var.get():
                a_ids[2] = None

            existing_assignments[date_str] = {
                "morning": m_ids,
                "afternoon": a_ids,
            }

        # -----------------------------
        # AA utilization (monthly)
        # -----------------------------
        aa_usage = {s.id: 0 for s in staff_list}

        # Count existing assignments as utilization
        for date_str, shifts in existing_assignments.items():
            for sid in shifts["morning"] + shifts["afternoon"]:
                if sid is None:
                    continue
                aa_usage[sid] += 1

        # -----------------------------
        # Main fill loop
        # -----------------------------
        filled = {}

        for date_str, shifts in existing_assignments.items():
            morning = shifts["morning"][:]
            afternoon = shifts["afternoon"][:]

            morning_slots = len(morning)
            afternoon_slots = len(afternoon)

            assigned_ids = set([sid for sid in morning + afternoon if sid is not None])

            # -------------------------
            # 1) Essential personnel (absolute precedence)
            # -------------------------
            for s in staff_list:
                av = avail_map.get((s.id, date_str))
                if not av:
                    continue

                if av.essential_day or s.essential_month:
                    req = av.required_shift()
                    if req == "morning":
                        for i in range(morning_slots):
                            if morning[i] is None:
                                morning[i] = s.id
                                assigned_ids.add(s.id)
                                aa_usage[s.id] += 1
                                break
                    elif req == "afternoon":
                        for i in range(afternoon_slots):
                            if afternoon[i] is None:
                                afternoon[i] = s.id
                                assigned_ids.add(s.id)
                                aa_usage[s.id] += 1
                                break
                    elif req == "any":
                        placed = False
                        for i in range(morning_slots):
                            if morning[i] is None:
                                morning[i] = s.id
                                assigned_ids.add(s.id)
                                aa_usage[s.id] += 1
                                placed = True
                                break
                        if not placed:
                            for i in range(afternoon_slots):
                                if afternoon[i] is None:
                                    afternoon[i] = s.id
                                    assigned_ids.add(s.id)
                                    aa_usage[s.id] += 1
                                    break

            # -------------------------
            # 2) Fixed schedule staff (outside essential)
            # -------------------------
            for shift_name, slots, arr in [
                ("morning", morning_slots, morning),
                ("afternoon", afternoon_slots, afternoon),
            ]:
                for s in staff_list:
                    if s.id in assigned_ids:
                        continue
                    if staff_matches_fixed_rule(s, date_str, shift_name):
                        for i in range(slots):
                            if arr[i] is None:
                                arr[i] = s.id
                                assigned_ids.add(s.id)
                                aa_usage[s.id] += 1
                                break

            # -------------------------
            # 3) UM/UE hard constraints
            # -------------------------
            for s in staff_list:
                if s.id in assigned_ids:
                    continue
                av = avail_map.get((s.id, date_str))
                if not av:
                    continue

                req = av.required_shift()
                if req == "morning":
                    for i in range(morning_slots):
                        if morning[i] is None and can_work(s, date_str, "morning"):
                            morning[i] = s.id
                            assigned_ids.add(s.id)
                            aa_usage[s.id] += 1
                            break
                elif req == "afternoon":
                    for i in range(afternoon_slots):
                        if afternoon[i] is None and can_work(s, date_str, "afternoon"):
                            afternoon[i] = s.id
                            assigned_ids.add(s.id)
                            aa_usage[s.id] += 1
                            break

            # -------------------------
            # 4) AM/AE hybrid preference + AA balancing
            # -------------------------

            # Build pools AFTER essential/fixed/UM/UE
            def build_pool(shift: str):
                pool = []
                for s in staff_list:
                    if s.id in assigned_ids:
                        continue
                    if can_work(s, date_str, shift):
                        pool.append(s)
                return pool

            afternoon_pool = build_pool("afternoon")
            morning_pool = build_pool("morning")

            # Coverage-critical sets
            def coverage_critical(pool, slots, shift: str):
                critical = set()
                if len(pool) <= slots:
                    critical = {s.id for s in pool}
                else:
                    for s in pool:
                        av = avail_map.get((s.id, date_str))
                        if not av:
                            continue
                        code = av.code.upper()
                        if shift == "afternoon" and code in ("AE", "UM"):
                            critical.add(s.id)
                        if shift == "morning" and code in ("AM", "UE"):
                            critical.add(s.id)
                return critical

            afternoon_critical = coverage_critical(afternoon_pool, afternoon_slots, "afternoon")
            morning_critical = coverage_critical(morning_pool, morning_slots, "morning")

            # Helper: choose best candidate for a slot
            def choose_candidate(pool, shift: str, critical_ids: set):
                # Sort by:
                # 1) critical membership
                # 2) AA usage (lower first)
                # 3) position priority
                # 4) staff id (stable)
                scored = []
                for s in pool:
                    av = avail_map.get((s.id, date_str))
                    code = av.code.upper() if av else "AA"
                    is_critical = s.id in critical_ids
                    is_aa = (code == "AA")
                    scored.append((
                        1 if is_critical else 0,
                        -aa_usage.get(s.id, 0) if is_aa else 0,
                        position_score(s),
                        s.id,
                        s,
                    ))
                if not scored:
                    return None
                scored.sort(reverse=True)
                return scored[0][-1]

            # Fill afternoon first
            for i in range(afternoon_slots):
                if afternoon[i] is not None:
                    continue

                # Try AM/AE/UM/UE/critical first
                candidate = choose_candidate(afternoon_pool, "afternoon", afternoon_critical)
                if candidate:
                    afternoon[i] = candidate.id
                    assigned_ids.add(candidate.id)
                    aa_usage[candidate.id] += 1
                    afternoon_pool = [s for s in afternoon_pool if s.id != candidate.id]

            # Rebuild morning_pool AFTER afternoon fill
            morning_pool = build_pool("morning")
            morning_critical = coverage_critical(morning_pool, morning_slots, "morning")

            # Fill morning next
            for i in range(morning_slots):
                if morning[i] is not None:
                    continue

                candidate = choose_candidate(morning_pool, "morning", morning_critical)
                if candidate:
                    morning[i] = candidate.id
                    assigned_ids.add(candidate.id)
                    aa_usage[candidate.id] += 1
                    morning_pool = [s for s in morning_pool if s.id != candidate.id]

            filled[date_str] = {
                "morning": morning,
                "afternoon": afternoon,
            }

        # -----------------------------
        # Update dropdowns
        # -----------------------------
        for cell in self.day_cells.values():
            date_str = cell["date"]
            if not date_str or date_str not in filled:
                continue

            m_ids = filled[date_str]["morning"]
            a_ids = filled[date_str]["afternoon"]

            m_opts = self._build_morning_options(date_str)
            a_opts = self._build_afternoon_options(date_str)

            id_to_label_m = {}
            id_to_label_a = {}

            for label in m_opts:
                sid = self._label_to_staff_id(label)
                if sid is not None:
                    id_to_label_m[sid] = label

            for label in a_opts:
                sid = self._label_to_staff_id(label)
                if sid is not None:
                    id_to_label_a[sid] = label

            # Morning
            for idx, (var, sid) in enumerate(zip(cell["m_vars"], m_ids)):
                if sid is None:
                    if idx == 2 and self.use_three_morning_var.get():
                        var.set("None")
                    continue
                label = id_to_label_m.get(sid)
                if label:
                    var.set(label)

            # Afternoon
            for idx, (var, sid) in enumerate(zip(cell["a_vars"], a_ids)):
                if sid is None:
                    if idx == 2 and self.use_three_afternoon_var.get():
                        var.set("None")
                    continue
                label = id_to_label_a.get(sid)
                if label:
                    var.set(label)

    # ------------------------------------------------------------
    # Save schedule to DB
    # ------------------------------------------------------------
    def save_schedule(self):
        from database import save_schedule_for_day
        try:
            int(self.year_var.get())
            int(self.month_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Year and month must be integers.")
            return

        for cell in self.day_cells.values():
            date_str = cell["date"]
            if not date_str:
                continue

            m_labels = [var.get() for var in cell["m_vars"]]
            a_labels = [var.get() for var in cell["a_vars"]]

            def clean_label(lbl):
                if not lbl or lbl == "None":
                    return ""
                return lbl.split(" (")[0]

            m_clean = [clean_label(x) for x in m_labels]
            a_clean = [clean_label(x) for x in a_labels]

            if not m_clean[0] or not a_clean[0]:
                continue  # enforce primary slots non-empty

            if not self.use_three_morning_var.get():
                m_clean[2] = ""
            if not self.use_three_afternoon_var.get():
                a_clean[2] = ""

            save_schedule_for_day(
                date_str,
                m_clean[0], m_clean[1], m_clean[2],
                a_clean[0], a_clean[1], a_clean[2],
            )

        messagebox.showinfo("Success", "Manual schedule saved.")

    # ------------------------------------------------------------
    # Export CSV
    # ------------------------------------------------------------
    def export_csv(self):
        try:
            int(self.year_var.get())
            int(self.month_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Year and month must be integers.")
            return

        filename = asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            title="Export Manual Schedule to CSV",
        )
        if not filename:
            return

        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Date",
                "Morning 1", "Morning 2", "Morning 3",
                "Afternoon 1", "Afternoon 2", "Afternoon 3",
            ])

            for cell in self.day_cells.values():
                date_str = cell["date"]
                if not date_str:
                    continue

                m_labels = [var.get() for var in cell["m_vars"]]
                a_labels = [var.get() for var in cell["a_vars"]]

                def clean_label(lbl):
                    if not lbl or lbl == "None":
                        return ""
                    return lbl.split(" (")[0]

                m_clean = [clean_label(x) for x in m_labels]
                a_clean = [clean_label(x) for x in a_labels]

                if not self.use_three_morning_var.get():
                    m_clean[2] = ""
                if not self.use_three_afternoon_var.get():
                    a_clean[2] = ""

                writer.writerow([
                    date_str,
                    m_clean[0], m_clean[1], m_clean[2],
                    a_clean[0], a_clean[1], a_clean[2],
                ])

    # ------------------------------------------------------------
    # Clear schedule for month
    # ------------------------------------------------------------
    def clear_schedule(self):
        from database import get_connection
        try:
            year = int(self.year_var.get())
            month = int(self.month_var.get())
        except ValueError:
            messagebox.showerror("Invalid input", "Year and month must be integers.")
            return

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            DELETE FROM schedule
            WHERE strftime('%Y', date) = ? AND strftime('%m', date) = ?
        """, (str(year), f"{month:02d}"))
        conn.commit()
        cur.close()
        conn.close()

        for cell in self.day_cells.values():
            for var in cell["m_vars"] + cell["a_vars"]:
                var.set("")

        messagebox.showinfo("Schedule Cleared", f"Schedule for {year}-{month:02d} has been cleared.")

class PrintableSchedulePage:
    """Monthly schedule preview controls and Letter-size PDF export."""

    def __init__(self, parent, app: BarnSchedulerApp):
        self.app = app
        self.frame = tk.Frame(parent, bg="#ffffff")

        top = tk.Frame(self.frame, bg="#ffffff")
        top.pack(side="top", fill="x", pady=8, padx=10)

        tk.Label(top, text="Year:", bg="#ffffff").pack(side="left", padx=(0, 4))
        self.year_var = tk.StringVar(value=str(datetime.now().year))
        tk.Entry(top, textvariable=self.year_var, width=6).pack(side="left", padx=(0, 12))

        tk.Label(top, text="Month:", bg="#ffffff").pack(side="left", padx=(0, 4))
        self.month_var = tk.StringVar(value=str(datetime.now().month))
        tk.Entry(top, textvariable=self.month_var, width=4).pack(side="left", padx=(0, 12))

        tk.Label(top, text="PDF orientation:", bg="#ffffff").pack(side="left", padx=(0, 4))
        self.orientation_var = tk.StringVar(value="Landscape")
        ttk.Combobox(top, textvariable=self.orientation_var, values=["Landscape", "Portrait"],
                     state="readonly", width=11).pack(side="left", padx=(0, 12))

        tk.Button(top, text="Export PDF", command=self.export_pdf).pack(side="left", padx=5)
        tk.Button(top, text="Open PDF to Print", command=self.print_page).pack(side="left", padx=5)
        tk.Button(top, text="Export CSV", command=self.export_csv).pack(side="left", padx=5)

        self.status_label = tk.Label(
            self.frame, text="Choose a month and orientation, then export or open the PDF to print.",
            bg="#ffffff", fg="#555555", anchor="w",
        )
        self.status_label.pack(fill="x", padx=14, pady=(0, 8))

        self.grid_frame = tk.Frame(self.frame, bg="#ffffff")
        self.grid_frame.pack(fill="both", expand=True, padx=12, pady=8)

    def _get_month_data(self):
        try:
            year = int(self.year_var.get())
            month = int(self.month_var.get())
            if not 1 <= month <= 12 or not 1900 <= year <= 9999:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid date", "Enter a valid year and month (1–12).")
            return None
        return year, month, load_schedule_for_month(year, month)

    def generate_page(self):
        """Show a lightweight on-screen preview; PDF export is the print-quality output."""
        data = self._get_month_data()
        if not data:
            return
        year, month, schedule_rows = data
        for widget in self.grid_frame.winfo_children():
            widget.destroy()

        title = f"{calendar.month_name[month]} {year} — Barn Schedule"
        tk.Label(self.grid_frame, text=title, bg="#ffffff", fg="#263449",
                 font=("Segoe UI", 16, "bold")).pack(pady=(4, 10))
        headers = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
        grid = tk.Frame(self.grid_frame, bg="#ffffff")
        grid.pack(fill="both", expand=True)
        for col, name in enumerate(headers):
            tk.Label(grid, text=name, bg="#e9edf3", font=("Segoe UI", 9, "bold"),
                     relief="solid", bd=1).grid(row=0, column=col, sticky="nsew")
        schedule_map = {row[1]: row for row in schedule_rows}
        weeks = calendar.monthcalendar(year, month)
        for r, week in enumerate(weeks, start=1):
            for c, day in enumerate(week):
                cell = tk.Frame(grid, bg="#ffffff", relief="solid", bd=1)
                cell.grid(row=r, column=c, sticky="nsew", padx=1, pady=1)
                if not day:
                    continue
                date_str = f"{year}-{month:02d}-{day:02d}"
                row = schedule_map.get(date_str)
                tk.Label(cell, text=str(day), bg="#e9edf3", anchor="w",
                         font=("Segoe UI", 9, "bold")).pack(fill="x")
                if row:
                    am = [row[3], row[5], row[7]]
                    pm = [row[9], row[11], row[13]]
                    tk.Label(cell, text="AM: " + ", ".join(x for x in am if x),
                             bg="#ffffff", justify="left", anchor="w", wraplength=135,
                             font=("Segoe UI", 8)).pack(fill="x", anchor="w")
                    tk.Label(cell, text="PM: " + ", ".join(x for x in pm if x),
                             bg="#ffffff", justify="left", anchor="w", wraplength=135,
                             font=("Segoe UI", 8)).pack(fill="x", anchor="w")
        for c in range(7):
            grid.grid_columnconfigure(c, weight=1, uniform="preview_col")
        for r in range(1, len(weeks) + 1):
            grid.grid_rowconfigure(r, weight=1, uniform="preview_row")
        self.status_label.config(text=f"Preview: {calendar.month_name[month]} {year}. PDF export uses US Letter paper.")

    @staticmethod
    def _wrap_pdf_text(text, font_name, font_size, max_width, string_width):
        words = str(text).split()
        lines, current = [], ""
        for word in words:
            candidate = word if not current else current + " " + word
            if string_width(candidate, font_name, font_size) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines or [""]

    def _create_pdf(self, filename, year, month, schedule_rows, orientation):
        try:
            from reportlab.lib.pagesizes import letter, landscape
            from reportlab.lib import colors
            from reportlab.pdfgen import canvas
            from reportlab.pdfbase.pdfmetrics import stringWidth
        except ImportError as exc:
            raise RuntimeError("PDF export requires ReportLab. Install it with: python -m pip install reportlab") from exc

        page_size = landscape(letter) if orientation == "Landscape" else letter
        page_w, page_h = page_size
        pdf = canvas.Canvas(filename, pagesize=page_size)
        pdf.setTitle(f"Barn Schedule - {calendar.month_name[month]} {year}")
        margin_x = 24
        margin_top = 24
        margin_bottom = 24
        title_h = 34
        weekday_h = 20
        grid_top = page_h - margin_top - title_h - weekday_h
        grid_bottom = margin_bottom
        grid_w = page_w - 2 * margin_x
        weeks = calendar.monthcalendar(year, month)
        rows_count = len(weeks)
        cell_w = grid_w / 7
        cell_h = (grid_top - grid_bottom) / rows_count

        # Title and month heading
        pdf.setFillColor(colors.HexColor("#263449"))
        pdf.setFont("Helvetica-Bold", 17)
        pdf.drawCentredString(page_w / 2, page_h - margin_top - 18,
                              f"{calendar.month_name[month]} {year} — Barn Schedule")
        pdf.setFont("Helvetica", 8)
        pdf.setFillColor(colors.HexColor("#555555"))
        pdf.drawCentredString(page_w / 2, page_h - margin_top - 30,
                              "Morning and afternoon staff assignments")

        # Weekday header row
        headers = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        header_y = grid_top
        for col, label in enumerate(headers):
            x = margin_x + col * cell_w
            pdf.setFillColor(colors.HexColor("#e9edf3"))
            pdf.rect(x, header_y, cell_w, weekday_h, fill=1, stroke=0)
            pdf.setStrokeColor(colors.HexColor("#8793a3"))
            pdf.rect(x, header_y, cell_w, weekday_h, fill=0, stroke=1)
            pdf.setFillColor(colors.HexColor("#263449"))
            pdf.setFont("Helvetica-Bold", 7.5 if orientation == "Landscape" else 7)
            pdf.drawCentredString(x + cell_w / 2, header_y + 7, label)

        schedule_map = {row[1]: row for row in schedule_rows}
        for week_index, week in enumerate(weeks):
            y = grid_top - (week_index + 1) * cell_h
            for col, day in enumerate(week):
                x = margin_x + col * cell_w
                pdf.setFillColor(colors.white)
                pdf.rect(x, y, cell_w, cell_h, fill=1, stroke=0)
                pdf.setStrokeColor(colors.HexColor("#8793a3"))
                pdf.setLineWidth(0.6)
                pdf.rect(x, y, cell_w, cell_h, fill=0, stroke=1)
                if not day:
                    continue

                date_str = f"{year}-{month:02d}-{day:02d}"
                row = schedule_map.get(date_str)
                pad = 5
                top_y = y + cell_h - 12
                pdf.setFillColor(colors.HexColor("#263449"))
                pdf.setFont("Helvetica-Bold", 9)
                pdf.drawString(x + pad, top_y, str(day))
                if not row:
                    continue

                am_names = [name for name in (row[3], row[5], row[7]) if name]
                pm_names = [name for name in (row[9], row[11], row[13]) if name]
                content_width = cell_w - 2 * pad
                # Slightly smaller type in portrait because its seven columns are narrower.
                base_font = 7.0 if orientation == "Landscape" else 6.1
                base_line_gap = 8.2 if orientation == "Landscape" else 7.2
                cursor_y = top_y - 12
                for shift, names, color in (
                    ("AM", am_names, colors.HexColor("#315b83")),
                    ("PM", pm_names, colors.HexColor("#8a5635")),
                ):
                    pdf.setFillColor(color)
                    pdf.setFont("Helvetica-Bold", base_font)
                    pdf.drawString(x + pad, cursor_y, shift + ":")
                    cursor_y -= base_line_gap
                    if names:
                        text = ", ".join(names)
                        font_size = base_font
                        line_gap = base_line_gap
                        lines = self._wrap_pdf_text(text, "Helvetica", font_size, content_width, stringWidth)
                        # Keep the content inside its day cell; reduce font if names wrap excessively.
                        while len(lines) * line_gap > max(1, cursor_y - (y + 4)) and font_size > 5.0:
                            font_size -= 0.25
                            line_gap = max(6.0, font_size + 1.2)
                            lines = self._wrap_pdf_text(text, "Helvetica", font_size, content_width, stringWidth)
                        pdf.setFillColor(colors.HexColor("#222222"))
                        pdf.setFont("Helvetica", font_size)
                        for line in lines:
                            if cursor_y < y + 3:
                                break
                            pdf.drawString(x + pad, cursor_y, line)
                            cursor_y -= line_gap
                    else:
                        pdf.setFillColor(colors.HexColor("#777777"))
                        pdf.setFont("Helvetica-Oblique", base_font - 0.4)
                        pdf.drawString(x + pad, cursor_y, "Unassigned")
                        cursor_y -= base_line_gap
                    cursor_y -= 2

        pdf.showPage()
        pdf.save()

    def export_pdf(self):
        data = self._get_month_data()
        if not data:
            return
        year, month, schedule_rows = data
        orientation = self.orientation_var.get()
        default_name = f"Barn_Schedule_{year}_{month:02d}_{orientation}.pdf"
        filename = asksaveasfilename(
            defaultextension=".pdf", initialfile=default_name,
            filetypes=[("PDF files", "*.pdf")], title="Export Barn Schedule PDF",
        )
        if not filename:
            return
        try:
            self._create_pdf(filename, year, month, schedule_rows, orientation)
        except Exception as exc:
            messagebox.showerror("PDF Export Error", str(exc))
            return
        self.status_label.config(text=f"PDF created: {filename}")
        messagebox.showinfo("PDF Exported", f"Your {orientation.lower()} schedule was saved to:\n{filename}")

    def print_page(self):
        """Generate a real PDF and open it in the default PDF viewer for printing."""
        data = self._get_month_data()
        if not data:
            return
        year, month, schedule_rows = data
        orientation = self.orientation_var.get()
        filename = os.path.join(
            tempfile.gettempdir(),
            f"Barn_Schedule_{year}_{month:02d}_{orientation}.pdf",
        )
        try:
            self._create_pdf(filename, year, month, schedule_rows, orientation)
            if sys.platform.startswith("win"):
                os.startfile(filename)
            elif sys.platform == "darwin":
                import subprocess
                subprocess.Popen(["open", filename])
            else:
                import subprocess
                subprocess.Popen(["xdg-open", filename])
        except Exception as exc:
            messagebox.showerror("Print Error", str(exc))
            return
        self.status_label.config(text=f"Opened PDF for printing: {filename}")

    def export_csv(self):
        data = self._get_month_data()
        if not data:
            return
        year, month, schedule_rows = data
        filename = asksaveasfilename(
            defaultextension=".csv", initialfile=f"Barn_Schedule_{year}_{month:02d}.csv",
            filetypes=[("CSV files", "*.csv")], title="Save printable schedule as CSV",
        )
        if not filename:
            return
        with open(filename, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["Date", "Morning", "Afternoon"])
            for row in schedule_rows:
                date_str = row[1]
                morning = ", ".join(name for name in (row[3], row[5], row[7]) if name)
                afternoon = ", ".join(name for name in (row[9], row[11], row[13]) if name)
                writer.writerow([date_str, morning, afternoon])
        messagebox.showinfo("Success", f"Printable schedule exported to {filename}.")


if __name__ == "__main__":
    app = BarnSchedulerApp()
    app.mainloop()
