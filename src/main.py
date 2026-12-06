import os
import sys
from pathlib import Path
import tkinter as tk
from playhouse.shortcuts import model_to_dict

# Detecta si corre desde el .exe o desde Python normal
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent

os.environ["BASE_DIR"] = str(BASE_DIR)

# Ensure src/ is on sys.path even when invoked from project root (e.g. `python src/main.py`)
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from database.models import TEMP_DIR
from database.plantManager import PlantManager
from groqConfig.groq_assistant import analyze_plant
from UI.app import App
from UI.monitor import MonitorCarouselWindow
from utilities.cameraManager import CameraDevice


def build_callback(manager: PlantManager, plant, specimen_data: dict, camera_id: int):
    def on_photo(image_path: str):
        try:
            recent_obs = manager.get_observation_history(plant, limit=5)
            recent_history = [
                {
                    "date_time": obs.date_time.isoformat(timespec="minutes")
                    if hasattr(obs.date_time, "isoformat")
                    else str(obs.date_time),
                    "health_state": obs.health_state,
                    "soil_condition": obs.soil_condition,
                    "pests": obs.pests,
                }
                for obs in reversed(recent_obs)
            ]

            plant_data = analyze_plant(
                image_path=image_path,
                specimen_data=specimen_data,
                recent_history=recent_history or None,
            )
            if not plant_data:
                return None

            manager.register_current_observation(
                plant=plant,
                health=plant_data.get("health_state", "Unknown"),
                phase=plant_data.get("maturation_phase", "Unknown"),
                color=plant_data.get("foliage_color", "Unknown"),
                soil=plant_data.get("soil_condition", "Unknown"),
                pests=plant_data.get("pests", "No"),
                tendency=plant_data.get("health_tendency", "Stable"),
            )
            return plant_data
        except Exception as e:
            print(f"[Camera {camera_id}] Analysis error: {e}")
            raise

    return on_photo


def seed_default_plants(manager: PlantManager):
    if len(manager.get_plants()) > 0:
        return

    print("Empty database. Creating default plants...")
    defaults = [
        (
            "Monstera Deliciosa",
            "Indirect light, moderate watering.",
            "Dark green",
            "Vegetative",
            "Office Monstera",
        ),
        (
            "Epipremnum Aureum",
            "Tolerates low light, weekly watering.",
            "Light green with spots",
            "Vegetative",
            "Desk Pothos",
        ),
    ]
    for specimen_name, care, color, maturation, desc in defaults:
        try:
            manager.create_complete_plant(
                specimen_name=specimen_name,
                care_instructions=care,
                color_desc=color,
                maduration_desc=maturation,
                plant_desc=desc,
            )
        except Exception as e:
            print(f"Error creating default plant '{desc}': {e}")


def run_monitoring_session(manager: PlantManager) -> bool:
    """Runs the live monitoring carousel. Returns True if user chose 'Back to Setup'."""
    active_plant_cameras = manager.get_active_plantCameras()
    if not active_plant_cameras:
        print("No active cameras registered.")
        return False

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    devices = []

    for plant_camera in active_plant_cameras:
        plant = plant_camera.plant
        camera_id = plant_camera.camera.index
        specimen_data = model_to_dict(plant.specimen)
        last_obs = manager.get_latest_observation_for_plant(plant)

        interval_seconds = max(5, int(round(plant_camera.observation_interval * 3600)))
        callback = build_callback(manager, plant, specimen_data, camera_id)

        cam = CameraDevice(
            ID=camera_id,
            state="active",
            plant=plant,
            interval_seconds=interval_seconds,
            initial_observation=last_obs,
        )
        cam.activate_job(
            interval=interval_seconds,
            path=str(TEMP_DIR),
            on_photo=callback,
            analyze_on_start=True,
        )
        devices.append(cam)

    print(f"Loading live monitoring dashboard for {len(devices)} camera(s)...")
    monitor_root = tk.Tk()
    carousel = MonitorCarouselWindow(monitor_root, devices, manager)
    monitor_root.mainloop()
    return carousel.return_to_setup


def main():
    print("Verifying database...")
    manager = PlantManager()
    manager.initialize_database()
    seed_default_plants(manager)

    try:
        while True:
            # 1. Configuration & Analytics Dashboard
            setup_root = tk.Tk()
            app = App(setup_root, manager=manager)
            setup_root.mainloop()

            if not app.start_monitoring:
                print("Configuration window closed. Exiting.")
                break

            # 2. Live Monitoring Phase
            print("\nStarting live monitoring session...")
            back_to_setup = run_monitoring_session(manager)
            if not back_to_setup:
                break
    finally:
        manager.close_database()


if __name__ == "__main__":
    main()
