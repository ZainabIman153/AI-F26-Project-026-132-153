import sqlite3
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

from modules.accounts import AccountExistsError, AccountStore
from modules.act import render_outputs
from modules.decide import build_fitplan
from modules.perceive import load_datasets, validate_user_profile


class FitPlanApp:
    WATER_TARGET_ML = 2000
    WATER_GLASS_ML = 250

    COLORS = {
        "background": "#FAF7F8",
        "surface": "#FFFFFF",
        "primary": "#6D1B2E",
        "primary_hover": "#521221",
        "text": "#241418",
        "muted": "#6E565C",
        "border": "#E5C8CF",
        "soft": "#F7EEF0",
    }

    DEFAULTS = {
        "age_var": "21",
        "gender_var": "female",
        "height_var": "162",
        "weight_var": "54",
        "activity_var": "moderate",
        "goal_var": "maintenance",
        "budget_var": "low",
        "diet_var": "no_meat",
        "excluded_var": "peanut",
        "equipment_var": "any",
        "cheat_var": "2150",
    }

    PROFILE_FIELDS = {
        "age_var": "age",
        "gender_var": "gender",
        "height_var": "height_cm",
        "weight_var": "weight_kg",
        "activity_var": "activity",
        "goal_var": "goal",
        "budget_var": "budget",
        "diet_var": "diet",
        "excluded_var": "excluded_items",
        "equipment_var": "equipment",
        "cheat_var": "cheat_cap",
    }

    def __init__(self, root: tk.Tk, account: dict, account_store: AccountStore):
        self.root = root
        self.user_id = account["user_id"]
        self.user_name = account["display_name"]
        self.username = account["username"]
        self.account_store = account_store
        self.saved_profile = self.account_store.load_profile(self.user_id)
        self.root.title("FitPlan AI - Smart Diet & Workout Planner")
        self.root.geometry("1180x820")
        self.root.minsize(1000, 700)
        self.root.configure(bg=self.COLORS["background"])

        self._configure_style()
        self.foods_df, self.exercises_df = load_datasets(
            "data/foods.csv", "data/exercises.csv"
        )
        self._build_ui()

    def _configure_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            ".",
            font=("Segoe UI", 10),
            background=self.COLORS["background"],
            foreground=self.COLORS["text"],
        )
        style.configure("App.TFrame", background=self.COLORS["background"])
        style.configure("TFrame", background=self.COLORS["background"])
        style.configure(
            "TLabelframe",
            background=self.COLORS["surface"],
            bordercolor=self.COLORS["border"],
            relief="solid",
        )
        style.configure(
            "TLabelframe.Label",
            background=self.COLORS["surface"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "TLabel",
            background=self.COLORS["background"],
            foreground=self.COLORS["text"],
        )
        style.configure(
            "TButton",
            background=self.COLORS["soft"],
            foreground=self.COLORS["primary"],
            bordercolor=self.COLORS["border"],
            padding=(10, 8),
        )
        style.map(
            "TButton",
            background=[
                ("active", self.COLORS["border"]),
                ("pressed", self.COLORS["border"]),
            ],
            foreground=[("disabled", self.COLORS["muted"])],
        )
        style.configure(
            "TEntry",
            fieldbackground=self.COLORS["surface"],
            foreground=self.COLORS["text"],
            bordercolor=self.COLORS["border"],
            padding=(7, 6),
        )
        style.configure(
            "TCombobox",
            fieldbackground=self.COLORS["surface"],
            background=self.COLORS["surface"],
            foreground=self.COLORS["text"],
            bordercolor=self.COLORS["border"],
            padding=(6, 5),
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", self.COLORS["surface"])],
            selectbackground=[("readonly", self.COLORS["surface"])],
            selectforeground=[("readonly", self.COLORS["text"])],
        )
        style.configure(
            "TCheckbutton",
            background=self.COLORS["surface"],
            foreground=self.COLORS["text"],
        )
        style.configure("Header.TFrame", background=self.COLORS["primary"])
        style.configure(
            "HeaderTitle.TLabel",
            background=self.COLORS["primary"],
            foreground="#FFFFFF",
            font=("Segoe UI", 21, "bold"),
        )
        style.configure(
            "HeaderSubtitle.TLabel",
            background=self.COLORS["primary"],
            foreground=self.COLORS["soft"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "Panel.TLabelframe",
            background=self.COLORS["surface"],
            bordercolor=self.COLORS["border"],
            relief="solid",
            padding=14,
        )
        style.configure(
            "Panel.TLabelframe.Label",
            background=self.COLORS["surface"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "Field.TLabel",
            background=self.COLORS["soft"],
            foreground=self.COLORS["muted"],
            font=("Segoe UI", 9),
        )
        style.configure("FieldCard.TFrame", background=self.COLORS["soft"])
        style.configure("ProfileHero.TFrame", background=self.COLORS["surface"])
        style.configure(
            "ProfileBadge.TLabel",
            background=self.COLORS["primary"],
            foreground="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
            padding=(12, 8),
        )
        style.configure(
            "ProfileHeroTitle.TLabel",
            background=self.COLORS["surface"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 17, "bold"),
        )
        style.configure(
            "ProfileHeroSubtitle.TLabel",
            background=self.COLORS["surface"],
            foreground=self.COLORS["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "WaterGoal.TLabel",
            background=self.COLORS["surface"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 12, "bold"),
        )
        style.configure(
            "WaterNote.TLabel",
            background=self.COLORS["surface"],
            foreground=self.COLORS["muted"],
            font=("Segoe UI", 9),
        )
        style.configure("SummaryCard.TFrame", background=self.COLORS["soft"])
        style.configure(
            "SummaryMetric.TLabel",
            background=self.COLORS["soft"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 15, "bold"),
        )
        style.configure(
            "SummaryCaption.TLabel",
            background=self.COLORS["soft"],
            foreground=self.COLORS["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "Water.Horizontal.TProgressbar",
            troughcolor=self.COLORS["soft"],
            background=self.COLORS["primary"],
            bordercolor=self.COLORS["border"],
            lightcolor=self.COLORS["primary"],
            darkcolor=self.COLORS["primary"],
        )
        style.configure("GroceryList.TFrame", background=self.COLORS["surface"])
        style.configure(
            "GroceryCheck.TCheckbutton",
            background=self.COLORS["surface"],
            foreground=self.COLORS["text"],
            padding=(8, 6),
        )
        style.configure(
            "Primary.TButton",
            background=self.COLORS["primary"],
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 9),
            borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", self.COLORS["primary_hover"])],
            foreground=[("active", "#FFFFFF")],
        )
        style.configure(
            "Secondary.TButton",
            background=self.COLORS["soft"],
            foreground=self.COLORS["primary"],
            bordercolor=self.COLORS["border"],
            padding=(10, 8),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", self.COLORS["border"])],
            foreground=[("active", self.COLORS["primary_hover"])],
        )
        style.configure(
            "TNotebook",
            background=self.COLORS["surface"],
            borderwidth=0,
        )
        style.configure(
            "TNotebook.Tab",
            background=self.COLORS["soft"],
            foreground=self.COLORS["muted"],
            padding=(14, 8),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", self.COLORS["surface"])],
            foreground=[("selected", self.COLORS["primary"])],
        )
        style.configure(
            "Status.TLabel",
            background=self.COLORS["background"],
            foreground=self.COLORS["muted"],
            font=("Segoe UI", 9),
        )

    def _build_ui(self):
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        header = ttk.Frame(self.root, style="Header.TFrame", padding=(24, 17))
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(
            header,
            text="FitPlan AI",
            style="HeaderTitle.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            header,
            text="A practical 7-day food and workout plan, tailored to your routine.",
            style="HeaderSubtitle.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        content_view = ttk.Frame(self.root, style="App.TFrame")
        content_view.grid(row=1, column=0, sticky="nsew")
        content_view.columnconfigure(0, weight=1)
        content_view.rowconfigure(0, weight=1)
        self.content_canvas = tk.Canvas(
            content_view,
            background=self.COLORS["background"],
            highlightthickness=0,
            borderwidth=0,
        )
        self.content_canvas.grid(row=0, column=0, sticky="nsew")
        content_scrollbar = ttk.Scrollbar(
            content_view,
            orient="vertical",
            command=self.content_canvas.yview,
        )
        content_scrollbar.grid(row=0, column=1, sticky="ns")
        self.content_canvas.configure(yscrollcommand=content_scrollbar.set)
        self.main_content = ttk.Frame(
            self.content_canvas,
            style="App.TFrame",
            padding=(22, 18, 22, 24),
        )
        self.content_window = self.content_canvas.create_window(
            (0, 0), window=self.main_content, anchor="nw"
        )
        self.main_content.bind("<Configure>", self._update_scroll_region)
        self.content_canvas.bind("<Configure>", self._resize_content)
        self._scroll_animation_id = None
        self._scroll_target_y = 0
        self.content_canvas.bind_all("<MouseWheel>", self._scroll_content)

        self.main_content.columnconfigure(0, weight=1)
        self.main_content.rowconfigure(4, weight=1)
        self._build_profile_hero(self.main_content)
        self._build_profile_fields(self.main_content)
        self._build_water_tracker(self.main_content)
        self._build_actions(self.main_content)
        self._build_plan_outputs(self.main_content)
        self.output_panel.grid_remove()

        self.status_var = tk.StringVar(value="Ready - your data stays on this device.")
        status = ttk.Label(
            self.root,
            textvariable=self.status_var,
            style="Status.TLabel",
            anchor="w",
            padding=(20, 7),
        )
        status.grid(row=2, column=0, sticky="ew")

    def _build_profile_hero(self, parent):
        hero = ttk.Frame(parent, style="ProfileHero.TFrame", padding=(20, 16))
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        hero.columnconfigure(1, weight=1)
        initials = "".join(
            part[0] for part in self.user_name.split()[:2]
        ).upper() or "FP"
        ttk.Label(
            hero,
            text=initials,
            style="ProfileBadge.TLabel",
        ).grid(row=0, column=0, rowspan=2, sticky="ns", padx=(0, 15))
        ttk.Label(
            hero,
            text=f"Welcome back, {self.user_name}",
            style="ProfileHeroTitle.TLabel",
        ).grid(row=0, column=1, sticky="sw")
        ttk.Label(
            hero,
            text=f"@{self.username}  |  Your personal wellness space",
            style="ProfileHeroSubtitle.TLabel",
        ).grid(row=1, column=1, sticky="nw", pady=(3, 0))

    def _build_profile_fields(self, parent):
        input_panel = ttk.LabelFrame(
            parent,
            text="Your Profile & Preferences",
            style="Panel.TLabelframe",
            padding=14,
        )
        input_panel.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        input_panel.columnconfigure(0, weight=1)
        input_panel.columnconfigure(1, weight=1)

        profile = self.saved_profile or {}
        for attr, default in self.DEFAULTS.items():
            saved_value = profile.get(self.PROFILE_FIELDS[attr], default)
            if attr == "excluded_var" and isinstance(saved_value, list):
                saved_value = ", ".join(saved_value)
            setattr(self, attr, tk.StringVar(value=str(saved_value)))

        self._add_field(input_panel, 0, 0, "Age", "age_var")
        self._add_field(
            input_panel, 0, 1, "Gender", "gender_var", ("female", "male")
        )
        self._add_field(input_panel, 1, 0, "Height (cm)", "height_var")
        self._add_field(input_panel, 1, 1, "Weight (kg)", "weight_var")
        self._add_field(
            input_panel,
            2,
            0,
            "Activity",
            "activity_var",
            ("sedentary", "light", "moderate", "active"),
        )
        self._add_field(
            input_panel,
            2,
            1,
            "Goal",
            "goal_var",
            ("weight_loss", "muscle_gain", "maintenance"),
        )
        self._add_field(
            input_panel, 3, 0, "Budget", "budget_var", ("low", "medium", "high")
        )
        self._add_field(
            input_panel,
            3,
            1,
            "Diet",
            "diet_var",
            ("standard", "vegetarian", "no_meat"),
        )
        self._add_field(
            input_panel,
            4,
            0,
            "Equipment preference",
            "equipment_var",
            ("any", "none", "mat", "dumbbells"),
        )
        self._add_field(
            input_panel, 4, 1, "Cheat-day cap (kcal)", "cheat_var"
        )
        self._add_field(
            input_panel,
            5,
            0,
            "Allergies / dislikes (comma-separated)",
            "excluded_var",
            columnspan=2,
        )

    def _build_water_tracker(self, parent):
        water_panel = ttk.LabelFrame(
            parent,
            text="Today's Water Tracker",
            style="Panel.TLabelframe",
            padding=14,
        )
        water_panel.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        water_panel.columnconfigure(0, weight=1)
        ttk.Label(
            water_panel,
            text="Daily reminder: 2,000 mL (8 glasses x 250 mL)",
            style="WaterGoal.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            water_panel,
            text="A general reminder only; individual hydration needs can vary.",
            style="WaterNote.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 10))
        self.water_progress = ttk.Progressbar(
            water_panel,
            maximum=self.WATER_TARGET_ML,
            style="Water.Horizontal.TProgressbar",
        )
        self.water_progress.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        self.water_progress_var = tk.StringVar()
        ttk.Label(
            water_panel,
            textvariable=self.water_progress_var,
            style="WaterNote.TLabel",
        ).grid(row=3, column=0, sticky="w")

        water_actions = ttk.Frame(water_panel, style="App.TFrame")
        water_actions.grid(row=4, column=0, sticky="w", pady=(10, 0))
        ttk.Button(
            water_actions,
            text="Add 1 glass (+250 mL)",
            style="Primary.TButton",
            command=lambda: self._adjust_water(self.WATER_GLASS_ML),
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            water_actions,
            text="Undo 1 glass",
            style="Secondary.TButton",
            command=lambda: self._adjust_water(-self.WATER_GLASS_ML),
        ).pack(side="left")
        self._refresh_water_tracker()

    def _build_actions(self, parent):
        actions = ttk.Frame(parent, style="App.TFrame")
        actions.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        actions.columnconfigure(0, weight=3)
        actions.columnconfigure(1, weight=1)
        actions.columnconfigure(2, weight=1)
        ttk.Button(
            actions,
            text="Generate 7-Day Plan",
            style="Primary.TButton",
            command=self.generate,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text="Save Profile",
            style="Secondary.TButton",
            command=self.save_profile,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(
            actions,
            text="Clear Fields",
            style="Secondary.TButton",
            command=self.clear,
        ).grid(row=0, column=2, sticky="ew")

    def _update_scroll_region(self, _event=None):
        self.content_canvas.configure(
            scrollregion=self.content_canvas.bbox("all")
        )

    def _resize_content(self, event):
        self.content_canvas.itemconfigure(
            self.content_window, width=event.width
        )

    def _scroll_content(self, event):
        scroll_region = self.content_canvas.bbox("all")
        if scroll_region is None:
            return "break"

        content_height = scroll_region[3] - scroll_region[1]
        max_scroll_y = max(0, content_height - self.content_canvas.winfo_height())
        current_y = (
            self._scroll_target_y
            if self._scroll_animation_id is not None
            else self.content_canvas.yview()[0] * content_height
        )
        self._scroll_target_y = max(
            0, min(max_scroll_y, current_y - event.delta)
        )
        if self._scroll_animation_id is None:
            self._scroll_animation_id = self.root.after(
                10, self._animate_content_scroll
            )
        return "break"

    def _animate_content_scroll(self):
        self._scroll_animation_id = None
        scroll_region = self.content_canvas.bbox("all")
        if scroll_region is None:
            return

        content_height = scroll_region[3] - scroll_region[1]
        if content_height <= 0:
            return
        current_y = self.content_canvas.yview()[0] * content_height
        distance = self._scroll_target_y - current_y
        if abs(distance) <= 1:
            self.content_canvas.yview_moveto(
                self._scroll_target_y / content_height
            )
            return

        step = distance * 0.35
        if abs(step) < 1:
            step = 1 if distance > 0 else -1
        self.content_canvas.yview_moveto((current_y + step) / content_height)
        self._scroll_animation_id = self.root.after(
            10, self._animate_content_scroll
        )

    def _adjust_water(self, delta_ml):
        try:
            amount_ml = self.account_store.adjust_water_intake(
                self.user_id, delta_ml
            )
        except sqlite3.Error as exc:
            self.status_var.set("Unable to update today's water tracker.")
            messagebox.showerror("Local storage error", str(exc), parent=self.root)
            return
        self._update_water_progress(amount_ml)

    def _refresh_water_tracker(self):
        amount_ml = self.account_store.get_water_intake(self.user_id)
        self._update_water_progress(amount_ml)

    def _update_water_progress(self, amount_ml):
        self.water_progress.configure(
            value=min(amount_ml, self.WATER_TARGET_ML)
        )
        glasses, remainder_ml = divmod(amount_ml, self.WATER_GLASS_ML)
        glass_label = "glass" if glasses == 1 else "glasses"
        progress = (
            f"{amount_ml:,} / {self.WATER_TARGET_ML:,} mL"
            f"  |  {glasses} {glass_label}"
        )
        if remainder_ml:
            progress += f" + {remainder_ml} mL"
        if amount_ml >= self.WATER_TARGET_ML:
            progress += "  |  Daily reminder reached"
        self.water_progress_var.set(progress)

    def _build_plan_outputs(self, parent):
        self.output_panel = ttk.LabelFrame(
            parent,
            text="Your Plan Dashboard",
            style="Panel.TLabelframe",
            padding=10,
        )
        self.output_panel.grid(row=4, column=0, sticky="nsew")
        self.output_panel.rowconfigure(0, weight=1)
        self.output_panel.columnconfigure(0, weight=1)

        self.output_notebook = ttk.Notebook(self.output_panel)
        self.output_notebook.grid(row=0, column=0, sticky="nsew")
        self.summary_tab = ttk.Frame(
            self.output_notebook, style="App.TFrame", padding=8
        )
        self.plan_tab = ttk.Frame(
            self.output_notebook, style="App.TFrame", padding=8
        )
        self.grocery_tab = ttk.Frame(
            self.output_notebook, style="App.TFrame", padding=8
        )
        self.profile_tab = ttk.Frame(
            self.output_notebook, style="App.TFrame", padding=8
        )
        self.output_notebook.add(self.summary_tab, text="Summary")
        self.output_notebook.add(self.plan_tab, text="7-Day Plan")
        self.output_notebook.add(self.grocery_tab, text="Grocery Checklist")
        self.output_notebook.add(self.profile_tab, text="Profile & History")

        self.summary_tab.columnconfigure(0, weight=1)
        self.summary_tab.rowconfigure(1, weight=1)
        summary_cards = ttk.Frame(self.summary_tab, style="App.TFrame")
        summary_cards.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        for column in range(4):
            summary_cards.columnconfigure(column, weight=1)
        self.summary_metric_vars = {}
        for column, (key, caption) in enumerate(
            (
                ("calories", "DAILY TARGET"),
                ("bmr_tdee", "BMR / TDEE"),
                ("protein", "PROTEIN"),
                ("goal", "YOUR GOAL"),
            )
        ):
            card = ttk.Frame(
                summary_cards,
                style="SummaryCard.TFrame",
                padding=(12, 10),
            )
            card.grid(
                row=0,
                column=column,
                sticky="ew",
                padx=(0 if column == 0 else 4, 4 if column < 3 else 0),
            )
            metric_var = tk.StringVar(value="--")
            self.summary_metric_vars[key] = metric_var
            ttk.Label(
                card,
                textvariable=metric_var,
                style="SummaryMetric.TLabel",
            ).pack(anchor="w")
            ttk.Label(
                card,
                text=caption,
                style="SummaryCaption.TLabel",
            ).pack(anchor="w", pady=(2, 0))
        summary_text_frame = ttk.Frame(
            self.summary_tab, style="App.TFrame"
        )
        summary_text_frame.grid(row=1, column=0, sticky="nsew")
        self.summary_output = self._add_text_panel(
            summary_text_frame, ("Segoe UI", 10), height=15
        )

        self.plan_tab.columnconfigure(0, weight=1)
        self.plan_tab.rowconfigure(1, weight=1)
        day_navigation = ttk.Frame(self.plan_tab, style="App.TFrame")
        day_navigation.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        day_navigation.columnconfigure(1, weight=1)
        ttk.Button(
            day_navigation,
            text="Previous Day",
            style="Secondary.TButton",
            command=lambda: self._change_selected_day(-1),
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.day_var = tk.StringVar()
        self.day_selector = ttk.Combobox(
            day_navigation,
            textvariable=self.day_var,
            state="readonly",
            width=14,
        )
        self.day_selector.grid(row=0, column=1, sticky="w")
        self.day_selector.bind("<<ComboboxSelected>>", self._show_selected_day)
        ttk.Button(
            day_navigation,
            text="Next Day",
            style="Secondary.TButton",
            command=lambda: self._change_selected_day(1),
        ).grid(row=0, column=2, sticky="e", padx=(8, 0))
        plan_text_frame = ttk.Frame(self.plan_tab, style="App.TFrame")
        plan_text_frame.grid(row=1, column=0, sticky="nsew")
        self.plan_output = self._add_text_panel(
            plan_text_frame, ("Segoe UI", 10), height=18
        )
        ttk.Button(
            self.plan_tab,
            text="Copy Full 7-Day Plan",
            style="Secondary.TButton",
            command=self.copy_plan,
        ).grid(row=2, column=0, sticky="e", pady=(8, 0))
        self.day_sections = []
        self.current_plan_text = ""

        self._build_grocery_tab(self.grocery_tab)
        self._build_profile_tab(self.profile_tab)

    def _build_grocery_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        ttk.Label(
            parent,
            text="Tick items as you collect them.",
            style="Field.TLabel",
        ).grid(row=0, column=0, sticky="w")
        self.grocery_progress_var = tk.StringVar(
            value="Generate a plan to build your checklist."
        )
        ttk.Label(
            parent,
            textvariable=self.grocery_progress_var,
            style="WaterNote.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 6))
        self.grocery_progress = ttk.Progressbar(
            parent,
            maximum=100,
            style="Water.Horizontal.TProgressbar",
        )
        self.grocery_progress.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.grocery_items_frame = ttk.Frame(
            parent, style="GroceryList.TFrame"
        )
        self.grocery_items_frame.grid(row=3, column=0, sticky="ew")
        self.grocery_items_frame.columnconfigure(0, weight=1)
        self.grocery_checks = []
        self.grocery_items = []
        ttk.Button(
            parent,
            text="Copy Grocery List",
            style="Secondary.TButton",
            command=self.copy_grocery_list,
        ).grid(row=4, column=0, sticky="e", pady=(8, 0))

    def _render_grocery_checklist(self, items):
        for child in self.grocery_items_frame.winfo_children():
            child.destroy()
        self.grocery_items = items
        self.grocery_checks = []
        for row, item in enumerate(items):
            checked = tk.BooleanVar(value=False)
            label = (
                f"{item['name']}  |  {item['total_servings']:g} servings"
                f"  |  {item['serving_size']}"
            )
            checkbutton = ttk.Checkbutton(
                self.grocery_items_frame,
                text=label,
                variable=checked,
                style="GroceryCheck.TCheckbutton",
                command=self._update_grocery_progress,
            )
            checkbutton.grid(row=row, column=0, sticky="ew")
            self.grocery_checks.append(checked)
        self._update_grocery_progress()

    def _update_grocery_progress(self):
        total = len(self.grocery_checks)
        checked = sum(variable.get() for variable in self.grocery_checks)
        self.grocery_progress.configure(
            value=(100 * checked / total) if total else 0
        )
        if total:
            self.grocery_progress_var.set(
                f"{checked} of {total} grocery items collected"
            )
        else:
            self.grocery_progress_var.set("No grocery items in this plan.")

    def _show_selected_day(self, _event=None):
        if not self.day_sections:
            return
        selected = self.day_var.get()
        try:
            day_number = int(selected.removeprefix("Day "))
        except ValueError:
            return
        if 1 <= day_number <= len(self.day_sections):
            self._set_text(self.plan_output, self.day_sections[day_number - 1])

    def _change_selected_day(self, offset):
        if not self.day_sections:
            return
        try:
            current_day = int(self.day_var.get().removeprefix("Day "))
        except ValueError:
            current_day = 1
        next_day = min(max(current_day + offset, 1), len(self.day_sections))
        self.day_var.set(f"Day {next_day}")
        self._show_selected_day()

    def _build_profile_tab(self, parent):
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(1, weight=1)

        profile_section = ttk.LabelFrame(
            parent,
            text="Account & Latest Profile",
            style="Panel.TLabelframe",
            padding=8,
        )
        profile_section.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.profile_output = self._add_text_panel(
            profile_section, ("Segoe UI", 10), height=8
        )

        history_section = ttk.LabelFrame(
            parent,
            text="Generated Plan History",
            style="Panel.TLabelframe",
            padding=8,
        )
        history_section.grid(row=1, column=0, sticky="nsew")
        history_section.columnconfigure(0, weight=1)
        history_section.columnconfigure(1, weight=3)
        history_section.rowconfigure(0, weight=1)

        history_list_frame = ttk.Frame(history_section, style="App.TFrame")
        history_list_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        history_list_frame.columnconfigure(0, weight=1)
        history_list_frame.rowconfigure(0, weight=1)
        self.history_listbox = tk.Listbox(
            history_list_frame,
            background=self.COLORS["surface"],
            foreground=self.COLORS["text"],
            selectbackground=self.COLORS["soft"],
            selectforeground=self.COLORS["primary"],
            font=("Segoe UI", 9),
            relief="solid",
            borderwidth=1,
            activestyle="none",
            exportselection=False,
        )
        self.history_listbox.grid(row=0, column=0, sticky="nsew")
        history_scrollbar = ttk.Scrollbar(
            history_list_frame,
            orient="vertical",
            command=self.history_listbox.yview,
        )
        history_scrollbar.grid(row=0, column=1, sticky="ns")
        self.history_listbox.configure(yscrollcommand=history_scrollbar.set)
        self.history_listbox.bind("<<ListboxSelect>>", self._show_history)

        history_detail_frame = ttk.Frame(history_section, style="App.TFrame")
        history_detail_frame.grid(row=0, column=1, sticky="nsew")
        self.history_detail = self._add_text_panel(
            history_detail_frame, ("Segoe UI", 10)
        )
        self._refresh_profile_view(self.saved_profile)
        self._refresh_plan_history()

    def _profile_details(self, profile):
        labels = (
            ("Age", "age"),
            ("Gender", "gender"),
            ("Height (cm)", "height_cm"),
            ("Weight (kg)", "weight_kg"),
            ("Activity", "activity"),
            ("Goal", "goal"),
            ("Budget", "budget"),
            ("Diet", "diet"),
            ("Equipment", "equipment"),
            ("Cheat-day cap (kcal)", "cheat_cap"),
            ("Allergies / dislikes", "excluded_items"),
        )
        lines = []
        for label, key in labels:
            value = profile.get(key)
            if key == "excluded_items":
                value = ", ".join(value) if value else "None"
            elif value is None:
                value = "Not set"
            lines.append(f"{label}: {value}")
        return "\n".join(lines)

    def _refresh_profile_view(self, profile):
        lines = [
            f"Name: {self.user_name}",
            f"Username: {self.username}",
        ]
        if profile:
            lines.extend(["", self._profile_details(profile)])
        else:
            lines.extend(
                [
                    "",
                    "No saved profile yet. Update the fields and choose Save Profile.",
                ]
            )
        self._set_text(self.profile_output, "\n".join(lines))

    def _refresh_plan_history(self):
        records = self.account_store.list_plan_history(self.user_id)
        self.history_records = records
        self.history_listbox.delete(0, tk.END)
        if not records:
            self._set_text(
                self.history_detail,
                "No generated plans are saved to this profile yet.",
            )
            return

        for index, record in enumerate(records):
            number = len(records) - index
            self.history_listbox.insert(
                tk.END, f"Plan {number} - {record['created_at']}"
            )
        self.history_listbox.selection_set(0)
        self._show_history()

    def _show_history(self, _event=None):
        selection = self.history_listbox.curselection()
        if not selection:
            return
        record_summary = self.history_records[selection[0]]
        record = self.account_store.get_plan_history(
            self.user_id, record_summary["plan_id"]
        )
        if record is None:
            self._set_text(self.history_detail, "This saved plan is unavailable.")
            return
        text = "\n\n".join(
            (
                f"Saved: {record['created_at']}",
                "PROFILE\n" + self._profile_details(record["profile"]),
                record["daily_summary"],
                record["grocery_text"],
                record["plan_text"],
            )
        )
        self._set_text(self.history_detail, text)

    def _add_field(
        self,
        parent,
        row,
        column,
        label,
        variable_name,
        choices=None,
        columnspan=1,
    ):
        field = ttk.Frame(parent, style="FieldCard.TFrame", padding=(9, 7))
        field.grid(
            row=row,
            column=column,
            columnspan=columnspan,
            sticky="ew",
            padx=3,
        )
        field.columnconfigure(0, weight=1)
        ttk.Label(field, text=label, style="Field.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 4)
        )
        variable = getattr(self, variable_name)
        if choices:
            control = ttk.Combobox(
                field,
                textvariable=variable,
                values=choices,
                state="readonly",
            )
        else:
            control = ttk.Entry(field, textvariable=variable)
        control.grid(row=1, column=0, sticky="ew")

    def _add_text_panel(self, parent, font, height=24):
        output = scrolledtext.ScrolledText(
            parent,
            wrap=tk.WORD,
            font=font,
            height=height,
            background=self.COLORS["surface"],
            foreground=self.COLORS["text"],
            insertbackground=self.COLORS["text"],
            relief="flat",
            borderwidth=0,
            padx=14,
            pady=12,
            state=tk.DISABLED,
        )
        output.tag_configure(
            "heading",
            font=("Segoe UI", 11, "bold"),
            foreground=self.COLORS["primary"],
            spacing1=10,
            spacing3=4,
        )
        output.tag_configure(
            "wellness",
            background=self.COLORS["soft"],
            foreground=self.COLORS["primary"],
            font=("Segoe UI", 11, "bold"),
            lmargin1=12,
            lmargin2=12,
            rmargin=12,
            spacing1=10,
            spacing3=10,
        )
        output.pack(fill="both", expand=True)
        return output

    @staticmethod
    def _set_text(widget, text, tag=None):
        background = (
            FitPlanApp.COLORS["soft"]
            if tag == "wellness"
            else FitPlanApp.COLORS["surface"]
        )
        widget.configure(background=background)
        widget.configure(state=tk.NORMAL)
        widget.delete("1.0", tk.END)
        for line in text.splitlines(keepends=True):
            start = widget.index("end-1c")
            widget.insert(tk.END, line)
            heading = line.strip()
            if heading in {
                "DAILY SUMMARY",
                "CONSOLIDATED GROCERY LIST",
                "7-DAY DIET & WORKOUT PLAN",
            } or heading.startswith("DAY "):
                widget.tag_add("heading", start, "end-1c")
        if tag and text:
            widget.tag_add(tag, "1.0", "end-1c")
        widget.configure(state=tk.DISABLED)

    def _read_profile(self):
        raw = {
            "age": self.age_var.get(),
            "gender": self.gender_var.get(),
            "height_cm": self.height_var.get(),
            "weight_kg": self.weight_var.get(),
            "activity": self.activity_var.get(),
            "goal": self.goal_var.get(),
            "budget": self.budget_var.get(),
            "diet": self.diet_var.get(),
            "allergies": self.excluded_var.get(),
            "dislikes": "",
            "equipment": self.equipment_var.get(),
            "cheat_cap": self.cheat_var.get(),
        }
        return validate_user_profile(raw)

    def _show_output_panel(self):
        self.output_panel.grid()
        self.root.update_idletasks()
        self._update_scroll_region()

    def save_profile(self):
        try:
            profile = self._read_profile()
            self.account_store.save_profile(self.user_id, profile)
        except ValueError as exc:
            self.status_var.set("Please correct the inputs and try again.")
            messagebox.showerror("Unable to save profile", str(exc), parent=self.root)
            return
        except sqlite3.Error as exc:
            self.status_var.set("Unable to save your profile.")
            messagebox.showerror("Local storage error", str(exc), parent=self.root)
            return

        self.saved_profile = profile
        self._refresh_profile_view(profile)
        self.status_var.set("Your profile has been saved on this device.")

    def generate(self):
        try:
            profile = self._read_profile()
            self.account_store.save_profile(self.user_id, profile)
            self.saved_profile = profile
            self._refresh_profile_view(profile)
            decision = build_fitplan(profile, self.foods_df, self.exercises_df)
            result = render_outputs(decision, output_path="my_fitplan.md")
            if not result["blocked_underweight"]:
                self.account_store.save_plan_history(
                    self.user_id, profile, result
                )
        except (ValueError, OSError) as exc:
            self.status_var.set("Please correct the inputs and try again.")
            messagebox.showerror("Unable to generate plan", str(exc), parent=self.root)
            return
        except sqlite3.Error as exc:
            message = (
                "Local profile or plan-history storage failed. "
                f"The generated file may already have been saved.\n{exc}"
            )
            self.status_var.set("Unable to save profile or plan history.")
            messagebox.showerror("Local storage error", message, parent=self.root)
            return

        self._show_output_panel()
        if result["blocked_underweight"]:
            for metric_var in self.summary_metric_vars.values():
                metric_var.set("--")
            self.day_sections = []
            self.day_selector.configure(values=())
            self.day_var.set("")
            self.current_plan_text = ""
            self._render_grocery_checklist([])
            self._set_text(
                self.summary_output, result["wellness_message"], tag="wellness"
            )
            self._set_text(
                self.plan_output, result["wellness_message"], tag="wellness"
            )
            self.output_notebook.select(self.summary_tab)
            self.status_var.set("Plan not generated - please prioritize your wellbeing.")
            return

        self._refresh_plan_history()
        self.current_plan_text = result["plan_text"]
        self.day_sections = result["daily_plan_texts"]
        day_labels = [
            f"Day {day_number}"
            for day_number in range(1, len(self.day_sections) + 1)
        ]
        self.day_selector.configure(values=day_labels)
        if day_labels:
            self.day_var.set(day_labels[0])
            self._show_selected_day()
        self._set_text(self.summary_output, result["daily_summary"])
        summary_metrics = {
            "calories": f"{decision['daily_kcal']:,} kcal",
            "bmr_tdee": f"{decision['bmr']:g} / {decision['tdee']:g}",
            "protein": f"{decision['macros']['protein_g']} g",
            "goal": profile["goal"].replace("_", " ").title(),
        }
        for key, value in summary_metrics.items():
            self.summary_metric_vars[key].set(value)
        self._render_grocery_checklist(decision["grocery_list"])
        self.output_notebook.select(self.summary_tab)
        self.status_var.set("Your plan is ready and saved to my_fitplan.md.")

    def clear(self):
        for attr, default in self.DEFAULTS.items():
            getattr(self, attr).set(default)
        for widget in (
            self.summary_output,
            self.plan_output,
        ):
            self._set_text(widget, "")
        self.current_plan_text = ""
        self.day_sections = []
        self.day_selector.configure(values=())
        self.day_var.set("")
        self._render_grocery_checklist([])
        self.output_panel.grid_remove()
        self.status_var.set("Ready - your data stays on this device.")

    def copy_plan(self):
        plan = self.current_plan_text
        if not plan.strip():
            messagebox.showinfo(
                "Nothing to copy",
                "Generate a plan before copying it.",
                parent=self.root,
            )
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(plan)
        self.root.update_idletasks()
        self.status_var.set("7-day plan copied to the clipboard.")

    def copy_grocery_list(self):
        if not self.grocery_items:
            messagebox.showinfo(
                "No grocery list",
                "Generate a plan before copying a grocery list.",
                parent=self.root,
            )
            return
        lines = [
            f"- {item['name']} | {item['serving_size']} | "
            f"{item['total_servings']:g} servings"
            for item in self.grocery_items
        ]
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(lines))
        self.root.update_idletasks()
        self.status_var.set("Grocery list copied to the clipboard.")

class LoginScreen:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.colors = FitPlanApp.COLORS
        try:
            self.account_store = AccountStore()
        except (OSError, sqlite3.Error) as exc:
            messagebox.showerror(
                "Local storage unavailable",
                f"FitPlan AI could not open its local account database:\n{exc}",
                parent=self.root,
            )
            self.root.destroy()
            return

        self.mode = "login"
        self.root.title("FitPlan AI - Sign In")
        self.root.geometry("520x720")
        self.root.minsize(460, 650)
        self.root.configure(bg=self.colors["background"])
        self._configure_style()
        self._build_ui()

    def _configure_style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(
            ".",
            font=("Segoe UI", 10),
            background=self.colors["background"],
            foreground=self.colors["text"],
        )
        style.configure("TFrame", background=self.colors["background"])
        style.configure(
            "TLabelframe",
            background=self.colors["surface"],
            bordercolor=self.colors["border"],
            relief="solid",
        )
        style.configure(
            "TLabelframe.Label",
            background=self.colors["surface"],
            foreground=self.colors["primary"],
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "TLabel",
            background=self.colors["background"],
            foreground=self.colors["text"],
        )
        style.configure(
            "TButton",
            background=self.colors["soft"],
            foreground=self.colors["primary"],
            bordercolor=self.colors["border"],
            padding=(10, 8),
        )
        style.map(
            "TButton",
            background=[
                ("active", self.colors["border"]),
                ("pressed", self.colors["border"]),
            ],
            foreground=[("disabled", self.colors["muted"])],
        )
        style.configure(
            "TEntry",
            fieldbackground=self.colors["surface"],
            foreground=self.colors["text"],
            bordercolor=self.colors["border"],
            padding=(7, 6),
        )
        style.configure(
            "TCombobox",
            fieldbackground=self.colors["surface"],
            background=self.colors["surface"],
            foreground=self.colors["text"],
            bordercolor=self.colors["border"],
            padding=(6, 5),
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", self.colors["surface"])],
            selectbackground=[("readonly", self.colors["surface"])],
            selectforeground=[("readonly", self.colors["text"])],
        )
        style.configure(
            "TCheckbutton",
            background=self.colors["surface"],
            foreground=self.colors["text"],
        )
        style.configure(
            "LoginBackground.TFrame",
            background=self.colors["background"],
        )
        style.configure(
            "LoginCard.TFrame",
            background=self.colors["surface"],
        )
        style.configure(
            "LoginAccent.TFrame",
            background=self.colors["primary"],
        )
        style.configure(
            "LoginTitle.TLabel",
            background=self.colors["surface"],
            foreground=self.colors["primary"],
            font=("Segoe UI", 24, "bold"),
        )
        style.configure(
            "LoginSubtitle.TLabel",
            background=self.colors["surface"],
            foreground=self.colors["muted"],
            font=("Segoe UI", 10),
        )
        style.configure(
            "LoginField.TLabel",
            background=self.colors["surface"],
            foreground=self.colors["text"],
            font=("Segoe UI", 9, "bold"),
        )
        style.configure(
            "LoginHint.TLabel",
            background=self.colors["surface"],
            foreground=self.colors["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "LoginStatus.TLabel",
            background=self.colors["surface"],
            foreground="#B42318",
            font=("Segoe UI", 9),
        )
        style.configure(
            "Login.TEntry",
            fieldbackground="#FFFFFF",
            bordercolor=self.colors["border"],
            padding=(8, 8),
        )
        style.configure(
            "Login.TCheckbutton",
            background=self.colors["surface"],
            foreground=self.colors["muted"],
            font=("Segoe UI", 9),
        )
        style.configure(
            "LoginPrimary.TButton",
            background=self.colors["primary"],
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 10),
            borderwidth=0,
        )
        style.map(
            "LoginPrimary.TButton",
            background=[("active", self.colors["primary_hover"])],
            foreground=[("active", "#FFFFFF")],
        )
        style.configure(
            "LoginSecondary.TButton",
            background=self.colors["soft"],
            foreground=self.colors["primary"],
            bordercolor=self.colors["border"],
            font=("Segoe UI", 10),
            padding=(12, 9),
        )
        style.map(
            "LoginSecondary.TButton",
            background=[("active", self.colors["border"])],
            foreground=[("active", self.colors["primary_hover"])],
        )

    def _build_ui(self):
        background = ttk.Frame(
            self.root,
            style="LoginBackground.TFrame",
            padding=20,
        )
        background.pack(fill="both", expand=True)

        card = ttk.Frame(
            background,
            style="LoginCard.TFrame",
            padding=(34, 32),
        )
        card.place(relx=0.5, rely=0.5, anchor="center", relwidth=0.9)
        card.columnconfigure(0, weight=1)

        ttk.Frame(
            card,
            style="LoginAccent.TFrame",
            width=48,
            height=4,
        ).grid(row=0, column=0, sticky="w", pady=(0, 20))
        ttk.Label(
            card,
            text="FitPlan AI",
            style="LoginTitle.TLabel",
        ).grid(row=1, column=0, sticky="w")
        self.subtitle_label = ttk.Label(
            card,
            text="A simple, personal plan for your everyday routine.",
            style="LoginSubtitle.TLabel",
            wraplength=340,
        )
        self.subtitle_label.grid(row=2, column=0, sticky="w", pady=(5, 23))

        self.name_label = ttk.Label(
            card,
            text="Full name",
            style="LoginField.TLabel",
        )
        self.name_label.grid(row=3, column=0, sticky="w", pady=(0, 5))
        self.name_var = tk.StringVar()
        self.name_entry = ttk.Entry(
            card,
            textvariable=self.name_var,
            style="Login.TEntry",
        )
        self.name_entry.grid(row=4, column=0, sticky="ew", pady=(0, 10))

        self.username_label = ttk.Label(
            card,
            text="Username",
            style="LoginField.TLabel",
        )
        self.username_label.grid(row=5, column=0, sticky="w", pady=(0, 5))
        self.username_var = tk.StringVar()
        self.username_entry = ttk.Entry(
            card,
            textvariable=self.username_var,
            style="Login.TEntry",
        )
        self.username_entry.grid(row=6, column=0, sticky="ew", pady=(0, 10))

        ttk.Label(
            card,
            text="Password",
            style="LoginField.TLabel",
        ).grid(row=7, column=0, sticky="w", pady=(0, 5))
        self.password_var = tk.StringVar()
        self.password_entry = ttk.Entry(
            card,
            textvariable=self.password_var,
            show="*",
            style="Login.TEntry",
        )
        self.password_entry.grid(row=8, column=0, sticky="ew")
        self.confirm_label = ttk.Label(
            card,
            text="Confirm password",
            style="LoginField.TLabel",
        )
        self.confirm_label.grid(row=9, column=0, sticky="w", pady=(10, 5))
        self.confirm_password_var = tk.StringVar()
        self.confirm_password_entry = ttk.Entry(
            card,
            textvariable=self.confirm_password_var,
            show="*",
            style="Login.TEntry",
        )
        self.confirm_password_entry.grid(row=10, column=0, sticky="ew")
        self.show_password_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            card,
            text="Show password",
            variable=self.show_password_var,
            command=self._toggle_password,
            style="Login.TCheckbutton",
        ).grid(row=11, column=0, sticky="w", pady=(7, 18))

        self.primary_button = ttk.Button(
            card,
            text="Login",
            style="LoginPrimary.TButton",
            command=self._attempt_login,
        )
        self.primary_button.grid(row=12, column=0, sticky="ew", pady=(0, 9))
        self.mode_button = ttk.Button(
            card,
            text="New user? Create account",
            style="LoginSecondary.TButton",
            command=self._toggle_mode,
        )
        self.mode_button.grid(row=13, column=0, sticky="ew")
        self.status_var = tk.StringVar(value="")
        ttk.Label(
            card,
            textvariable=self.status_var,
            style="LoginStatus.TLabel",
            wraplength=340,
        ).grid(row=14, column=0, sticky="w", pady=(12, 0))

        for entry in (
            self.name_entry,
            self.username_entry,
            self.password_entry,
            self.confirm_password_entry,
        ):
            entry.bind("<Return>", self._on_return)
        self._set_mode("login")
        self.username_entry.focus_set()

    def _toggle_password(self):
        show = "" if self.show_password_var.get() else "*"
        self.password_entry.configure(show=show)
        self.confirm_password_entry.configure(show=show)

    def _set_mode(self, mode):
        self.mode = mode
        is_signup = mode == "signup"
        if is_signup:
            self.name_label.grid()
            self.name_entry.grid()
            self.confirm_label.grid()
            self.confirm_password_entry.grid()
            self.subtitle_label.configure(
                text="Create an account to save your profile and plan history."
            )
            self.primary_button.configure(
                text="Create Account",
                command=self._attempt_signup,
            )
            self.mode_button.configure(text="Already have an account? Login")
        else:
            self.name_label.grid_remove()
            self.name_entry.grid_remove()
            self.confirm_label.grid_remove()
            self.confirm_password_entry.grid_remove()
            self.subtitle_label.configure(
                text="Sign in to access your saved profile and plans."
            )
            self.primary_button.configure(
                text="Login",
                command=self._attempt_login,
            )
            self.mode_button.configure(text="New user? Create account")
        self.status_var.set("")

    def _toggle_mode(self):
        self._set_mode("signup" if self.mode == "login" else "login")
        target = self.name_entry if self.mode == "signup" else self.username_entry
        target.focus_set()

    def _on_return(self, event):
        entries = (
            self.name_entry,
            self.username_entry,
            self.password_entry,
            self.confirm_password_entry,
        )
        if event.widget not in entries:
            return None
        if self.mode == "signup":
            self._attempt_signup()
        else:
            self._attempt_login()
        return "break"

    def _attempt_login(self):
        username = self.username_var.get().strip()
        password = self.password_var.get()
        if not username or not password:
            message = "Enter both your username and password to continue."
            self.status_var.set(message)
            messagebox.showerror("Missing sign-in details", message, parent=self.root)
            return

        try:
            account = self.account_store.authenticate(username, password)
        except sqlite3.Error as exc:
            message = f"Local account storage failed:\n{exc}"
            self.status_var.set("Unable to access your saved account.")
            messagebox.showerror("Local storage error", message, parent=self.root)
            return
        if account is None:
            message = (
                "No account matches those details. Create an account first "
                "or check your username and password."
            )
            self.status_var.set(message)
            messagebox.showerror("Sign-in failed", message, parent=self.root)
            return

        self._open_fitplan(account)

    def _attempt_signup(self):
        display_name = self.name_var.get().strip()
        username = self.username_var.get().strip()
        password = self.password_var.get()
        confirmation = self.confirm_password_var.get()
        if not display_name or not username or not password or not confirmation:
            message = "Enter your name, username, and both password fields."
            self.status_var.set(message)
            messagebox.showerror(
                "Missing account details", message, parent=self.root
            )
            return
        if password != confirmation:
            message = "The passwords do not match."
            self.status_var.set(message)
            messagebox.showerror("Password mismatch", message, parent=self.root)
            return

        try:
            account = self.account_store.create_account(
                username, display_name, password
            )
        except AccountExistsError as exc:
            self.status_var.set(str(exc))
            messagebox.showerror("Username already exists", str(exc), parent=self.root)
            return
        except (ValueError, sqlite3.Error) as exc:
            self.status_var.set("Unable to create your account.")
            messagebox.showerror(
                "Account creation failed", str(exc), parent=self.root
            )
            return

        self._open_fitplan(account)

    def _open_fitplan(self, account):
        for child in self.root.winfo_children():
            child.destroy()
        FitPlanApp(
            self.root,
            account=account,
            account_store=self.account_store,
        )


if __name__ == "__main__":
    root = tk.Tk()
    LoginScreen(root)
    root.mainloop()
