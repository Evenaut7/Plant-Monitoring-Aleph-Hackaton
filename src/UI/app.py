import math
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from database.models import Plant, Specimen
from database.plantManager import PlantManager
from groqConfig.groq_assistant import is_groq_configured
from UI.theme import (
    ACCENT,
    ACCENT_SOFT,
    ACCENT_TEXT,
    BG_DARK,
    BG_ELEVATED,
    BG_INPUT,
    BG_SURFACE,
    BORDER,
    DANGER,
    FONT_FAMILY,
    INFO,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    apply_theme,
    create_card,
    format_interval,
)
from utilities.cameraManager import detect_available_cameras
from utilities.chartManager import ChartManager


class App:
    def __init__(self, root: tk.Tk, manager: PlantManager | None = None):
        self.root = root
        self.root.title("PlantMonitor AI — Configuration & Analytics")
        self.root.geometry("1120x740")
        self.root.minsize(940, 640)

        apply_theme(self.root)

        self.manager = manager if manager is not None else PlantManager()
        self.manager.initialize_database()

        self.start_monitoring = False
        self._is_closing = False
        self._scanning_cameras = False

        self.detected_cameras: list[int] = []
        self.selected_camera_index: int | None = None
        self._active_chart_type = "health"
        self._analytics_loaded = False
        self.current_stats_canvas = None
        self._plant_id_by_name: dict[str, int] = {}

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._build_ui()
        self._refresh_data()
        self._detect_cameras_async()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Top Header Bar
        header = tk.Frame(self.root, bg=BG_SURFACE, padx=20, pady=14)
        header.pack(fill=tk.X)

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)

        brand_frame = tk.Frame(header, bg=BG_SURFACE)
        brand_frame.pack(side=tk.LEFT)

        tk.Label(
            brand_frame,
            text="PlantMonitor AI",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 16, "bold"),
        ).pack(anchor="w")
        tk.Label(
            brand_frame,
            text="Biotech Vision & Real-Time Plant Health Monitoring",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9),
        ).pack(anchor="w")

        # Right side of header: CTA + KPI pills
        right_header = tk.Frame(header, bg=BG_SURFACE)
        right_header.pack(side=tk.RIGHT)

        self.btn_start_monitoring = ttk.Button(
            right_header,
            text="▶  Start Live Monitoring",
            style="Primary.TButton",
            command=self._on_start_monitoring,
        )
        self.btn_start_monitoring.pack(side=tk.RIGHT, padx=(16, 0))

        self.kpi_frame = tk.Frame(right_header, bg=BG_SURFACE)
        self.kpi_frame.pack(side=tk.RIGHT)

        self.kpi_plants = self._create_kpi_pill(self.kpi_frame, "Plants", "0", INFO)
        self.kpi_active_cams = self._create_kpi_pill(self.kpi_frame, "Active Cams", "0", ACCENT)

        groq_ready = is_groq_configured()
        self.kpi_groq = self._create_kpi_pill(
            self.kpi_frame,
            "Groq AI",
            "Ready" if groq_ready else "No Key",
            ACCENT if groq_ready else WARNING,
        )

        # Main Notebook
        body = tk.Frame(self.root, bg=BG_DARK, padx=18, pady=12)
        body.pack(fill=tk.BOTH, expand=True)

        self.notebook = ttk.Notebook(body)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self.tab_cameras = tk.Frame(self.notebook, bg=BG_DARK, padx=4, pady=12)
        self.tab_plants = tk.Frame(self.notebook, bg=BG_DARK, padx=4, pady=12)
        self.tab_specimens = tk.Frame(self.notebook, bg=BG_DARK, padx=4, pady=12)
        self.tab_stats = tk.Frame(self.notebook, bg=BG_DARK, padx=4, pady=12)

        self.notebook.add(self.tab_cameras, text="  Cameras & Assignments  ")
        self.notebook.add(self.tab_plants, text="  Plants  ")
        self.notebook.add(self.tab_specimens, text="  Specimens  ")
        self.notebook.add(self.tab_stats, text="  Global Analytics  ")

        self._build_cameras_tab()
        self._build_plants_tab()
        self._build_specimens_tab()
        self._build_stats_tab()

        # Bottom Status Bar
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)
        status_bar = tk.Frame(self.root, bg=BG_SURFACE, padx=20, pady=7)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_var = tk.StringVar(value="Ready. Configure cameras and click 'Start Live Monitoring'.")
        self.status_label = tk.Label(
            status_bar,
            textvariable=self.status_var,
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9),
            anchor="w",
        )
        self.status_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

    def _create_kpi_pill(self, parent, label_text: str, value_text: str, accent_color: str) -> tk.Label:
        pill = tk.Frame(parent, bg=BG_ELEVATED, padx=12, pady=6)
        pill.pack(side=tk.LEFT, padx=5)

        tk.Label(
            pill,
            text=label_text.upper(),
            bg=BG_ELEVATED,
            fg=TEXT_MUTED,
            font=(FONT_FAMILY, 7, "bold"),
        ).pack(anchor="w")

        val_lbl = tk.Label(
            pill,
            text=value_text,
            bg=BG_ELEVATED,
            fg=accent_color,
            font=(FONT_FAMILY, 11, "bold"),
        )
        val_lbl.pack(anchor="w")
        return val_lbl

    def _set_status(self, message: str, color: str = TEXT_SECONDARY):
        if not self._is_closing:
            self.status_var.set(message)
            self.status_label.config(fg=color)

    # ------------------------------------------------------------------
    # Tab 1: Cameras & Assignments
    # ------------------------------------------------------------------

    def _build_cameras_tab(self):
        top_row = tk.Frame(self.tab_cameras, bg=BG_DARK)
        top_row.pack(fill=tk.BOTH, expand=True, pady=(0, 12))
        top_row.columnconfigure(0, weight=1)
        top_row.columnconfigure(1, weight=1)
        top_row.rowconfigure(0, weight=1)

        # Left Card: Detected Hardware Cameras
        cam_outer, cam_card = create_card(top_row)
        cam_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        cam_hdr = tk.Frame(cam_card, bg=BG_SURFACE)
        cam_hdr.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            cam_hdr,
            text="Detected Hardware Cameras",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(side=tk.LEFT)

        self.btn_scan_cams = ttk.Button(
            cam_hdr,
            text="↻ Scan Cameras",
            command=self._detect_cameras_async,
        )
        self.btn_scan_cams.pack(side=tk.RIGHT)

        cam_tree_frame = tk.Frame(cam_card, bg=BG_SURFACE)
        cam_tree_frame.pack(fill=tk.BOTH, expand=True)

        self.camera_tree = ttk.Treeview(
            cam_tree_frame,
            columns=("index", "device", "assignment"),
            show="headings",
            selectmode="browse",
            height=6,
        )
        self.camera_tree.heading("index", text="Index")
        self.camera_tree.heading("device", text="Device")
        self.camera_tree.heading("assignment", text="Current Assignment")
        self.camera_tree.column("index", width=70, anchor="center")
        self.camera_tree.column("device", width=130)
        self.camera_tree.column("assignment", width=180)
        self.camera_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.camera_tree.bind("<<TreeviewSelect>>", self._on_camera_select)

        cam_scroll = ttk.Scrollbar(cam_tree_frame, orient=tk.VERTICAL, command=self.camera_tree.yview)
        cam_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.camera_tree.configure(yscrollcommand=cam_scroll.set)

        # Right Card: Assign Camera Form
        assign_outer, assign_card = create_card(top_row)
        assign_outer.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(
            assign_card,
            text="Assign Camera to Plant",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(anchor="w", pady=(0, 12))

        tk.Label(
            assign_card,
            text="Selected Camera",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(anchor="w")

        self.selected_cam_var = tk.StringVar(value="Select a camera from the list on the left")
        tk.Label(
            assign_card,
            textvariable=self.selected_cam_var,
            bg=BG_INPUT,
            fg=ACCENT_TEXT,
            font=(FONT_FAMILY, 10, "bold"),
            anchor="w",
            padx=10,
            pady=7,
        ).pack(fill=tk.X, pady=(4, 12))

        tk.Label(
            assign_card,
            text="Target Plant",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(anchor="w")
        self.plant_var = tk.StringVar()
        self.plant_dropdown = ttk.Combobox(assign_card, textvariable=self.plant_var, state="readonly")
        self.plant_dropdown.pack(fill=tk.X, pady=(4, 12))

        tk.Label(
            assign_card,
            text="AI Analysis Interval (minimum 5 seconds)",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(anchor="w")

        interval_row = tk.Frame(assign_card, bg=BG_SURFACE)
        interval_row.pack(fill=tk.X, pady=(4, 16))

        self.interval_entry = ttk.Entry(interval_row, width=14)
        self.interval_entry.insert(0, "30")
        self.interval_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8))

        self.interval_unit_var = tk.StringVar(value="Seconds")
        self.interval_unit_dropdown = ttk.Combobox(
            interval_row,
            textvariable=self.interval_unit_var,
            values=["Seconds", "Minutes", "Hours"],
            state="readonly",
            width=12,
        )
        self.interval_unit_dropdown.pack(side=tk.RIGHT)

        ttk.Button(
            assign_card,
            text="✓  Assign Camera to Plant",
            style="Primary.TButton",
            command=self._assign_camera,
        ).pack(fill=tk.X)

        # Bottom Card: Active Assignments Table
        active_outer, active_card = create_card(self.tab_cameras)
        active_outer.pack(fill=tk.BOTH, expand=True)

        active_hdr = tk.Frame(active_card, bg=BG_SURFACE)
        active_hdr.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            active_hdr,
            text="Active Monitoring Assignments",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Button(
            active_hdr,
            text="Unassign Selected",
            style="Danger.TButton",
            command=self._unassign_selected_assignment,
        ).pack(side=tk.RIGHT)

        assign_tree_frame = tk.Frame(active_card, bg=BG_SURFACE)
        assign_tree_frame.pack(fill=tk.BOTH, expand=True)

        self.assignments_tree = ttk.Treeview(
            assign_tree_frame,
            columns=("camera", "plant", "specimen", "interval", "assigned"),
            show="headings",
            selectmode="browse",
            height=5,
        )
        self.assignments_tree.heading("camera", text="Camera")
        self.assignments_tree.heading("plant", text="Plant")
        self.assignments_tree.heading("specimen", text="Specimen")
        self.assignments_tree.heading("interval", text="Interval")
        self.assignments_tree.heading("assigned", text="Assigned At")

        self.assignments_tree.column("camera", width=95, anchor="center")
        self.assignments_tree.column("plant", width=220)
        self.assignments_tree.column("specimen", width=180)
        self.assignments_tree.column("interval", width=100, anchor="center")
        self.assignments_tree.column("assigned", width=155, anchor="center")
        self.assignments_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        assign_scroll = ttk.Scrollbar(
            assign_tree_frame, orient=tk.VERTICAL, command=self.assignments_tree.yview
        )
        assign_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.assignments_tree.configure(yscrollcommand=assign_scroll.set)

    # ------------------------------------------------------------------
    # Tab 2: Plants
    # ------------------------------------------------------------------

    def _build_plants_tab(self):
        self.tab_plants.columnconfigure(0, weight=3)
        self.tab_plants.columnconfigure(1, weight=2)
        self.tab_plants.rowconfigure(0, weight=1)

        # Left Card: Registered Plants Table
        list_outer, list_card = create_card(self.tab_plants)
        list_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        hdr = tk.Frame(list_card, bg=BG_SURFACE)
        hdr.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            hdr,
            text="Registered Plants",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(side=tk.LEFT)

        btn_row = tk.Frame(hdr, bg=BG_SURFACE)
        btn_row.pack(side=tk.RIGHT)
        ttk.Button(btn_row, text="Unassign Cam", command=self._unassign_selected_plant).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(
            btn_row, text="Delete Plant", style="Danger.TButton", command=self._delete_selected_plant
        ).pack(side=tk.LEFT)

        tree_frame = tk.Frame(list_card, bg=BG_SURFACE)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.plants_tree = ttk.Treeview(
            tree_frame,
            columns=("id", "name", "specimen", "status", "camera", "health"),
            show="headings",
            selectmode="browse",
        )
        self.plants_tree.heading("id", text="ID")
        self.plants_tree.heading("name", text="Plant Name")
        self.plants_tree.heading("specimen", text="Specimen")
        self.plants_tree.heading("status", text="Status")
        self.plants_tree.heading("camera", text="Camera")
        self.plants_tree.heading("health", text="Latest Health")

        self.plants_tree.column("id", width=45, anchor="center")
        self.plants_tree.column("name", width=165)
        self.plants_tree.column("specimen", width=150)
        self.plants_tree.column("status", width=80, anchor="center")
        self.plants_tree.column("camera", width=80, anchor="center")
        self.plants_tree.column("health", width=105, anchor="center")

        self.plants_tree.tag_configure("active", foreground=ACCENT_TEXT)
        self.plants_tree.tag_configure("inactive", foreground=TEXT_SECONDARY)

        self.plants_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.plants_tree.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.plants_tree.configure(yscrollcommand=scroll.set)

        # Right Card: Create New Plant Form
        form_outer, form_card = create_card(self.tab_plants)
        form_outer.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(
            form_card,
            text="Register New Plant",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        tk.Label(
            form_card,
            text="Add an individual plant instance linked to a botanical specimen.",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9),
            wraplength=300,
            justify="left",
        ).pack(anchor="w", pady=(0, 16))

        tk.Label(
            form_card,
            text="Plant Name / Location Description",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(anchor="w")
        self.entry_plant_desc = ttk.Entry(form_card)
        self.entry_plant_desc.pack(fill=tk.X, pady=(4, 14))

        tk.Label(
            form_card,
            text="Botanical Specimen",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(anchor="w")
        self.specimen_var = tk.StringVar()
        self.specimen_dropdown = ttk.Combobox(
            form_card, textvariable=self.specimen_var, state="readonly"
        )
        self.specimen_dropdown.pack(fill=tk.X, pady=(4, 20))

        ttk.Button(
            form_card,
            text="+  Create Plant",
            style="Primary.TButton",
            command=self._create_plant,
        ).pack(fill=tk.X)

    # ------------------------------------------------------------------
    # Tab 3: Specimens
    # ------------------------------------------------------------------

    def _build_specimens_tab(self):
        self.tab_specimens.columnconfigure(0, weight=3)
        self.tab_specimens.columnconfigure(1, weight=2)
        self.tab_specimens.rowconfigure(0, weight=1)

        # Left Card: Specimens Table
        list_outer, list_card = create_card(self.tab_specimens)
        list_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        hdr = tk.Frame(list_card, bg=BG_SURFACE)
        hdr.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            hdr,
            text="Botanical Specimens Catalog",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Button(
            hdr,
            text="Delete Specimen",
            style="Danger.TButton",
            command=self._delete_selected_specimen,
        ).pack(side=tk.RIGHT)

        tree_frame = tk.Frame(list_card, bg=BG_SURFACE)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.specimens_tree = ttk.Treeview(
            tree_frame,
            columns=("name", "color", "maturation", "care"),
            show="headings",
            selectmode="browse",
        )
        self.specimens_tree.heading("name", text="Specimen Name")
        self.specimens_tree.heading("color", text="Typical Color")
        self.specimens_tree.heading("maturation", text="Maturation")
        self.specimens_tree.heading("care", text="Care Instructions")

        self.specimens_tree.column("name", width=155)
        self.specimens_tree.column("color", width=115)
        self.specimens_tree.column("maturation", width=105)
        self.specimens_tree.column("care", width=210)
        self.specimens_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.specimens_tree.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.specimens_tree.configure(yscrollcommand=scroll.set)

        # Right Card: Create Specimen Form
        form_outer, form_card = create_card(self.tab_specimens)
        form_outer.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        tk.Label(
            form_card,
            text="Create Specimen Profile",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        tk.Label(
            form_card,
            text="Specimen metadata improves Groq vision accuracy during plant diagnostics.",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9),
            wraplength=300,
            justify="left",
        ).pack(anchor="w", pady=(0, 14))

        fields_specimen = [
            ("Specimen Name (e.g. Monstera Deliciosa)", "entry_specimen"),
            ("Care Instructions", "entry_care"),
            ("Common Foliage Color", "entry_color"),
            ("Typical Maturation Stage", "entry_maduration"),
        ]
        for label_text, attr in fields_specimen:
            tk.Label(
                form_card,
                text=label_text,
                bg=BG_SURFACE,
                fg=TEXT_SECONDARY,
                font=(FONT_FAMILY, 9, "bold"),
            ).pack(anchor="w")
            entry = ttk.Entry(form_card)
            entry.pack(fill=tk.X, pady=(4, 12))
            setattr(self, attr, entry)

        ttk.Button(
            form_card,
            text="+  Create Specimen",
            style="Primary.TButton",
            command=self._create_specimen,
        ).pack(fill=tk.X, pady=(6, 0))

    # ------------------------------------------------------------------
    # Tab 4: Global Analytics
    # ------------------------------------------------------------------

    def _build_stats_tab(self):
        card_outer, card = create_card(self.tab_stats)
        card_outer.pack(fill=tk.BOTH, expand=True)

        toolbar = tk.Frame(card, bg=BG_SURFACE)
        toolbar.pack(fill=tk.X, pady=(0, 12))

        self._chart_buttons = {}
        chart_defs = [
            ("health", "General Health"),
            ("soil", "Soil vs Health"),
            ("pests", "Pest Incidence"),
            ("inventory", "Specimen Inventory"),
        ]
        for key, label in chart_defs:
            btn = ttk.Button(
                toolbar,
                text=label,
                command=lambda k=key: self._show_chart(k),
            )
            btn.pack(side=tk.LEFT, padx=(0, 6))
            self._chart_buttons[key] = btn

        scope_frame = tk.Frame(toolbar, bg=BG_SURFACE)
        scope_frame.pack(side=tk.RIGHT)

        self.stats_scope_var = tk.StringVar(value="latest")
        ttk.Radiobutton(
            scope_frame,
            text="Latest per Plant",
            value="latest",
            variable=self.stats_scope_var,
            style="Card.TRadiobutton",
            command=lambda: self._show_chart(self._active_chart_type),
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Radiobutton(
            scope_frame,
            text="All History",
            value="all",
            variable=self.stats_scope_var,
            style="Card.TRadiobutton",
            command=lambda: self._show_chart(self._active_chart_type),
        ).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Button(
            scope_frame,
            text="↻ Refresh",
            command=lambda: self._show_chart(self._active_chart_type),
        ).pack(side=tk.LEFT)

        self.chart_display_frame = tk.Frame(card, bg=BG_SURFACE)
        self.chart_display_frame.pack(fill=tk.BOTH, expand=True)

    def _on_tab_changed(self, _event):
        selected_tab = self.notebook.select()
        if selected_tab == str(self.tab_stats) and not self._analytics_loaded:
            self._analytics_loaded = True
            self._show_chart(self._active_chart_type)

    def _show_chart(self, chart_type: str):
        self._active_chart_type = chart_type
        for key, btn in self._chart_buttons.items():
            btn.configure(style="ActiveTab.TButton" if key == chart_type else "TButton")

        if self.current_stats_canvas is not None:
            self.current_stats_canvas.get_tk_widget().destroy()
            self.current_stats_canvas = None

        if self.stats_scope_var.get() == "latest":
            observations = self.manager.get_latest_observations_all_plants()
        else:
            observations = self.manager.get_all_observations()

        fig = None
        if chart_type == "health":
            fig = ChartManager.get_current_health_pie_figure(observations, dark_mode=True)
        elif chart_type == "soil":
            fig = ChartManager.get_soil_vs_health_figure(observations, dark_mode=True)
        elif chart_type == "pests":
            fig = ChartManager.get_pests_incidence_figure(observations, dark_mode=True)
        elif chart_type == "inventory":
            all_plants = self.manager.get_plants()
            fig = ChartManager.get_specimen_inventory_figure(all_plants, dark_mode=True)

        if fig is not None:
            self.current_stats_canvas = FigureCanvasTkAgg(fig, master=self.chart_display_frame)
            self.current_stats_canvas.draw()
            self.current_stats_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------
    # Camera Detection (Asynchronous — Zero UI Freeze)
    # ------------------------------------------------------------------

    def _detect_cameras_async(self):
        if self._scanning_cameras:
            return
        self._scanning_cameras = True
        self.selected_camera_index = None
        self.selected_cam_var.set("Scanning hardware cameras...")
        self.btn_scan_cams.configure(state="disabled")
        self._set_status("Scanning connected camera hardware...", INFO)

        for item in self.camera_tree.get_children():
            self.camera_tree.delete(item)
        self.camera_tree.insert("", tk.END, values=("...", "Scanning...", "Please wait"))

        def worker():
            found = detect_available_cameras(max_index=6)
            if not self._is_closing:
                try:
                    self.root.after(0, lambda: self._on_cameras_detected(found))
                except tk.TclError:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _on_cameras_detected(self, found: list[int]):
        self._scanning_cameras = False
        if self._is_closing:
            return

        self.btn_scan_cams.configure(state="normal")
        self.detected_cameras = found
        self._populate_camera_tree()

        if found:
            self.selected_cam_var.set("Select a camera from the list on the left")
            self._set_status(f"Found {len(found)} camera(s): {', '.join(f'#{i}' for i in found)}.", ACCENT_TEXT)
        else:
            self.selected_cam_var.set("No hardware cameras detected")
            self._set_status("No cameras detected. Connect a USB camera and click Scan Cameras.", WARNING)

    def _populate_camera_tree(self):
        for item in self.camera_tree.get_children():
            self.camera_tree.delete(item)

        if not self.detected_cameras:
            self.camera_tree.insert("", tk.END, iid="empty", values=("-", "No cameras found", "-"))
            return

        active_by_cam = {
            pc.camera.index: pc.plant.plant_description
            for pc in self.manager.get_active_plantCameras()
        }
        for idx in self.detected_cameras:
            assigned_to = active_by_cam.get(idx, "Unassigned")
            self.camera_tree.insert(
                "",
                tk.END,
                iid=f"cam_{idx}",
                values=(f"#{idx}", f"Camera Index {idx}", assigned_to),
            )

    def _on_camera_select(self, _event):
        selection = self.camera_tree.selection()
        if not selection:
            return
        iid = selection[0]
        if not iid.startswith("cam_"):
            self.selected_camera_index = None
            return
        cam_idx = int(iid.split("_", 1)[1])
        self.selected_camera_index = cam_idx
        self.selected_cam_var.set(f"Camera Index #{cam_idx}")

    # ------------------------------------------------------------------
    # Actions & Validations
    # ------------------------------------------------------------------

    def _assign_camera(self):
        if self.selected_camera_index is None:
            messagebox.showwarning("Select Camera", "Please select a detected camera from the list first.")
            return

        plant_desc = self.plant_var.get().strip()
        if not plant_desc:
            messagebox.showwarning("Select Plant", "Please select a plant to assign.")
            return

        try:
            raw_interval = float(self.interval_entry.get().strip())
        except ValueError:
            messagebox.showerror("Invalid Interval", "Interval must be a valid positive number.")
            return

        if not math.isfinite(raw_interval) or raw_interval <= 0:
            messagebox.showerror("Invalid Interval", "Interval must be greater than zero.")
            return

        unit = self.interval_unit_var.get()
        if unit == "Seconds":
            if raw_interval < 5:
                messagebox.showwarning("Minimum Interval", "Minimum analysis interval is 5 seconds.")
                return
            interval_hours = raw_interval / 3600.0
        elif unit == "Minutes":
            interval_hours = raw_interval / 60.0
        else:
            interval_hours = raw_interval

        plant_id = self._plant_id_by_name.get(plant_desc)
        plant = self.manager.get_plant(plant_id) if plant_id else self.manager.get_plant_by_description(plant_desc)
        if not plant:
            messagebox.showerror("Error", f"Could not find plant '{plant_desc}'.")
            return

        camera = self.manager.register_camera(index=self.selected_camera_index, state="active")
        self.manager.assign_camera_to_plant(plant=plant, camera=camera, interval_hours=interval_hours)

        friendly_interval = format_interval(interval_hours)
        self._set_status(
            f"✓ Camera #{self.selected_camera_index} assigned to '{plant_desc}' (every {friendly_interval}).",
            ACCENT_TEXT,
        )
        self.selected_camera_index = None
        self.selected_cam_var.set("Select a camera from the list on the left")
        self._refresh_data()

    def _unassign_selected_assignment(self):
        selection = self.assignments_tree.selection()
        if not selection:
            messagebox.showinfo("Unassign", "Select an active assignment row first.")
            return
        pc_id = int(selection[0])
        self.manager.unassign_camera_by_id(pc_id)
        self._set_status("✓ Camera assignment deactivated.", ACCENT_TEXT)
        self._refresh_data()

    def _unassign_selected_plant(self):
        selection = self.plants_tree.selection()
        if not selection:
            messagebox.showinfo("Unassign", "Select a plant first.")
            return
        plant_id = int(selection[0])
        plant = self.manager.get_plant(plant_id)
        if plant:
            updated = self.manager.unassign_camera_from_plant(plant)
            if updated:
                self._set_status(f"✓ Unassigned camera from '{plant.plant_description}'.", ACCENT_TEXT)
            else:
                self._set_status(f"Plant '{plant.plant_description}' has no active camera.", WARNING)
            self._refresh_data()

    def _delete_selected_plant(self):
        selection = self.plants_tree.selection()
        if not selection:
            messagebox.showinfo("Delete Plant", "Select a plant to delete.")
            return
        plant_id = int(selection[0])
        plant = self.manager.get_plant(plant_id)
        if not plant:
            return
        confirm = messagebox.askyesno(
            "Confirm Deletion",
            f"Delete plant '{plant.plant_description}' and all its observation history?",
        )
        if confirm:
            self.manager.delete_plant(plant)
            self._set_status(f"✓ Deleted plant '{plant.plant_description}'.", WARNING)
            self._refresh_data()

    def _create_plant(self):
        desc = self.entry_plant_desc.get().strip()
        specimen_name = self.specimen_var.get().strip()
        if not desc or not specimen_name:
            messagebox.showwarning("Missing Fields", "Both plant name and specimen are required.")
            return
        try:
            specimen = Specimen.get(Specimen.specimen_name == specimen_name)
            Plant.create(plant_description=desc, specimen=specimen)
            self.entry_plant_desc.delete(0, tk.END)
            self._set_status(f"✓ Plant '{desc}' registered successfully.", ACCENT_TEXT)
            self._refresh_data()
        except Exception as e:
            messagebox.showerror("Error Creating Plant", str(e))

    def _create_specimen(self):
        fields = {
            "specimen": self.entry_specimen.get().strip(),
            "care": self.entry_care.get().strip(),
            "color": self.entry_color.get().strip(),
            "maduration": self.entry_maduration.get().strip(),
        }
        if not all(fields.values()):
            messagebox.showwarning("Missing Fields", "All specimen fields are required.")
            return
        _, created = Specimen.get_or_create(
            specimen_name=fields["specimen"],
            defaults={
                "care_instructions": fields["care"],
                "common_color_description": fields["color"],
                "maduration_description": fields["maduration"],
            },
        )
        if created:
            for attr in ("entry_specimen", "entry_care", "entry_color", "entry_maduration"):
                getattr(self, attr).delete(0, tk.END)
            self._set_status(f"✓ Specimen '{fields['specimen']}' created.", ACCENT_TEXT)
        else:
            self._set_status(f"Specimen '{fields['specimen']}' already exists.", WARNING)
        self._refresh_data()

    def _delete_selected_specimen(self):
        selection = self.specimens_tree.selection()
        if not selection:
            messagebox.showinfo("Delete Specimen", "Select a specimen to delete.")
            return
        specimen_id = int(selection[0])
        specimen = self.manager.get_specimen(specimen_id)
        if not specimen:
            return
        confirm = messagebox.askyesno(
            "Confirm Deletion",
            f"Delete specimen '{specimen.specimen_name}' and all plants linked to it?",
        )
        if confirm:
            self.manager.delete_specimen(specimen)
            self._set_status(f"✓ Deleted specimen '{specimen.specimen_name}'.", WARNING)
            self._refresh_data()

    # ------------------------------------------------------------------
    # Data Refresh (Fast — Does NOT Re-Probe Hardware Cameras)
    # ------------------------------------------------------------------

    def _refresh_data(self):
        plants = self.manager.get_plants()
        specimens = self.manager.get_specimens()
        active_assignments = self.manager.get_active_plantCameras()
        latest_obs_list = self.manager.get_latest_observations_all_plants()

        active_by_plant_id = {pc.plant_id: pc for pc in active_assignments}
        latest_health_by_plant_id = {obs.plant_camera.plant_id: obs.health_state for obs in latest_obs_list}

        # Update Header KPIs
        self.kpi_plants.config(text=str(len(plants)))
        self.kpi_active_cams.config(
            text=str(len(active_assignments)),
            fg=ACCENT if active_assignments else WARNING,
        )

        # Update Plants Tree & Dropdown
        for item in self.plants_tree.get_children():
            self.plants_tree.delete(item)

        self._plant_id_by_name.clear()
        plant_names = []
        for plant in plants:
            pc = active_by_plant_id.get(plant.id)
            status_text = "● Active" if pc else "○ Idle"
            cam_text = f"Cam #{pc.camera.index}" if pc else "—"
            health_text = latest_health_by_plant_id.get(plant.id, "No data")
            tag = "active" if pc else "inactive"

            self.plants_tree.insert(
                "",
                tk.END,
                iid=str(plant.id),
                values=(
                    plant.id,
                    plant.plant_description,
                    plant.specimen.specimen_name,
                    status_text,
                    cam_text,
                    health_text,
                ),
                tags=(tag,),
            )
            plant_names.append(plant.plant_description)
            self._plant_id_by_name[plant.plant_description] = plant.id

        self.plant_dropdown["values"] = plant_names
        if plant_names and self.plant_var.get() not in plant_names:
            self.plant_var.set(plant_names[0])

        # Update Active Assignments Tree
        for item in self.assignments_tree.get_children():
            self.assignments_tree.delete(item)

        for pc in active_assignments:
            assigned_str = (
                pc.assignament_date.strftime("%Y-%m-%d %H:%M")
                if hasattr(pc.assignament_date, "strftime")
                else str(pc.assignament_date)
            )
            self.assignments_tree.insert(
                "",
                tk.END,
                iid=str(pc.id),
                values=(
                    f"Cam #{pc.camera.index}",
                    pc.plant.plant_description,
                    pc.plant.specimen.specimen_name,
                    format_interval(pc.observation_interval),
                    assigned_str,
                ),
            )

        # Update Specimens Tree & Dropdown
        for item in self.specimens_tree.get_children():
            self.specimens_tree.delete(item)

        specimen_names = []
        for spec in specimens:
            self.specimens_tree.insert(
                "",
                tk.END,
                iid=str(spec.id),
                values=(
                    spec.specimen_name,
                    spec.common_color_description,
                    spec.maduration_description,
                    spec.care_instructions,
                ),
            )
            specimen_names.append(spec.specimen_name)

        self.specimen_dropdown["values"] = specimen_names
        if specimen_names and self.specimen_var.get() not in specimen_names:
            self.specimen_var.set(specimen_names[0])

        # Keep camera tree assignment column in sync (without rescanning hardware)
        if not self._scanning_cameras:
            self._populate_camera_tree()

        if self._analytics_loaded:
            self._show_chart(self._active_chart_type)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def _on_start_monitoring(self):
        active = self.manager.get_active_plantCameras()
        if not active:
            messagebox.showwarning(
                "No Active Cameras",
                "Assign at least one camera to a plant in the 'Cameras & Assignments' tab before starting monitoring.",
            )
            return

        if not is_groq_configured():
            proceed = messagebox.askyesno(
                "Groq API Key Missing",
                "GROQ_API_KEY was not found in .env.\n\n"
                "Live camera feeds will work, but AI plant analysis will fail until you set GROQ_API_KEY.\n\n"
                "Continue anyway?",
            )
            if not proceed:
                return

        self.start_monitoring = True
        self._is_closing = True
        self.root.destroy()

    def _on_close(self):
        self.start_monitoring = False
        self._is_closing = True
        self.root.destroy()
