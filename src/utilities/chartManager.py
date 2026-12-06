from collections import Counter
import matplotlib.dates as mdates
from matplotlib.figure import Figure

HEALTH_WEIGHTS = {
    "Dead": 0,
    "Critical": 1,
    "Poor": 2,
    "Fair": 3,
    "Good": 4,
    "Excellent": 5,
}

HEALTH_COLORS = {
    "Excellent": "#10B981",
    "Good": "#22C55E",
    "Fair": "#F59E0B",
    "Poor": "#F97316",
    "Critical": "#EF4444",
    "Dead": "#64748B",
}

INVENTORY_PALETTE = [
    "#10B981",
    "#38BDF8",
    "#A78BFA",
    "#F59E0B",
    "#F472B6",
    "#34D399",
    "#60A5FA",
    "#FB923C",
]


def _palette(dark_mode: bool) -> dict:
    if dark_mode:
        return {
            "fig_bg": "#131C31",
            "ax_bg": "#0F172A",
            "text": "#F1F5F9",
            "muted": "#94A3B8",
            "grid": "#283548",
            "spine": "#283548",
        }
    return {
        "fig_bg": "#FFFFFF",
        "ax_bg": "#F8FAFC",
        "text": "#0F172A",
        "muted": "#475569",
        "grid": "#CBD5E1",
        "spine": "#CBD5E1",
    }


