import math
import sqlite3
import threading
import tkinter as tk
try:
    from modules.chatbot import FitPlanChatbot
except Exception:
    FitPlanChatbot = None
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from modules.accounts import AccountExistsError, AccountStore
from modules.act import render_outputs
from modules.decide import build_fitplan
from modules.perceive import (
    VALID_ACTIVITIES,
    VALID_BUDGETS,
    VALID_DIETS,
    VALID_EQUIPMENT,
    VALID_GENDERS,
    VALID_GOALS,
    load_datasets,
    validate_user_profile,
)

COLORS = {
    "background": "#FBF8F9",
    "surface": "#FFFFFF",
    "primary": "#6D1B2E",
    "primary_dark": "#4E1120",
    "primary_light": "#F7EEF0",
    "primary_tint": "#FDF6F8",
    "accent": "#B84A62",
    "gold": "#F4D6DD",
    "text": "#1F1215",
    "subtext": "#5E474D",
    "placeholder": "#9E8B90",
    "border": "#E6CBD2",
    "success_bg": "#EEF7F2",
    "success_fg": "#1E6B43",
}


class StyledInput(tk.Frame):
    """Padded, properly sized modern input field with subtle demo placeholder."""

    def __init__(self, master, placeholder="", is_password=False, width=34):
        super().__init__(
            master,
            bg=COLORS["background"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            highlightcolor=COLORS["primary"],
        )
        self.placeholder = placeholder
        self.is_password = is_password
        self._has_placeholder = False

        self.entry = tk.Entry(
            self,
            font=("Segoe UI", 10),
            bg=COLORS["background"],
            fg=COLORS["text"],
            insertbackground=COLORS["primary"],
            relief="flat",
            bd=0,
            width=width,
        )
        self.entry.pack(fill="x", padx=12, pady=9)

        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Button-1>", lambda _e: self.entry.focus_set())
        self.show_placeholder()

    def show_placeholder(self):
        if self.placeholder:
            self.entry.delete(0, tk.END)
            self.entry.configure(show="", fg=COLORS["placeholder"])
            self.entry.insert(0, self.placeholder)
            self._has_placeholder = True

    def _on_focus_in(self, _event=None):
        self.configure(highlightbackground=COLORS["primary"], highlightthickness=2)
        if self._has_placeholder:
            self.entry.delete(0, tk.END)
            self.entry.configure(
                fg=COLORS["text"],
                show="*" if self.is_password else "",
            )
            self._has_placeholder = False

    def _on_focus_out(self, _event=None):
        self.configure(highlightbackground=COLORS["border"], highlightthickness=1)
        if not self.entry.get().strip():
            self.show_placeholder()

    def get_clean(self) -> str:
        if self._has_placeholder:
            return ""
        return self.entry.get().strip()

    def set_value(self, value: str):
        self.entry.delete(0, tk.END)
        if value:
            self.entry.configure(
                fg=COLORS["text"],
                show="*" if self.is_password else "",
            )
            self.entry.insert(0, str(value))
            self._has_placeholder = False
        else:
            self.show_placeholder()


class ScrollableFrame(tk.Frame):
    """Smooth scrollable container for structured card layouts."""

    def __init__(self, master, bg=COLORS["background"]):
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview
        )
        self.inner = tk.Frame(self.canvas, bg=bg)

        self.inner.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.window_id = self.canvas.create_window(
            (0, 0), window=self.inner, anchor="nw"
        )
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self.window_id, width=e.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_mousewheel(self, event):
        if self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


def _pdf_escape(text: str) -> str:
    safe = text.encode("latin-1", "replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_line(line: str, width: int = 86) -> list[str]:
    if len(line) <= width:
        return [line]
    words = line.split(" ")
    wrapped = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            wrapped.append(current)
            current = word
    if current:
        wrapped.append(current)
    return wrapped or [""]


def export_text_to_pdf(title: str, body_text: str, pdf_path: str):
    """Multi-page PDF exporter with burgundy header bar and structured typography."""
    raw_lines = [title, "=" * len(title), ""]
    for raw in body_text.splitlines():
        clean = (
            raw.replace("**", "")
            .replace("### ", "")
            .replace("## ", "")
            .replace("# ", "")
        )
        raw_lines.extend(_wrap_line(clean, 86))

    lines_per_page = 46
    pages = [
        raw_lines[i : i + lines_per_page]
        for i in range(0, max(1, len(raw_lines)), lines_per_page)
    ]

    objects: list[bytes] = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids_refs = " ".join(f"{5 + idx * 2} 0 R" for idx in range(len(pages)))
    objects.append(
        f"<< /Type /Pages /Kids [{kids_refs}] /Count {len(pages)} >>".encode("ascii")
    )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    for page_idx, page_lines in enumerate(pages):
        page_obj_num = 5 + page_idx * 2
        content_obj_num = page_obj_num + 1

        cmds = [
            "0.427 0.106 0.180 rg",
            "48 756 516 3 re f",
            "BT /F2 11 Tf 48 766 Td (FitPlan AI - Personalized Nutrition & Fitness Report) Tj ET",
            "0.12 0.07 0.08 rg",
        ]
        y = 734
        for line_idx, line in enumerate(page_lines):
            is_heading = (page_idx == 0 and line_idx == 0) or (
                line.isupper() and len(line) > 3
            )
            font_tag = "/F2" if is_heading else "/F1"
            font_size = 13 if (page_idx == 0 and line_idx == 0) else 10
            escaped = _pdf_escape(line)
            cmds.append(f"BT {font_tag} {font_size} Tf 48 {y} Td ({escaped}) Tj ET")
            y -= 14.5

        cmds.append(
            f"0.43 0.34 0.36 rg BT /F1 9 Tf 48 34 Td (Page {page_idx + 1} of {len(pages)}) Tj ET"
        )
        stream_bytes = "\n".join(cmds).encode("latin-1", "replace")
        page_dict = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_obj_num} 0 R >>"
        ).encode("ascii")
        content_dict = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream"
        )
        objects.append(page_dict)
        objects.append(content_dict)

    pdf_chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(sum(len(c) for c in pdf_chunks))
        pdf_chunks.append(f"{idx} 0 obj\n".encode("ascii") + obj + b"\nendobj\n")

    xref_offset = sum(len(c) for c in pdf_chunks)
    xref_lines = [f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("ascii"))

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("ascii")

    Path(pdf_path).write_bytes(b"".join(pdf_chunks + xref_lines + [trailer]))


