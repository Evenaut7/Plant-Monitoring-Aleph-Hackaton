import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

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
    HEALTH_COLORS,
    INFO,
    TENDENCY_META,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    WARNING,
    apply_theme,
    create_card,
    format_interval,
)
from utilities.chartManager import ChartManager


class MonitorCarouselWindow:
    def __init__(self, root: tk.Tk, devices: list, db_manager):
        self.root = root
        self.devices = devices
        self.db_manager = db_manager
        self.current_index = 0
        self.return_to_setup = False

        self._after_id = None
        self._is_closing = False
        self._last_frame_id = None
        self._last_analysis_version = None
        self._last_rendered_device_idx = None
        self.current_canvas = None
        self.tk_image = None

        self.root.title("PlantMonitor AI — Live Monitoring Dashboard")
        self.root.geometry("1260x780")
        self.root.minsize(1020, 660)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        apply_theme(self.root)
        self._build_ui()
        self._bind_shortcuts()
        self._sync_ui_for_device(force_chart=True)
        self.update_video_feed()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Top Header Bar
        header = tk.Frame(self.root, bg=BG_SURFACE, padx=20, pady=12)
        header.pack(fill=tk.X)
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)

        left_hdr = tk.Frame(header, bg=BG_SURFACE)
        left_hdr.pack(side=tk.LEFT)

        self.plant_title_label = tk.Label(
            left_hdr,
            text="Plant Name",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 15, "bold"),
        )
        self.plant_title_label.pack(anchor="w")

        self.plant_subtitle_label = tk.Label(
            left_hdr,
            text="Specimen • Camera #0",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9),
        )
        self.plant_subtitle_label.pack(anchor="w")

        right_hdr = tk.Frame(header, bg=BG_SURFACE)
        right_hdr.pack(side=tk.RIGHT)

        self.btn_back = ttk.Button(
            right_hdr,
            text="← Back to Setup",
            command=self._on_back_to_setup,
        )
        self.btn_back.pack(side=tk.RIGHT, padx=(8, 0))

        self.btn_analyze_now = ttk.Button(
            right_hdr,
            text="⚡ Analyze Now",
            style="Primary.TButton",
            command=self._on_analyze_now,
        )
        self.btn_analyze_now.pack(side=tk.RIGHT, padx=(12, 0))

        self.live_badge = tk.Label(
            right_hdr,
            text="● LIVE",
            bg=ACCENT_SOFT,
            fg=ACCENT_TEXT,
            font=(FONT_FAMILY, 9, "bold"),
            padx=12,
            pady=6,
        )
        self.live_badge.pack(side=tk.RIGHT, padx=(0, 4))

        # Main Split Workspace
        main_area = tk.Frame(self.root, bg=BG_DARK, padx=16, pady=14)
        main_area.pack(fill=tk.BOTH, expand=True)
        main_area.columnconfigure(0, weight=3, uniform="cols")
        main_area.columnconfigure(1, weight=2, uniform="cols")
        main_area.rowconfigure(0, weight=1)

        # Left Column: Live Video Feed Card
        video_outer, video_card = create_card(main_area, pad_x=10, pad_y=10)
        video_outer.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.video_container = tk.Frame(video_card, bg=BG_INPUT)
        self.video_container.pack(fill=tk.BOTH, expand=True)

        self.video_label = tk.Label(
            self.video_container,
            text="Connecting to camera feed...",
            bg=BG_INPUT,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 12),
            anchor="center",
        )
        self.video_label.pack(fill=tk.BOTH, expand=True)

        # Right Column: Telemetry + Chart
        right_col = tk.Frame(main_area, bg=BG_DARK)
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_col.columnconfigure(0, weight=1)
        right_col.rowconfigure(0, weight=0)
        right_col.rowconfigure(1, weight=0)
        right_col.rowconfigure(2, weight=1)

        # 1. Health Hero Card
        hero_outer, hero_card = create_card(right_col, pad_x=14, pad_y=12)
        hero_outer.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        hero_top = tk.Frame(hero_card, bg=BG_SURFACE)
        hero_top.pack(fill=tk.X)

        tk.Label(
            hero_top,
            text="CURRENT HEALTH",
            bg=BG_SURFACE,
            fg=TEXT_MUTED,
            font=(FONT_FAMILY, 8, "bold"),
        ).pack(side=tk.LEFT)

        self.last_updated_label = tk.Label(
            hero_top,
            text="Waiting for analysis...",
            bg=BG_SURFACE,
            fg=TEXT_MUTED,
            font=(FONT_FAMILY, 8),
        )
        self.last_updated_label.pack(side=tk.RIGHT)

        hero_body = tk.Frame(hero_card, bg=BG_SURFACE)
        hero_body.pack(fill=tk.X, pady=(6, 0))

        self.health_value_label = tk.Label(
            hero_body,
            text="Pending",
            bg=BG_SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 20, "bold"),
        )
        self.health_value_label.pack(side=tk.LEFT)

        self.tendency_badge = tk.Label(
            hero_body,
            text="→ Stable",
            bg=BG_ELEVATED,
            fg=INFO,
            font=(FONT_FAMILY, 9, "bold"),
            padx=10,
            pady=4,
        )
        self.tendency_badge.pack(side=tk.RIGHT, pady=4)

        self.error_banner = tk.Label(
            hero_card,
            text="",
            bg="#3B151D",
            fg="#FCA5A5",
            font=(FONT_FAMILY, 8),
            anchor="w",
            padx=8,
            pady=4,
            wraplength=420,
            justify="left",
        )

        # 2. Telemetry Metric Grid (2 rows x 3 cols)
        metrics_outer, metrics_card = create_card(right_col, pad_x=10, pad_y=10)
        metrics_outer.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        self._metric_labels: dict[str, tk.Label] = {}
        metric_specs = [
            ("maturation_phase", "MATURATION"),
            ("foliage_color", "FOLIAGE COLOR"),
            ("soil_condition", "SOIL"),
            ("pests", "PESTS"),
            ("health_tendency", "TENDENCY"),
            ("interval", "INTERVAL"),
        ]
        for idx, (key, title) in enumerate(metric_specs):
            r, c = divmod(idx, 3)
            metrics_card.columnconfigure(c, weight=1, uniform="metrics")

            cell = tk.Frame(metrics_card, bg=BG_ELEVATED, padx=10, pady=8)
            cell.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)

            tk.Label(
                cell,
                text=title,
                bg=BG_ELEVATED,
                fg=TEXT_MUTED,
                font=(FONT_FAMILY, 7, "bold"),
            ).pack(anchor="w")

            val_lbl = tk.Label(
                cell,
                text="—",
                bg=BG_ELEVATED,
                fg=TEXT_PRIMARY,
                font=(FONT_FAMILY, 10, "bold"),
                anchor="w",
            )
            val_lbl.pack(anchor="w", pady=(2, 0))
            self._metric_labels[key] = val_lbl

        # 3. Health Evolution Chart Card
        chart_outer, chart_card = create_card(right_col, pad_x=8, pad_y=8)
        chart_outer.grid(row=2, column=0, sticky="nsew")

        self.chart_frame = tk.Frame(chart_card, bg=BG_SURFACE)
        self.chart_frame.pack(fill=tk.BOTH, expand=True)

        # Bottom Carousel Controls Bar
        tk.Frame(self.root, bg=BORDER, height=1).pack(fill=tk.X)
        controls = tk.Frame(self.root, bg=BG_SURFACE, padx=20, pady=10)
        controls.pack(fill=tk.X, side=tk.BOTTOM)

        nav_state = "normal" if len(self.devices) > 1 else "disabled"

        self.btn_prev = ttk.Button(
            controls,
            text="◀  Previous Camera",
            command=self.prev_camera,
            state=nav_state,
        )
        self.btn_prev.pack(side=tk.LEFT)

        self.btn_next = ttk.Button(
            controls,
            text="Next Camera  ▶",
            command=self.next_camera,
            state=nav_state,
        )
        self.btn_next.pack(side=tk.RIGHT)

        center_nav = tk.Frame(controls, bg=BG_SURFACE)
        center_nav.pack(side=tk.TOP)

        self.cam_dots_label = tk.Label(
            center_nav,
            text="",
            bg=BG_SURFACE,
            fg=ACCENT_TEXT,
            font=(FONT_FAMILY, 11),
        )
        self.cam_dots_label.pack()

        self.cam_counter_label = tk.Label(
            center_nav,
            text="",
            bg=BG_SURFACE,
            fg=TEXT_SECONDARY,
            font=(FONT_FAMILY, 9),
        )
        self.cam_counter_label.pack()

    def _bind_shortcuts(self):
        self.root.bind("<Left>", lambda _e: self.prev_camera() if len(self.devices) > 1 else None)
        self.root.bind("<Right>", lambda _e: self.next_camera() if len(self.devices) > 1 else None)
        self.root.bind("<space>", lambda _e: self._on_analyze_now())

    # ------------------------------------------------------------------
    # State Sync & Chart Rendering
    # ------------------------------------------------------------------

    def _sync_ui_for_device(self, force_chart: bool = False):
        cam = self.devices[self.current_index]
        snap = cam.get_state_snapshot()

        # Header & Carousel info
        self.plant_title_label.config(text=cam.plant_name)
        self.plant_subtitle_label.config(
            text=f"Specimen: {cam.specimen_name}   •   Hardware Camera #{cam.ID}"
        )

        dots = "  ".join("●" if i == self.current_index else "○" for i in range(len(self.devices)))
        self.cam_dots_label.config(text=dots)
        self.cam_counter_label.config(
            text=f"Camera {self.current_index + 1} of {len(self.devices)}  •  Arrow keys to switch  •  Space to analyze"
        )

        # Live status badge
        if snap["is_analyzing"]:
            self.live_badge.config(text="● ANALYZING...", bg="#1E3A5F", fg=INFO)
            self.btn_analyze_now.configure(state="disabled")
        elif snap["status"] == "active":
            self.live_badge.config(text="● LIVE", bg=ACCENT_SOFT, fg=ACCENT_TEXT)
            self.btn_analyze_now.configure(state="normal")
        else:
            self.live_badge.config(text="● OFFLINE", bg="#3B151D", fg="#FCA5A5")
            self.btn_analyze_now.configure(state="disabled")

        # Error banner
        if snap["last_error"]:
            self.error_banner.config(text=f"⚠ {snap['last_error']}")
            if not self.error_banner.winfo_ismapped():
                self.error_banner.pack(fill=tk.X, pady=(8, 0))
        else:
            if self.error_banner.winfo_ismapped():
                self.error_banner.pack_forget()

        # Telemetry values
        interval_str = format_interval((cam.interval_seconds or 0) / 3600.0)
        self._metric_labels["interval"].config(text=interval_str, fg=TEXT_PRIMARY)

        analysis = snap["latest_analysis"]
        if analysis:
            health = analysis.get("health_state", "Unknown")
            health_color = HEALTH_COLORS.get(health, TEXT_PRIMARY)
            self.health_value_label.config(text=health, fg=health_color)

            tendency = analysis.get("health_tendency", "Stable")
            tend_text, tend_color = TENDENCY_META.get(tendency, (tendency, INFO))
            self.tendency_badge.config(text=tend_text, fg=tend_color)

            ts = snap["last_analysis_time"]
            if ts and hasattr(ts, "strftime"):
                self.last_updated_label.config(text=f"Updated {ts.strftime('%H:%M:%S')}")
            else:
                self.last_updated_label.config(text="Updated just now")

            self._metric_labels["maturation_phase"].config(
                text=analysis.get("maturation_phase", "—"), fg=TEXT_PRIMARY
            )
            self._metric_labels["foliage_color"].config(
                text=analysis.get("foliage_color", "—"), fg=TEXT_PRIMARY
            )
            self._metric_labels["soil_condition"].config(
                text=analysis.get("soil_condition", "—"), fg=TEXT_PRIMARY
            )

            pests = analysis.get("pests", "—")
            pests_color = DANGER if str(pests).lower() == "yes" else ACCENT_TEXT if str(pests).lower() == "no" else WARNING
            self._metric_labels["pests"].config(text=pests, fg=pests_color)
            self._metric_labels["health_tendency"].config(text=tendency, fg=tend_color)
        else:
            self.health_value_label.config(text="Analyzing..." if snap["is_analyzing"] else "Pending", fg=TEXT_SECONDARY)
            self.tendency_badge.config(text="—", fg=TEXT_MUTED)
            self.last_updated_label.config(text="Waiting for first AI reading...")
            for k in ("maturation_phase", "foliage_color", "soil_condition", "pests", "health_tendency"):
                self._metric_labels[k].config(text="—", fg=TEXT_MUTED)

        # Redraw chart only when needed
        if force_chart or self._last_analysis_version != snap["analysis_version"] or self._last_rendered_device_idx != self.current_index:
            self._last_analysis_version = snap["analysis_version"]
            self._last_rendered_device_idx = self.current_index
            self.update_chart()

    def update_chart(self):
        current_cam = self.devices[self.current_index]
        history = self.db_manager.get_observation_history(current_cam.plant, limit=40)
        fig = ChartManager.get_health_evolution_figure(history, current_cam.plant_name, dark_mode=True)

        if self.current_canvas is not None:
            self.current_canvas.get_tk_widget().destroy()
            self.current_canvas = None

        self.current_canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        self.current_canvas.draw()
        self.current_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    # ------------------------------------------------------------------
    # Video Feed Loop (Zero Redundant Redraws)
    # ------------------------------------------------------------------

    def update_video_feed(self):
        if self._is_closing:
            return

        current_cam = self.devices[self.current_index]
        snap = current_cam.get_state_snapshot()

        if (
            self._last_analysis_version != snap["analysis_version"]
            or self._last_rendered_device_idx != self.current_index
        ):
            self._sync_ui_for_device(force_chart=False)

        # Dynamically fit video to container size
        target_w = max(self.video_container.winfo_width() - 8, 480)
        target_h = max(self.video_container.winfo_height() - 8, 360)

        frame_id, rgb_frame = current_cam.get_display_frame(
            max_width=target_w,
            max_height=target_h,
            last_frame_id=self._last_frame_id,
        )

        if rgb_frame is not None:
            self._last_frame_id = frame_id
            img = Image.fromarray(rgb_frame)
            self.tk_image = ImageTk.PhotoImage(image=img)
            self.video_label.config(image=self.tk_image, text="")
        elif snap["status"] == "offline" and self._last_frame_id is None:
            self.video_label.config(
                image="",
                text=f"Camera #{current_cam.ID} is offline.\nAttempting to reconnect...",
            )

        self._after_id = self.root.after(33, self.update_video_feed)

    # ------------------------------------------------------------------
    # Navigation & Actions
    # ------------------------------------------------------------------

    def _on_analyze_now(self):
        if self._is_closing:
            return
        current_cam = self.devices[self.current_index]
        current_cam.trigger_manual_analysis()

    def next_camera(self):
        if len(self.devices) <= 1:
            return
        self.current_index = (self.current_index + 1) % len(self.devices)
        self._last_frame_id = None
        self.video_label.config(image="", text="Switching camera...")
        self._sync_ui_for_device(force_chart=True)

    def prev_camera(self):
        if len(self.devices) <= 1:
            return
        self.current_index = (self.current_index - 1) % len(self.devices)
        self._last_frame_id = None
        self.video_label.config(image="", text="Switching camera...")
        self._sync_ui_for_device(force_chart=True)

    def _on_back_to_setup(self):
        self.return_to_setup = True
        self._shutdown()

    def on_close(self):
        self.return_to_setup = False
        self._shutdown()

    def _shutdown(self):
        if self._is_closing:
            return
        self._is_closing = True

        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None

        print("\nTurning off cameras and releasing hardware...")
        for cam in self.devices:
            cam.deactivate_job()
        for cam in self.devices:
            cam.release()

        self.root.destroy()