def _create_styled_figure(figsize=(6.2, 3.8), dark_mode=True):
    pal = _palette(dark_mode)
    fig = Figure(figsize=figsize, dpi=100, facecolor=pal["fig_bg"])
    ax = fig.add_subplot(111)
    ax.set_facecolor(pal["ax_bg"])
    for spine in ax.spines.values():
        spine.set_color(pal["spine"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(colors=pal["muted"], labelsize=8.5)
    return fig, ax, pal


def _render_empty_state(fig: Figure, ax, pal: dict, title: str, message: str) -> Figure:
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title(title, color=pal["text"], fontsize=11, fontweight="bold", pad=10)
    ax.text(
        0.5,
        0.5,
        message,
        ha="center",
        va="center",
        color=pal["muted"],
        fontsize=10,
        transform=ax.transAxes,
    )
    fig.tight_layout()
    return fig


class ChartManager:
    # ------------------------------------------------------------------
    # Embedded Figure Builders (OO Matplotlib — no pyplot memory leaks)
    # ------------------------------------------------------------------

    @staticmethod
    def get_health_evolution_figure(history_collection, plant_name, dark_mode=True) -> Figure:
        fig, ax, pal = _create_styled_figure(figsize=(5.4, 3.0), dark_mode=dark_mode)
        history_list = list(history_collection)
        history_list.reverse()

        title = f"Health Evolution — {plant_name}"
        if not history_list:
            return _render_empty_state(
                fig, ax, pal, title, "No observations recorded yet.\nWaiting for AI analysis..."
            )

        dates = [obs.date_time for obs in history_list]
        health_scores = [HEALTH_WEIGHTS.get(obs.health_state, 3) for obs in history_list]
        point_colors = [HEALTH_COLORS.get(obs.health_state, "#38BDF8") for obs in history_list]

        ax.plot(dates, health_scores, linestyle="-", color="#10B981", linewidth=2.2, zorder=2)
        ax.fill_between(dates, health_scores, -0.2, color="#10B981", alpha=0.14, zorder=1)
        ax.scatter(dates, health_scores, c=point_colors, s=46, edgecolors=pal["ax_bg"], linewidths=1.2, zorder=3)

        ax.set_title(title, color=pal["text"], fontsize=10.5, fontweight="bold", pad=10)
        ax.set_ylabel("Health State", color=pal["muted"], fontsize=9)
        ax.set_ylim(-0.3, 5.4)
        ax.set_yticks(list(HEALTH_WEIGHTS.values()))
        ax.set_yticklabels(list(HEALTH_WEIGHTS.keys()), color=pal["muted"], fontsize=8.5)
        ax.grid(True, axis="y", linestyle="--", color=pal["grid"], alpha=0.7)

        if len(dates) == 1:
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
        else:
            span_seconds = (dates[-1] - dates[0]).total_seconds()
            if span_seconds < 86400:
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
            else:
                ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M"))

        fig.autofmt_xdate(rotation=30, ha="right")
        fig.tight_layout()
        return fig

    @staticmethod
    def get_current_health_pie_figure(observations_collection, dark_mode=True) -> Figure:
        fig, ax, pal = _create_styled_figure(figsize=(6.6, 4.2), dark_mode=dark_mode)
        obs_list = list(observations_collection)

        if not obs_list:
            return _render_empty_state(
                fig, ax, pal, "Health State Overview", "No observations available yet."
            )

        health_counts = Counter(obs.health_state for obs in obs_list)
        ordered_labels = [k for k in reversed(HEALTH_WEIGHTS.keys()) if k in health_counts]
        for k in health_counts:
            if k not in ordered_labels:
                ordered_labels.append(k)

        sizes = [health_counts[k] for k in ordered_labels]
        colors = [HEALTH_COLORS.get(k, "#94A3B8") for k in ordered_labels]

        wedges, texts, autotexts = ax.pie(
            sizes,
            labels=ordered_labels,
            autopct="%1.1f%%",
            startangle=140,
            colors=colors,
            pctdistance=0.78,
            wedgeprops={"width": 0.48, "edgecolor": pal["fig_bg"], "linewidth": 2},
            textprops={"color": pal["text"], "fontsize": 9.5},
        )
        for autotext in autotexts:
            autotext.set_color("#0B1120")
            autotext.set_fontweight("bold")
            autotext.set_fontsize(8.5)

        ax.text(
            0,
            0,
            f"{len(obs_list)}\nRecords",
            ha="center",
            va="center",
            color=pal["text"],
            fontsize=11,
            fontweight="bold",
        )
        ax.set_facecolor(pal["fig_bg"])
        ax.set_title("Health State Distribution", color=pal["text"], fontsize=12, fontweight="bold", pad=12)
        fig.tight_layout()
        return fig

    @staticmethod
    def get_soil_vs_health_figure(observations_collection, dark_mode=True) -> Figure:
        fig, ax, pal = _create_styled_figure(figsize=(6.8, 4.2), dark_mode=dark_mode)
        obs_list = list(observations_collection)

        if not obs_list:
            return _render_empty_state(
                fig, ax, pal, "Soil Condition vs. Health State", "No observations available yet."
            )

        data = {}
        health_present = set()
        for obs in obs_list:
            soil = obs.soil_condition or "Unknown"
            health = obs.health_state or "Unknown"
            health_present.add(health)
            data.setdefault(soil, {})
            data[soil][health] = data[soil].get(health, 0) + 1

        soils = sorted(data.keys())
        ordered_health = [k for k in HEALTH_WEIGHTS.keys() if k in health_present]
        for k in sorted(health_present):
            if k not in ordered_health:
                ordered_health.append(k)

        bottoms = [0] * len(soils)
        for health in ordered_health:
            values = [data[soil].get(health, 0) for soil in soils]
            ax.bar(
                soils,
                values,
                label=health,
                bottom=bottoms,
                color=HEALTH_COLORS.get(health, "#94A3B8"),
                width=0.55,
                edgecolor=pal["ax_bg"],
                linewidth=0.8,
            )
            bottoms = [bottoms[i] + values[i] for i in range(len(soils))]

        ax.set_title("Soil Condition vs. Health State", color=pal["text"], fontsize=12, fontweight="bold", pad=12)
        ax.set_xlabel("Soil Condition", color=pal["muted"], fontsize=9.5)
        ax.set_ylabel("Observations", color=pal["muted"], fontsize=9.5)
        ax.grid(True, axis="y", linestyle="--", color=pal["grid"], alpha=0.6)
        ax.tick_params(axis="x", rotation=18)

        legend = ax.legend(
            title="Health State",
            facecolor=pal["fig_bg"],
            edgecolor=pal["spine"],
            labelcolor=pal["text"],
            fontsize=8.5,
            title_fontsize=9,
        )
        legend.get_title().set_color(pal["muted"])
        fig.tight_layout()
        return fig

    @staticmethod
    def get_pests_incidence_figure(observations_collection, dark_mode=True) -> Figure:
        fig, ax, pal = _create_styled_figure(figsize=(6.6, 4.2), dark_mode=dark_mode)
        obs_list = list(observations_collection)

        if not obs_list:
            return _render_empty_state(
                fig, ax, pal, "Pest Incidence", "No observations available yet."
            )

        counts = Counter()
        for obs in obs_list:
            raw = (obs.pests or "No").strip()
            low = raw.lower()
            if low in ("no", "none", "false", "absent", ""):
                counts["No Pests"] += 1
            elif low in ("yes", "true", "detected", "present"):
                counts["Pests Detected"] += 1
            else:
                counts[raw] += 1

        labels = list(counts.keys())
        values = [counts[k] for k in labels]
        colors = [
            "#10B981" if lbl == "No Pests" else "#EF4444" if lbl == "Pests Detected" else "#F59E0B"
            for lbl in labels
        ]

        bars = ax.bar(labels, values, color=colors, width=0.45, edgecolor=pal["ax_bg"], linewidth=1)
        for bar, val in zip(bars, values):
            pct = (val / len(obs_list)) * 100
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max(values) * 0.03,
                f"{val} ({pct:.1f}%)",
                ha="center",
                va="bottom",
                color=pal["text"],
                fontsize=9.5,
                fontweight="bold",
            )

        ax.set_ylim(0, max(values) * 1.22 if values else 1)
        ax.set_title("Pest Detection Incidence", color=pal["text"], fontsize=12, fontweight="bold", pad=12)
        ax.set_ylabel("Observations", color=pal["muted"], fontsize=9.5)
        ax.grid(True, axis="y", linestyle="--", color=pal["grid"], alpha=0.6)
        fig.tight_layout()
        return fig

    @staticmethod
    def get_specimen_inventory_figure(plants_collection, dark_mode=True) -> Figure:
        fig, ax, pal = _create_styled_figure(figsize=(6.6, 4.2), dark_mode=dark_mode)
        plants_list = list(plants_collection)

        if not plants_list:
            return _render_empty_state(
                fig, ax, pal, "Plant Inventory by Specimen", "No plants registered yet."
            )

        specimen_counts = Counter(plant.specimen.specimen_name for plant in plants_list)
        labels = list(specimen_counts.keys())
        sizes = list(specimen_counts.values())
        colors = [INVENTORY_PALETTE[i % len(INVENTORY_PALETTE)] for i in range(len(labels))]

        wedges, texts, autotexts = ax.pie(
            sizes,
            labels=labels,
            autopct="%1.1f%%",
            startangle=90,
            colors=colors,
            pctdistance=0.78,
            wedgeprops={"width": 0.45, "edgecolor": pal["fig_bg"], "linewidth": 2},
            textprops={"color": pal["text"], "fontsize": 9.5},
        )
        for autotext in autotexts:
            autotext.set_color("#0B1120")
            autotext.set_fontweight("bold")
            autotext.set_fontsize(8.5)

        ax.text(
            0,
            0,
            f"{len(plants_list)}\nPlants",
            ha="center",
            va="center",
            color=pal["text"],
            fontsize=11,
            fontweight="bold",
        )
        ax.set_facecolor(pal["fig_bg"])
        ax.set_title("Plant Inventory by Specimen", color=pal["text"], fontsize=12, fontweight="bold", pad=12)
        fig.tight_layout()
        return fig

    # ------------------------------------------------------------------
    # Standalone Interactive Plot Helpers (Backwards Compatible)
    # ------------------------------------------------------------------

    @staticmethod
    def _show_figure(fig: Figure):
        import matplotlib.pyplot as plt

        # Attach Figure to a pyplot manager for standalone scripts like chartMainTest.py
        dummy = plt.figure(figsize=fig.get_size_inches(), facecolor=fig.get_facecolor())
        new_manager = dummy.canvas.manager
        new_manager.canvas.figure = fig
        fig.set_canvas(new_manager.canvas)
        plt.show()
        plt.close(fig)

    @staticmethod
    def plot_health_evolution(history_collection, plant_name):
        fig = ChartManager.get_health_evolution_figure(history_collection, plant_name, dark_mode=False)
        ChartManager._show_figure(fig)

    @staticmethod
    def plot_current_health_pie(observations_collection):
        fig = ChartManager.get_current_health_pie_figure(observations_collection, dark_mode=False)
        ChartManager._show_figure(fig)

    @staticmethod
    def plot_specimen_inventory(plants_collection):
        fig = ChartManager.get_specimen_inventory_figure(plants_collection, dark_mode=False)
        ChartManager._show_figure(fig)

    @staticmethod
    def plot_soil_vs_health(observations_collection):
        fig = ChartManager.get_soil_vs_health_figure(observations_collection, dark_mode=False)
        ChartManager._show_figure(fig)

    @staticmethod
    def plot_pests_incidence(observations_collection):
        fig = ChartManager.get_pests_incidence_figure(observations_collection, dark_mode=False)
        ChartManager._show_figure(fig)