class LoginScreen:
    """Screen 1: Executive split login/registration screen with animated rotating emblem."""

    def __init__(self, root: tk.Tk, account_store: AccountStore | None = None):
        self.root = root
        self.account_store = account_store or AccountStore()
        self.mode = "login"
        self.angle = 0.0
        self.pulse_phase = 0.0
        self._anim_job = None

        self.root.title("FitPlan AI - Executive Health & Nutrition Portal")
        self.root.geometry("1100x720")
        self.root.minsize(960, 650)
        self.root.configure(bg=COLORS["background"])

        self._build_layout()
        self._animate_logo()

    def _build_layout(self):
        container = tk.Frame(self.root, bg=COLORS["background"])
        container.pack(fill="both", expand=True)
        container.columnconfigure(0, weight=11)
        container.columnconfigure(1, weight=10)
        container.rowconfigure(0, weight=1)

        left_panel = tk.Frame(container, bg=COLORS["surface"], padx=40, pady=30)
        left_panel.grid(row=0, column=0, sticky="nsew")

        self.form_container = tk.Frame(left_panel, bg=COLORS["surface"], width=410)
        self.form_container.place(relx=0.5, rely=0.5, anchor="center", width=410)

        self._render_auth_form()

        right_panel = tk.Frame(container, bg=COLORS["primary"], padx=40, pady=36)
        right_panel.grid(row=0, column=1, sticky="nsew")

        brand_box = tk.Frame(right_panel, bg=COLORS["primary"])
        brand_box.place(relx=0.5, rely=0.5, anchor="center")

        self.logo_canvas = tk.Canvas(
            brand_box,
            width=260,
            height=260,
            bg=COLORS["primary"],
            highlightthickness=0,
        )
        self.logo_canvas.pack(pady=(0, 14))

        tk.Label(
            brand_box,
            text="FITPLAN AI",
            font=("Segoe UI", 26, "bold"),
            fg="#FFFFFF",
            bg=COLORS["primary"],
        ).pack()

        tk.Label(
            brand_box,
            text="Precision Nutrition & Intelligent Workout Architecture",
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["gold"],
            bg=COLORS["primary"],
        ).pack(pady=(4, 22))

        highlights_card = tk.Frame(
            brand_box,
            bg="#5B1526",
            padx=22,
            pady=16,
            highlightbackground="#8B2D44",
            highlightthickness=1,
        )
        highlights_card.pack(fill="x")

        for title_txt, sub_txt in (
            ("Tailored 7-Day Schedules", "Calorie-calibrated meals & workouts built around your routine."),
            ("Smart Dietary Filtering", "Respects allergies, disliked ingredients, budget tier & lifestyle."),
            ("Structured Reports & PDF", "Instant grocery breakdown and one-click professional PDF export."),
        ):
            row = tk.Frame(highlights_card, bg="#5B1526")
            row.pack(fill="x", pady=5)
            tk.Label(
                row,
                text=f"*  {title_txt}",
                font=("Segoe UI", 10, "bold"),
                fg="#FFFFFF",
                bg="#5B1526",
                anchor="w",
            ).pack(fill="x")
            tk.Label(
                row,
                text=f"    {sub_txt}",
                font=("Segoe UI", 9),
                fg="#EBD0D7",
                bg="#5B1526",
                anchor="w",
            ).pack(fill="x")

        self.root.bind("<Return>", self._on_return)

    def _render_auth_form(self):
        for child in self.form_container.winfo_children():
            child.destroy()

        is_signup = self.mode == "signup"

        pill = tk.Label(
            self.form_container,
            text="MEMBER REGISTRATION" if is_signup else "MEMBER SIGN IN",
            font=("Segoe UI", 8, "bold"),
            bg=COLORS["primary_light"],
            fg=COLORS["primary"],
            padx=10,
            pady=3,
        )
        pill.pack(anchor="w", pady=(0, 10))

        tk.Label(
            self.form_container,
            text="Create Your Account" if is_signup else "Welcome Back",
            font=("Segoe UI", 22, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            self.form_container,
            text=(
                "Register your personal profile to generate and save custom wellness plans."
                if is_signup
                else "Sign in with your credentials to configure your personalized fitness plan."
            ),
            font=("Segoe UI", 10),
            fg=COLORS["subtext"],
            bg=COLORS["surface"],
            wraplength=400,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(4, 20))

        self.name_input = None
        self.confirm_input = None

        if is_signup:
            self._add_field_label("Full Name")
            self.name_input = StyledInput(
                self.form_container,
                placeholder="Enter your full name (e.g. Zainab Iman)",
            )
            self.name_input.pack(fill="x", pady=(0, 12))

        self._add_field_label("Username")
        self.username_input = StyledInput(
            self.form_container,
            placeholder="Choose a unique username" if is_signup else "Enter your username",
        )
        self.username_input.pack(fill="x", pady=(0, 12))

        self._add_field_label("Password")
        self.password_input = StyledInput(
            self.form_container,
            placeholder="Create a secure password" if is_signup else "Enter your password",
            is_password=True,
        )
        self.password_input.pack(fill="x", pady=(0, 12))

        if is_signup:
            self._add_field_label("Confirm Password")
            self.confirm_input = StyledInput(
                self.form_container,
                placeholder="Re-enter your password to verify",
                is_password=True,
            )
            self.confirm_input.pack(fill="x", pady=(0, 12))

        self.status_var = tk.StringVar(value="")
        tk.Label(
            self.form_container,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            fg="#B00020",
            bg=COLORS["surface"],
            wraplength=400,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(2, 8))

        action_btn = tk.Button(
            self.form_container,
            text="Complete Registration  ->" if is_signup else "Sign In to Workspace  ->",
            font=("Segoe UI", 11, "bold"),
            bg=COLORS["primary"],
            fg="#FFFFFF",
            activebackground=COLORS["primary_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            pady=11,
            command=self._attempt_signup if is_signup else self._attempt_login,
        )
        action_btn.pack(fill="x", pady=(4, 14))

        divider = tk.Frame(self.form_container, bg=COLORS["border"], height=1)
        divider.pack(fill="x", pady=(2, 12))

        switch_row = tk.Frame(self.form_container, bg=COLORS["surface"])
        switch_row.pack(fill="x")

        tk.Label(
            switch_row,
            text="Already registered?" if is_signup else "Don't have an account yet?",
            font=("Segoe UI", 9),
            fg=COLORS["subtext"],
            bg=COLORS["surface"],
        ).pack(side="left")

        tk.Button(
            switch_row,
            text="Sign in here" if is_signup else "Register as a new user",
            font=("Segoe UI", 9, "bold"),
            bg=COLORS["surface"],
            fg=COLORS["primary"],
            activebackground=COLORS["primary_light"],
            activeforeground=COLORS["primary"],
            relief="flat",
            cursor="hand2",
            command=self._toggle_mode,
        ).pack(side="left", padx=(6, 0))

    def _add_field_label(self, text: str):
        tk.Label(
            self.form_container,
            text=text,
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

    def _toggle_mode(self):
        self.mode = "signup" if self.mode == "login" else "login"
        self._render_auth_form()

    def _on_return(self, _event=None):
        if self.mode == "signup":
            self._attempt_signup()
        else:
            self._attempt_login()
        return "break"

    def _animate_logo(self):
        if not self.logo_canvas.winfo_exists():
            return
        self.logo_canvas.delete("all")
        cx, cy = 130, 130
        self.angle = (self.angle + 2.2) % 360
        self.pulse_phase = (self.pulse_phase + 0.07) % (2 * math.pi)
        pulse = 4 * math.sin(self.pulse_phase)

        self.logo_canvas.create_oval(
            cx - 108 - pulse,
            cy - 108 - pulse,
            cx + 108 + pulse,
            cy + 108 + pulse,
            outline="#9E3B52",
            width=2,
        )
        self.logo_canvas.create_oval(
            cx - 88,
            cy - 88,
            cx + 88,
            cy + 88,
            outline="#D88A9C",
            width=2,
        )

        self.logo_canvas.create_arc(
            cx - 96,
            cy - 96,
            cx + 96,
            cy + 96,
            start=self.angle,
            extent=95,
            style="arc",
            outline="#FFFFFF",
            width=4,
        )
        self.logo_canvas.create_arc(
            cx - 96,
            cy - 96,
            cx + 96,
            cy + 96,
            start=(self.angle + 180) % 360,
            extent=95,
            style="arc",
            outline=COLORS["gold"],
            width=4,
        )

        rad = math.radians(self.angle)
        r_outer = 62
        pts = []
        for idx in range(4):
            theta = rad + idx * (math.pi / 2)
            pts.extend([cx + r_outer * math.cos(theta), cy + r_outer * math.sin(theta)])
        self.logo_canvas.create_polygon(
            pts,
            fill="#83233A",
            outline=COLORS["gold"],
            width=2,
        )

        for offset in (0, 120, 240):
            orb = math.radians(self.angle * 1.5 + offset)
            ox = cx + 96 * math.cos(orb)
            oy = cy + 96 * math.sin(orb)
            self.logo_canvas.create_oval(
                ox - 5, oy - 5, ox + 5, oy + 5, fill="#FFFFFF", outline=""
            )

        self.logo_canvas.create_oval(
            cx - 42,
            cy - 42,
            cx + 42,
            cy + 42,
            fill="#FFFFFF",
            outline=COLORS["gold"],
            width=3,
        )
        self.logo_canvas.create_text(
            cx,
            cy - 5,
            text="FP",
            font=("Segoe UI", 20, "bold"),
            fill=COLORS["primary"],
        )
        self.logo_canvas.create_text(
            cx,
            cy + 17,
            text="AI",
            font=("Segoe UI", 10, "bold"),
            fill=COLORS["subtext"],
        )

        self._anim_job = self.root.after(30, self._animate_logo)

    def _attempt_login(self):
        username = self.username_input.get_clean()
        password = self.password_input.get_clean()
        if not username or not password:
            message = "Please enter both your username and password to sign in."
            self.status_var.set(message)
            messagebox.showerror("Missing Credentials", message, parent=self.root)
            return

        try:
            account = self.account_store.authenticate(username, password)
        except sqlite3.Error as exc:
            message = f"Local account storage failed:\n{exc}"
            self.status_var.set("Unable to access local account database.")
            messagebox.showerror("Database Error", message, parent=self.root)
            return

        if account is None:
            message = "No matching account found. Please verify your credentials or register first."
            self.status_var.set(message)
            messagebox.showerror("Authentication Failed", message, parent=self.root)
            return

        self._open_fitplan(account)

    def _attempt_signup(self):
        display_name = self.name_input.get_clean() if self.name_input else ""
        username = self.username_input.get_clean()
        password = self.password_input.get_clean()
        confirmation = self.confirm_input.get_clean() if self.confirm_input else ""

        if not display_name or not username or not password or not confirmation:
            message = "All registration fields are required to create your profile."
            self.status_var.set(message)
            messagebox.showerror("Incomplete Registration", message, parent=self.root)
            return
        if password != confirmation:
            message = "Password and confirmation do not match."
            self.status_var.set(message)
            messagebox.showerror("Password Mismatch", message, parent=self.root)
            return

        try:
            account = self.account_store.create_account(
                username, display_name, password
            )
        except AccountExistsError as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Username Unavailable", str(exc), parent=self.root)
            return
        except (ValueError, sqlite3.Error) as exc:
            self.status_var.set("Registration could not be completed.")
            messagebox.showerror("Registration Error", str(exc), parent=self.root)
            return

        messagebox.showinfo(
            "Registration Complete",
            f"Welcome, {display_name}! Your account has been registered successfully.",
            parent=self.root,
        )
        self._open_fitplan(account)

    def _open_fitplan(self, account: dict):
        if self._anim_job is not None:
            self.root.after_cancel(self._anim_job)
        self.root.unbind("<Return>")
        for child in self.root.winfo_children():
            child.destroy()
        FitPlanApp(self.root, account=account, account_store=self.account_store)


class ChatbotWindow(tk.Toplevel):
    """Multilingual FitPlan AI Coach chat window."""

    def __init__(self, master, user_name: str, decision_context: dict | None = None):
        super().__init__(master)
        self.title("FitPlan AI Coach")
        self.geometry("600x620")
        self.minsize(460, 440)
        self.configure(bg=COLORS["background"])
        self.bot = FitPlanChatbot(decision_context=decision_context) if FitPlanChatbot else None
        self._busy = False

        header = tk.Frame(self, bg=COLORS["primary"], height=54, padx=16)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="FITPLAN AI COACH",
            font=("Segoe UI", 12, "bold"),
            fg="#FFFFFF",
            bg=COLORS["primary"],
        ).pack(side="left", pady=13)

        model_name = getattr(self.bot, "model", "OpenRouter") if self.bot else "Unavailable"
        tk.Label(
            header,
            text=model_name,
            font=("Segoe UI", 8, "bold"),
            fg=COLORS["gold"],
            bg=COLORS["primary"],
        ).pack(side="right", pady=16)

        bottom = tk.Frame(
            self,
            bg=COLORS["surface"],
            padx=12,
            pady=10,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        bottom.pack(side="bottom", fill="x", padx=12, pady=(4, 12))

        self.send_btn = tk.Button(
            bottom,
            text="Send ->",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["primary"],
            fg="#FFFFFF",
            activebackground=COLORS["primary_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=16,
            pady=6,
            command=self._send,
        )
        self.send_btn.pack(side="right")

        self.entry = tk.Entry(
            bottom,
            font=("Segoe UI", 11),
            bg="#FFFFFF",
            fg=COLORS["text"],
            relief="solid",
            bd=1,
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 10))
        self.entry.bind("<Return>", self._on_enter)

        log_wrap = tk.Frame(
            self,
            bg=COLORS["surface"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        log_wrap.pack(side="top", fill="both", expand=True, padx=12, pady=(10, 4))

        sb = tk.Scrollbar(log_wrap, orient="vertical")
        self.log = tk.Text(
            log_wrap,
            font=("Segoe UI", 10),
            bg=COLORS["surface"],
            fg=COLORS["text"],
            wrap="word",
            padx=12,
            pady=10,
            relief="flat",
            state="disabled",
            yscrollcommand=sb.set,
        )
        sb.configure(command=self.log.yview)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        self.log.tag_configure("u_hdr", foreground=COLORS["primary"], font=("Segoe UI", 9, "bold"))
        self.log.tag_configure("u_txt", foreground=COLORS["text"], font=("Segoe UI", 10), lmargin1=10, lmargin2=10, spacing3=8)
        self.log.tag_configure("b_hdr", foreground=COLORS["primary_dark"], font=("Segoe UI", 9, "bold"))
        self.log.tag_configure("b_txt", foreground=COLORS["text"], font=("Segoe UI", 10), lmargin1=10, lmargin2=10, spacing3=10)

        self._append("AI Coach", f"Assalam-o-Alaikum {user_name}! Ask me in Urdu, Roman Urdu, or English.", is_user=False)
        self.entry.focus_set()

    def _on_enter(self, _e=None):
        self._send()
        return "break"

    def _append(self, who: str, msg: str, is_user: bool):
        if not self.winfo_exists():
            return
        self.log.configure(state="normal")
        self.log.insert("end", f"{who}\n", "u_hdr" if is_user else "b_hdr")
        self.log.insert("end", f"{msg}\n\n", "u_txt" if is_user else "b_txt")
        self.log.configure(state="disabled")
        self.log.see("end")

    def _send(self):
        if self._busy:
            return
        q = self.entry.get().strip()
        if not q:
            self.entry.focus_set()
            return

        self.entry.delete(0, "end")
        self._append("You", q, is_user=True)
        self._busy = True
        self.send_btn.configure(state="disabled", text="Sending...")

        def run_bot():
            try:
                reply = self.bot.ask(q) if self.bot else "Chatbot module not loaded."
            except Exception as err:
                reply = f"Error: {err}"
            try:
                root_win = self.winfo_toplevel()
                if root_win.winfo_exists():
                    root_win.after(0, lambda r=reply: self._finish(r))
            except Exception:
                pass

        threading.Thread(target=run_bot, daemon=True).start()

    def _finish(self, reply: str):
        try:
            if self.winfo_exists():
                self._append("AI Coach", reply, is_user=False)
        finally:
            self._busy = False
            if self.winfo_exists() and self.send_btn.winfo_exists():
                self.send_btn.configure(state="normal", text="Send ->")
                self.entry.focus_set()


class FitPlanApp:
    """Multi-screen wizard with structured card-based UI and PDF generation."""

    def __init__(self, root: tk.Tk, account: dict, account_store: AccountStore):
        self.root = root
        self.user_id = account["user_id"]
        self.user_name = account["display_name"]
        self.username = account["username"]
        self.account_store = account_store

        self.root.title("FitPlan AI - Personalized Nutrition & Fitness Suite")
        self.root.geometry("1140x780")
        self.root.minsize(980, 680)
        self.root.configure(bg=COLORS["background"])

        self.foods_df, self.exercises_df = load_datasets()
        self.last_decision: dict | None = None
        self.last_rendered: dict | None = None
        self.form_snapshot: dict[str, str] = {}

        self._configure_ttk_styles()
        self.show_profile_screen()
        if not getattr(self, "_chat_btn_added", False):
            self._chat_btn_added = True
            _chat_bar = tk.Frame(self.root if hasattr(self, "root") else self, bg=COLORS["background"])
            _chat_bar.pack(side="bottom", fill="x", padx=20, pady=(0, 8))
            tk.Button(
                _chat_bar,
                text="AI Coach Chat",
                font=("Segoe UI", 9, "bold"),
                bg=COLORS["gold"],
                fg=COLORS["primary"],
                relief="flat",
                cursor="hand2",
                padx=14,
                pady=5,
                command=self._open_chatbot,
            ).pack(side="right")

    def _configure_ttk_styles(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "FitPlan.TCombobox",
            fieldbackground=COLORS["background"],
            background=COLORS["primary_light"],
            foreground=COLORS["text"],
            bordercolor=COLORS["border"],
            arrowcolor=COLORS["primary"],
            padding=8,
        )

    def _clear_root(self):
        for child in self.root.winfo_children():
            child.destroy()

    def _build_topbar(self, step_label: str, back_callback=None):
        bar = tk.Frame(self.root, bg=COLORS["primary"], height=66, padx=32)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        left = tk.Frame(bar, bg=COLORS["primary"])
        left.pack(side="left", fill="y")

        if back_callback is not None:
            tk.Button(
                left,
                text="<- Back",
                font=("Segoe UI", 10, "bold"),
                bg="#83233A",
                fg="#FFFFFF",
                activebackground=COLORS["primary_dark"],
                activeforeground="#FFFFFF",
                relief="flat",
                cursor="hand2",
                padx=14,
                pady=5,
                command=back_callback,
            ).pack(side="left", pady=15, padx=(0, 16))

        tk.Label(
            left,
            text="FITPLAN AI",
            font=("Segoe UI", 15, "bold"),
            fg="#FFFFFF",
            bg=COLORS["primary"],
        ).pack(side="left", pady=16)

        tk.Label(
            left,
            text=f"   |   {step_label}",
            font=("Segoe UI", 11),
            fg=COLORS["gold"],
            bg=COLORS["primary"],
        ).pack(side="left", pady=16)

        right = tk.Frame(bar, bg=COLORS["primary"])
        right.pack(side="right", fill="y")

        tk.Label(
            right,
            text=f"Signed in as {self.user_name}",
            font=("Segoe UI", 10, "bold"),
            fg="#FFFFFF",
            bg=COLORS["primary"],
        ).pack(side="left", padx=(0, 16), pady=18)

        tk.Button(
            right,
            text="Sign Out",
            font=("Segoe UI", 9, "bold"),
            bg="#FFFFFF",
            fg=COLORS["primary"],
            activebackground=COLORS["gold"],
            activeforeground=COLORS["primary"],
            relief="flat",
            cursor="hand2",
            padx=14,
            pady=5,
            command=self._logout,
        ).pack(side="left", pady=16)

    def _open_chatbot(self):
        ctx = getattr(self, "last_decision", None)
        acc = getattr(self, "account", None)
        uname = str(acc.get("username")) if isinstance(acc, dict) and acc.get("username") else str(getattr(self, "user_name", "User"))
        parent = self.root if hasattr(self, "root") else self.winfo_toplevel()
        ChatbotWindow(parent, user_name=uname, decision_context=ctx)

    def _logout(self):
        self._clear_root()
        LoginScreen(self.root, account_store=self.account_store)

    def show_profile_screen(self):
        self._clear_root()
        self._build_topbar("Step 1 of 3 - Personal & Dietary Assessment")

        outer = tk.Frame(self.root, bg=COLORS["background"], padx=40, pady=26)
        outer.pack(fill="both", expand=True)

        card = tk.Frame(
            outer,
            bg=COLORS["surface"],
            padx=36,
            pady=28,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        card.pack(fill="both", expand=True)

        tk.Label(
            card,
            text="PERSONAL HEALTH & NUTRITION PROFILE",
            font=("Segoe UI", 8, "bold"),
            bg=COLORS["primary_light"],
            fg=COLORS["primary"],
            padx=10,
            pady=3,
        ).pack(anchor="w")

        tk.Label(
            card,
            text="Configure Your Biometrics, Budget & Preferences",
            font=("Segoe UI", 18, "bold"),
            fg=COLORS["text"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(8, 2))

        tk.Label(
            card,
            text="Complete the fields below to generate a tailored 7-day meal schedule, macro breakdown, and shopping list.",
            font=("Segoe UI", 10),
            fg=COLORS["subtext"],
            bg=COLORS["surface"],
            anchor="w",
        ).pack(fill="x", pady=(0, 20))

        grid = tk.Frame(card, bg=COLORS["surface"])
        grid.pack(fill="both", expand=True)
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="col")

        self.entries: dict[str, StyledInput] = {}
        self.combos: dict[str, ttk.Combobox] = {}

        entry_specs = [
            ("age", "Age (Years)", "Enter age (e.g. 21)", 0, 0),
            ("height_cm", "Height (cm)", "Enter height in cm (e.g. 162)", 0, 1),
            ("weight_kg", "Weight (kg)", "Enter weight in kg (e.g. 54)", 0, 2),
            ("cheat_cap", "Day 7 Cheat Cap (kcal)", "Enter calorie limit (e.g. 2150)", 3, 0),
            ("allergies", "Food Allergies (Optional)", "e.g. peanut, shellfish", 3, 1),
            ("dislikes", "Excluded / Disliked Foods (Optional)", "e.g. mushroom, bitter gourd", 3, 2),
        ]

        for key, label_text, hint, row, col in entry_specs:
            cell = tk.Frame(grid, bg=COLORS["surface"], padx=10, pady=7)
            cell.grid(row=row, column=col, sticky="ew")
            tk.Label(
                cell,
                text=label_text,
                font=("Segoe UI", 9, "bold"),
                fg=COLORS["text"],
                bg=COLORS["surface"],
            ).pack(anchor="w", pady=(0, 5))
            ent = StyledInput(cell, placeholder=hint)
            ent.pack(fill="x")
            if self.form_snapshot.get(key):
                ent.set_value(self.form_snapshot[key])
            self.entries[key] = ent

        combo_specs = [
            ("gender", "Gender", "Select gender...", sorted(VALID_GENDERS), 1, 0),
            ("activity", "Activity Level", "Select activity level...", sorted(VALID_ACTIVITIES), 1, 1),
            ("goal", "Primary Fitness Goal", "Select fitness goal...", sorted(VALID_GOALS), 1, 2),
            ("budget", "Weekly Food Budget", "Select budget tier...", sorted(VALID_BUDGETS), 2, 0),
            ("diet", "Dietary Preference", "Select diet rule...", sorted(VALID_DIETS), 2, 1),
            ("equipment", "Available Workout Equipment", "Select equipment...", sorted(VALID_EQUIPMENT), 2, 2),
        ]

        for key, label_text, prompt, options, row, col in combo_specs:
            cell = tk.Frame(grid, bg=COLORS["surface"], padx=10, pady=7)
            cell.grid(row=row, column=col, sticky="ew")
            tk.Label(
                cell,
                text=label_text,
                font=("Segoe UI", 9, "bold"),
                fg=COLORS["text"],
                bg=COLORS["surface"],
            ).pack(anchor="w", pady=(0, 5))
            cb = ttk.Combobox(
                cell,
                values=options,
                state="readonly",
                style="FitPlan.TCombobox",
                font=("Segoe UI", 10),
            )
            cb.set(self.form_snapshot.get(key) or prompt)
            cb.pack(fill="x")
            self.combos[key] = cb

        footer = tk.Frame(card, bg=COLORS["surface"])
        footer.pack(fill="x", pady=(20, 0))

        tk.Button(
            footer,
            text="Reset All Fields",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["primary_light"],
            fg=COLORS["primary"],
            activebackground=COLORS["border"],
            activeforeground=COLORS["primary"],
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=11,
            command=self._clear_form_fields,
        ).pack(side="left")

        tk.Button(
            footer,
            text="Generate My FitPlan  ->",
            font=("Segoe UI", 11, "bold"),
            bg=COLORS["primary"],
            fg="#FFFFFF",
            activebackground=COLORS["primary_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=30,
            pady=11,
            command=self._submit_profile,
        ).pack(side="right")

    def _clear_form_fields(self):
        self.form_snapshot.clear()
        for ent in self.entries.values():
            ent.show_placeholder()
        prompts = {
            "gender": "Select gender...",
            "activity": "Select activity level...",
            "goal": "Select fitness goal...",
            "budget": "Select budget tier...",
            "diet": "Select diet rule...",
            "equipment": "Select equipment...",
        }
        for key, cb in self.combos.items():
            cb.set(prompts[key])

    def _submit_profile(self):
        raw_input = {}
        for key, ent in self.entries.items():
            val = ent.get_clean()
            raw_input[key] = val
            self.form_snapshot[key] = val

        for key, cb in self.combos.items():
            val = cb.get().strip()
            if val.startswith("Select "):
                val = ""
            raw_input[key] = val
            self.form_snapshot[key] = val

        missing = [
            label
            for field, label in (
                ("age", "Age"),
                ("gender", "Gender"),
                ("height_cm", "Height"),
                ("weight_kg", "Weight"),
                ("activity", "Activity Level"),
                ("goal", "Primary Fitness Goal"),
                ("budget", "Weekly Food Budget"),
                ("diet", "Dietary Preference"),
            )
            if not raw_input.get(field)
        ]
        if missing:
            messagebox.showwarning(
                "Incomplete Assessment",
                "Please complete the following required fields:\n- "
                + "\n- ".join(missing),
                parent=self.root,
            )
            return

        if not raw_input.get("cheat_cap"):
            raw_input["cheat_cap"] = "2150"
        if not raw_input.get("equipment"):
            raw_input["equipment"] = "any"

        try:
            profile = validate_user_profile(raw_input)
            decision = build_fitplan(profile, self.foods_df, self.exercises_df)
            rendered = render_outputs(decision, output_path="my_fitplan.md")
        except ValueError as exc:
            messagebox.showerror("Validation Notice", str(exc), parent=self.root)
            return
        except Exception as exc:
            messagebox.showerror("Processing Error", str(exc), parent=self.root)
            return

        try:
            self.account_store.save_profile(self.user_id, profile)
        except Exception:
            pass

        self.last_decision = decision
        self.last_rendered = rendered
        self.show_choice_screen()

    def show_choice_screen(self):
        self._clear_root()
        self._build_topbar(
            "Step 2 of 3 - Select Report View",
            back_callback=self.show_profile_screen,
        )

        outer = tk.Frame(self.root, bg=COLORS["background"], padx=42, pady=30)
        outer.pack(fill="both", expand=True)

        if self.last_rendered and self.last_rendered.get("blocked_underweight"):
            card = tk.Frame(
                outer,
                bg=COLORS["surface"],
                padx=48,
                pady=44,
                highlightbackground=COLORS["border"],
                highlightthickness=1,
            )
            card.pack(fill="both", expand=True)

            tk.Label(
                card,
                text="HEALTH & WELLNESS GUIDANCE",
                font=("Segoe UI", 9, "bold"),
                bg=COLORS["primary_light"],
                fg=COLORS["primary"],
                padx=12,
                pady=4,
            ).pack(pady=(16, 12))

            tk.Label(
                card,
                text="Prioritizing Your Healthy Nourishment",
                font=("Segoe UI", 21, "bold"),
                fg=COLORS["text"],
                bg=COLORS["surface"],
            ).pack(pady=(0, 14))

            tk.Label(
                card,
                text=self.last_rendered["wellness_message"],
                font=("Segoe UI", 12),
                fg=COLORS["subtext"],
                bg=COLORS["surface"],
                wraplength=680,
                justify="center",
            ).pack(pady=(0, 28))

            tk.Button(
                card,
                text="<- Return to Assessment",
                font=("Segoe UI", 11, "bold"),
                bg=COLORS["primary"],
                fg="#FFFFFF",
                relief="flat",
                cursor="hand2",
                padx=26,
                pady=11,
                command=self.show_profile_screen,
            ).pack()
            return

        tk.Label(
            outer,
            text="Your Personalized FitPlan Report Is Ready",
            font=("Segoe UI", 21, "bold"),
            fg=COLORS["text"],
            bg=COLORS["background"],
        ).pack(anchor="w")

        tk.Label(
            outer,
            text="Choose a dedicated module below to inspect structured cards, or export the complete dossier as a PDF.",
            font=("Segoe UI", 10),
            fg=COLORS["subtext"],
            bg=COLORS["background"],
        ).pack(anchor="w", pady=(3, 24))

        cards_row = tk.Frame(outer, bg=COLORS["background"])
        cards_row.pack(fill="both", expand=True)
        for idx in range(3):
            cards_row.columnconfigure(idx, weight=1, uniform="choice")
        cards_row.rowconfigure(0, weight=1)

        choices = [
            (
                "MODULE 01",
                "7-Day Diet & Workout Plan",
                "Explore structured daily cards covering breakfast, lunch, dinner, Day 7 controlled cheat alternatives, and daily workout routines.",
                "View 7-Day Schedule  ->",
                self.show_plan_screen,
            ),
            (
                "MODULE 02",
                "Executive Summary & Macros",
                "Inspect your calculated BMR, TDEE, daily calorie target, protein/carbs/fat distribution, and active dietary constraints.",
                "View Summary Cards  ->",
                self.show_summary_screen,
            ),
            (
                "MODULE 03",
                "Weekly Grocery Checklist",
                "Browse an itemized shopping layout organized by ingredient, standard serving size, and total weekly scaled servings.",
                "View Grocery Cards  ->",
                self.show_grocery_screen,
            ),
        ]

        for col, (tag, title, desc, btn_text, cmd) in enumerate(choices):
            card = tk.Frame(
                cards_row,
                bg=COLORS["surface"],
                padx=26,
                pady=26,
                highlightbackground=COLORS["border"],
                highlightthickness=1,
            )
            card.grid(row=0, column=col, sticky="nsew", padx=10)

            tk.Label(
                card,
                text=tag,
                font=("Segoe UI", 8, "bold"),
                bg=COLORS["primary_light"],
                fg=COLORS["primary"],
                padx=10,
                pady=4,
            ).pack(anchor="w")

            tk.Label(
                card,
                text=title,
                font=("Segoe UI", 16, "bold"),
                fg=COLORS["text"],
                bg=COLORS["surface"],
                wraplength=260,
                justify="left",
            ).pack(anchor="w", pady=(14, 8))

            tk.Label(
                card,
                text=desc,
                font=("Segoe UI", 10),
                fg=COLORS["subtext"],
                bg=COLORS["surface"],
                wraplength=260,
                justify="left",
            ).pack(anchor="w", fill="x", expand=True)

            tk.Button(
                card,
                text=btn_text,
                font=("Segoe UI", 10, "bold"),
                bg=COLORS["primary"],
                fg="#FFFFFF",
                activebackground=COLORS["primary_dark"],
                activeforeground="#FFFFFF",
                relief="flat",
                cursor="hand2",
                pady=11,
                command=cmd,
            ).pack(fill="x", pady=(18, 0))

        bottom_bar = tk.Frame(outer, bg=COLORS["background"])
        bottom_bar.pack(fill="x", pady=(24, 0))

        tk.Button(
            bottom_bar,
            text="<- Modify Profile Inputs",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["primary_light"],
            fg=COLORS["primary"],
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=11,
            command=self.show_profile_screen,
        ).pack(side="left")

        tk.Button(
            bottom_bar,
            text="Export Full Dossier as PDF",
            font=("Segoe UI", 11, "bold"),
            bg=COLORS["primary"],
            fg="#FFFFFF",
            activebackground=COLORS["primary_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=26,
            pady=11,
            command=self._download_full_pdf,
        ).pack(side="right")

    def _build_detail_header(self, title: str, subtitle: str):
        header = tk.Frame(self.root, bg=COLORS["background"], padx=38, pady=18)
        header.pack(fill="x")

        left = tk.Frame(header, bg=COLORS["background"])
        left.pack(side="left")

        tk.Label(
            left,
            text=title,
            font=("Segoe UI", 19, "bold"),
            fg=COLORS["text"],
            bg=COLORS["background"],
        ).pack(anchor="w")

        tk.Label(
            left,
            text=subtitle,
            font=("Segoe UI", 10),
            fg=COLORS["subtext"],
            bg=COLORS["background"],
        ).pack(anchor="w", pady=(2, 0))

        right = tk.Frame(header, bg=COLORS["background"])
        right.pack(side="right")

        tk.Button(
            right,
            text="<- All Modules",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["primary_light"],
            fg=COLORS["primary"],
            relief="flat",
            cursor="hand2",
            padx=16,
            pady=9,
            command=self.show_choice_screen,
        ).pack(side="left", padx=(0, 10))

        tk.Button(
            right,
            text="Export Complete PDF",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["primary"],
            fg="#FFFFFF",
            activebackground=COLORS["primary_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=18,
            pady=9,
            command=self._download_full_pdf,
        ).pack(side="left")

    def show_summary_screen(self):
        self._clear_root()
        self._build_topbar(
            "Step 3 of 3 - Executive Nutrition Summary",
            back_callback=self.show_choice_screen,
        )
        self._build_detail_header(
            "Executive Nutrition & Metabolic Summary",
            "Calculated energy expenditure, daily macro targets, and active dietary rules.",
        )

        decision = self.last_decision
        profile = decision["profile"]
        macros = decision["macros"]
        day_seven = decision["days"][-1]

        body = tk.Frame(self.root, bg=COLORS["background"], padx=38, pady=6)
        body.pack(fill="both", expand=True)

        kpi_row = tk.Frame(body, bg=COLORS["background"])
        kpi_row.pack(fill="x", pady=(0, 18))
        for i in range(4):
            kpi_row.columnconfigure(i, weight=1, uniform="kpi")

        kpis = [
            ("DAILY CALORIE TARGET", f"{decision['daily_kcal']} kcal", f"TDEE: {decision['tdee']} kcal"),
            ("PROTEIN TARGET", f"{macros['protein_g']} g / day", "Muscle repair & satiety"),
            ("CARBOHYDRATES", f"{macros['carbs_g']} g / day", "Sustained training energy"),
            ("HEALTHY FATS", f"{macros['fat_g']} g / day", "Hormonal & cellular balance"),
        ]
        for col, (lbl, val, note) in enumerate(kpis):
            box = tk.Frame(
                kpi_row,
                bg=COLORS["surface"],
                padx=20,
                pady=18,
                highlightbackground=COLORS["border"],
                highlightthickness=1,
            )
            box.grid(row=0, column=col, sticky="nsew", padx=7)
            tk.Label(
                box,
                text=lbl,
                font=("Segoe UI", 8, "bold"),
                fg=COLORS["primary"],
                bg=COLORS["surface"],
            ).pack(anchor="w")
            tk.Label(
                box,
                text=val,
                font=("Segoe UI", 18, "bold"),
                fg=COLORS["text"],
                bg=COLORS["surface"],
            ).pack(anchor="w", pady=(6, 2))
            tk.Label(
                box,
                text=note,
                font=("Segoe UI", 9),
                fg=COLORS["subtext"],
                bg=COLORS["surface"],
            ).pack(anchor="w")

        panels = tk.Frame(body, bg=COLORS["background"])
        panels.pack(fill="both", expand=True, pady=(0, 20))
        panels.columnconfigure(0, weight=1, uniform="panel")
        panels.columnconfigure(1, weight=1, uniform="panel")
        panels.rowconfigure(0, weight=1)

        left_box = tk.Frame(
            panels,
            bg=COLORS["surface"],
            padx=24,
            pady=22,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        left_box.grid(row=0, column=0, sticky="nsew", padx=7)

        tk.Label(
            left_box,
            text="Biometrics & Metabolic Baseline",
            font=("Segoe UI", 14, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["surface"],
        ).pack(anchor="w", pady=(0, 14))

        bio_rows = [
            ("Age & Gender", f"{profile['age']} years  |  {profile['gender'].title()}"),
            ("Height & Weight", f"{profile['height_cm']:g} cm  |  {profile['weight_kg']:g} kg"),
            ("Activity Level", profile["activity"].replace("_", " ").title()),
            ("Basal Metabolic Rate (BMR)", f"{decision['bmr']} kcal / day"),
            ("Total Daily Energy (TDEE)", f"{decision['tdee']} kcal / day"),
        ]
        for k, v in bio_rows:
            self._add_kv_box(left_box, k, v)

        right_box = tk.Frame(
            panels,
            bg=COLORS["surface"],
            padx=24,
            pady=22,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        right_box.grid(row=0, column=1, sticky="nsew", padx=7)

        tk.Label(
            right_box,
            text="Program Goals & Dietary Constraints",
            font=("Segoe UI", 14, "bold"),
            fg=COLORS["primary"],
            bg=COLORS["surface"],
        ).pack(anchor="w", pady=(0, 14))

        excluded_str = ", ".join(profile["excluded_items"]) or "None specified"
        pref_rows = [
            ("Primary Fitness Goal", profile["goal"].replace("_", " ").title()),
            ("Weekly Budget Tier", profile["budget"].title()),
            ("Dietary Preference", profile["diet"].replace("_", " ").title()),
            ("Day 7 Cheat-Day Limit", f"{day_seven['day_cap']} kcal (Max cap: {profile['cheat_cap']} kcal)"),
            ("Excluded Allergens / Items", excluded_str),
        ]
        for k, v in pref_rows:
            self._add_kv_box(right_box, k, v)

    def _add_kv_box(self, parent, key_text: str, val_text: str):
        row = tk.Frame(
            parent,
            bg=COLORS["primary_tint"],
            padx=14,
            pady=9,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        row.pack(fill="x", pady=5)
        tk.Label(
            row,
            text=key_text,
            font=("Segoe UI", 9, "bold"),
            fg=COLORS["subtext"],
            bg=COLORS["primary_tint"],
        ).pack(side="left")
        tk.Label(
            row,
            text=val_text,
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["primary_tint"],
        ).pack(side="right")

    def show_grocery_screen(self):
        self._clear_root()
        self._build_topbar(
            "Step 3 of 3 - Consolidated Grocery Checklist",
            back_callback=self.show_choice_screen,
        )
        self._build_detail_header(
            "Consolidated Weekly Grocery List",
            "Scaled ingredient quantities compiled across all 7 days of your meal plan.",
        )

        scroll = ScrollableFrame(self.root, bg=COLORS["background"])
        scroll.pack(fill="both", expand=True, padx=38, pady=(0, 22))

        grid = tk.Frame(scroll.inner, bg=COLORS["background"])
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1, uniform="gcol")
        grid.columnconfigure(1, weight=1, uniform="gcol")

        items = self.last_decision.get("grocery_list", [])
        if not items:
            tk.Label(
                grid,
                text="No grocery items generated for this plan.",
                font=("Segoe UI", 11),
                fg=COLORS["subtext"],
                bg=COLORS["background"],
            ).grid(row=0, column=0, sticky="w", pady=20)
            return

        for idx, item in enumerate(items):
            r, c = divmod(idx, 2)
            box = tk.Frame(
                grid,
                bg=COLORS["surface"],
                padx=18,
                pady=14,
                highlightbackground=COLORS["border"],
                highlightthickness=1,
            )
            box.grid(row=r, column=c, sticky="ew", padx=7, pady=6)

            top = tk.Frame(box, bg=COLORS["surface"])
            top.pack(fill="x")

            tk.Label(
                top,
                text=f"[OK]  {item['name']}",
                font=("Segoe UI", 11, "bold"),
                fg=COLORS["text"],
                bg=COLORS["surface"],
            ).pack(side="left")

            tk.Label(
                top,
                text=f"{item['total_servings']} servings",
                font=("Segoe UI", 9, "bold"),
                bg=COLORS["primary_light"],
                fg=COLORS["primary"],
                padx=10,
                pady=2,
            ).pack(side="right")

            tk.Label(
                box,
                text=f"Standard Serving Size: {item['serving_size']}",
                font=("Segoe UI", 9),
                fg=COLORS["subtext"],
                bg=COLORS["surface"],
            ).pack(anchor="w", pady=(6, 0))

    def show_plan_screen(self):
        self._clear_root()
        self._build_topbar(
            "Step 3 of 3 - 7-Day Diet & Workout Schedule",
            back_callback=self.show_choice_screen,
        )
        self._build_detail_header(
            "7-Day Personalized Meal & Exercise Schedule",
            "Each day is structured with portion-scaled meals, calorie targets, and tailored workouts.",
        )

        scroll = ScrollableFrame(self.root, bg=COLORS["background"])
        scroll.pack(fill="both", expand=True, padx=38, pady=(0, 22))

        for day in self.last_decision["days"]:
            is_cheat = day.get("is_cheat_day", False)
            card_bg = "#FFF8FA" if is_cheat else COLORS["surface"]
            border_col = COLORS["accent"] if is_cheat else COLORS["border"]

            day_card = tk.Frame(
                scroll.inner,
                bg=card_bg,
                padx=24,
                pady=20,
                highlightbackground=border_col,
                highlightthickness=2 if is_cheat else 1,
            )
            day_card.pack(fill="x", pady=8)

            header = tk.Frame(day_card, bg=card_bg)
            header.pack(fill="x", pady=(0, 12))

            day_title = (
                f"Day {day['day']}  -  Controlled Cheat Day"
                if is_cheat
                else f"Day {day['day']}  -  Balanced Nutrition & Training"
            )
            tk.Label(
                header,
                text=day_title,
                font=("Segoe UI", 14, "bold"),
                fg=COLORS["primary"],
                bg=card_bg,
            ).pack(side="left")

            total_cal = day.get("total_calories", day["day_cap"])
            cap_label = "Cap" if is_cheat else "Target"
            tk.Label(
                header,
                text=f"Estimated: {total_cal} / {day['day_cap']} kcal ({cap_label})",
                font=("Segoe UI", 9, "bold"),
                bg=COLORS["primary"] if is_cheat else COLORS["primary_light"],
                fg="#FFFFFF" if is_cheat else COLORS["primary"],
                padx=12,
                pady=4,
            ).pack(side="right")

            meals_row = tk.Frame(day_card, bg=card_bg)
            meals_row.pack(fill="x", pady=(0, 10))
            num_meals = max(1, len(day["meals"]))
            for i in range(num_meals):
                meals_row.columnconfigure(i, weight=1, uniform=f"meal_{day['day']}")

            for idx, meal in enumerate(day["meals"]):
                m_box = tk.Frame(
                    meals_row,
                    bg=COLORS["primary_tint"],
                    padx=14,
                    pady=12,
                    highlightbackground=COLORS["border"],
                    highlightthickness=1,
                )
                m_box.grid(row=0, column=idx, sticky="nsew", padx=5)

                slot_name = (
                    "Moderate Fast-Food (Lunch)"
                    if meal.get("is_fast_food")
                    else str(meal["slot"]).title()
                )
                tk.Label(
                    m_box,
                    text=slot_name.upper(),
                    font=("Segoe UI", 8, "bold"),
                    fg=COLORS["primary"],
                    bg=COLORS["primary_tint"],
                ).pack(anchor="w")

                tk.Label(
                    m_box,
                    text=meal["name"],
                    font=("Segoe UI", 11, "bold"),
                    fg=COLORS["text"],
                    bg=COLORS["primary_tint"],
                    wraplength=270,
                    justify="left",
                ).pack(anchor="w", pady=(4, 4))

                tk.Label(
                    m_box,
                    text=f"{meal['serving_size']} (x{meal['scale']})  |  ~{meal['calories']} kcal",
                    font=("Segoe UI", 9),
                    fg=COLORS["subtext"],
                    bg=COLORS["primary_tint"],
                ).pack(anchor="w")

            if is_cheat and day.get("fast_food_alternatives"):
                alt_box = tk.Frame(
                    day_card,
                    bg=COLORS["primary_light"],
                    padx=14,
                    pady=10,
                    highlightbackground=COLORS["border"],
                    highlightthickness=1,
                )
                alt_box.pack(fill="x", pady=(0, 10))
                tk.Label(
                    alt_box,
                    text="Alternative Cheat-Meal Swaps (Choose One Instead):",
                    font=("Segoe UI", 9, "bold"),
                    fg=COLORS["primary"],
                    bg=COLORS["primary_light"],
                ).pack(anchor="w")
                for opt in day["fast_food_alternatives"]:
                    tk.Label(
                        alt_box,
                        text=(
                            f"-  {opt['name']} ({opt['portion']} - {opt['calories']} kcal | "
                            f"Day Total if swapped: {opt['estimated_day_total_calories']} / {day['day_cap']} kcal)"
                        ),
                        font=("Segoe UI", 9),
                        fg=COLORS["text"],
                        bg=COLORS["primary_light"],
                    ).pack(anchor="w", pady=1)

            wk_box = tk.Frame(
                day_card,
                bg=COLORS["success_bg"],
                padx=14,
                pady=9,
                highlightbackground="#CBE5D7",
                highlightthickness=1,
            )
            wk_box.pack(fill="x")
            tk.Label(
                wk_box,
                text=f"DAILY WORKOUT:   {day['workout']}",
                font=("Segoe UI", 9, "bold"),
                fg=COLORS["success_fg"],
                bg=COLORS["success_bg"],
            ).pack(anchor="w")

    def _download_full_pdf(self):
        if not self.last_rendered:
            return
        save_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save FitPlan AI Report as PDF",
            defaultextension=".pdf",
            initialfile="FitPlan_AI_Report.pdf",
            filetypes=[("PDF Documents", "*.pdf")],
        )
        if not save_path:
            return

        full_report = "\n\n".join(
            [
                self.last_rendered["daily_summary"],
                "-" * 72,
                self.last_rendered["grocery_text"],
                "-" * 72,
                self.last_rendered["plan_text"],
            ]
        )
        try:
            export_text_to_pdf(
                "FitPlan AI - Complete 7-Day Diet & Workout Report",
                full_report,
                save_path,
            )
            messagebox.showinfo(
                "PDF Exported",
                f"Your complete FitPlan AI report has been saved to:\n{save_path}",
                parent=self.root,
            )
        except Exception as exc:
            messagebox.showerror(
                "Export Error",
                f"Unable to generate PDF file:\n{exc}",
                parent=self.root,
            )


if __name__ == "__main__":
    root = tk.Tk()
    LoginScreen(root)
    root.mainloop()