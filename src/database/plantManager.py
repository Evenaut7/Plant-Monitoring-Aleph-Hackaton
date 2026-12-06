import threading
from datetime import datetime, date
from peewee import IntegrityError, fn

from .models import db, Specimen, Plant, Camera, PlantCamera, Observation


class PlantManager:
    _db_lock = threading.RLock()

    def initialize_database(self):
        with self._db_lock:
            db.connect(reuse_if_open=True)
            db.create_tables([Specimen, Plant, Camera, PlantCamera, Observation], safe=True)

    def close_database(self):
        with self._db_lock:
            if not db.is_closed():
                db.close()

    def ensure_connection(self):
        if db.is_closed():
            db.connect(reuse_if_open=True)

    def create_complete_plant(self, specimen_name, care_instructions, color_desc, maduration_desc, plant_desc):
        with self._db_lock:
            self.ensure_connection()
            specimen, created = Specimen.get_or_create(
                specimen_name=specimen_name.strip(),
                defaults={
                    "care_instructions": care_instructions.strip(),
                    "common_color_description": color_desc.strip(),
                    "maduration_description": maduration_desc.strip(),
                },
            )

            if created:
                print(f"New specimen registered: {specimen_name}")
            else:
                print(f"Using existing specimen: {specimen_name}")

            try:
                new_plant = Plant.create(
                    plant_description=plant_desc.strip(),
                    specimen=specimen,
                )
                print(f"Plant successfully created: {plant_desc}")
                return new_plant
            except IntegrityError:
                print(f"ERROR! A plant with the description '{plant_desc}' is already registered.")
                return Plant.get(Plant.plant_description == plant_desc.strip())

    def register_camera(self, state, index):
        with self._db_lock:
            self.ensure_connection()
            camera, created = Camera.get_or_create(
                index=index,
                defaults={"state": state},
            )

            if created:
                print(f"New camera registered with index: {index}")
            else:
                if camera.state != state:
                    camera.state = state
                    camera.save()

            return camera

    def assign_camera_to_plant(self, plant, camera, interval_hours):
        """Assigns a camera to a plant atomically, deactivating previous active assignments
        for both the plant and the camera so a camera is never opened twice."""
        with self._db_lock:
            self.ensure_connection()
            with db.atomic():
                # Deactivate any current assignment on this plant OR using this hardware camera
                PlantCamera.update(is_active=False).where(
                    ((PlantCamera.plant == plant) | (PlantCamera.camera == camera))
                    & (PlantCamera.is_active == True)
                ).execute()

                new_assignment = PlantCamera.create(
                    plant=plant,
                    camera=camera,
                    observation_interval=float(interval_hours),
                    is_active=True,
                )
                return new_assignment

    def unsign_camera_from_plant(self, plant):
        with self._db_lock:
            self.ensure_connection()
            updated_rows = (
                PlantCamera.update(is_active=False)
                .where((PlantCamera.plant == plant) & (PlantCamera.is_active == True))
                .execute()
            )
            if updated_rows > 0:
                print(f"Camera successfully unassigned from plant ID {plant.id}.")
            else:
                print(f"No active camera found for plant ID {plant.id} to unassign.")
            return updated_rows

    def unassign_camera_from_plant(self, plant):
        return self.unsign_camera_from_plant(plant)

    def unassign_camera_by_id(self, plant_camera_id):
        with self._db_lock:
            self.ensure_connection()
            return (
                PlantCamera.update(is_active=False)
                .where(PlantCamera.id == plant_camera_id)
                .execute()
            )

    def register_current_observation(self, plant, health, phase, color, soil, pests, tendency):
        with self._db_lock:
            self.ensure_connection()
            active_assignment = PlantCamera.get_or_none(
                (PlantCamera.plant == plant) & (PlantCamera.is_active == True)
            )

            if not active_assignment:
                print(f"Error: Plant ID {plant.id} does not have an active camera assigned.")
                return None

            return Observation.create(
                plant_camera=active_assignment,
                health_state=health,
                maduration_phase=phase,
                foliage_color=color,
                soil_condition=soil,
                pests=pests,
                health_tendence=tendency,
            )

    def get_observation_history(self, plant, fromDate=None, limit=None):
        with self._db_lock:
            self.ensure_connection()
            query = (
                Observation.select(Observation, PlantCamera)
                .join(PlantCamera)
                .where(PlantCamera.plant == plant.id)
                .order_by(Observation.date_time.desc())
            )
            if fromDate is not None and fromDate != date.min:
                if isinstance(fromDate, date) and not isinstance(fromDate, datetime):
                    fromDate = datetime.combine(fromDate, datetime.min.time())
                query = query.where(Observation.date_time > fromDate)
            if limit:
                query = query.limit(limit)
            return list(query)

    def get_latest_observation_for_plant(self, plant):
        with self._db_lock:
            self.ensure_connection()
            return (
                Observation.select(Observation, PlantCamera)
                .join(PlantCamera)
                .where(PlantCamera.plant == plant.id)
                .order_by(Observation.date_time.desc())
                .first()
            )

    def get_latest_observations(self):
        """Returns the most recent observation for each plant that has an active camera."""
        with self._db_lock:
            self.ensure_connection()
            subquery = (
                Observation.select(fn.MAX(Observation.id))
                .join(PlantCamera)
                .where(PlantCamera.is_active == True)
                .group_by(PlantCamera.plant)
            )

            latest_obs = (
                Observation.select(Observation, PlantCamera, Plant)
                .join(PlantCamera)
                .join(Plant)
                .where(Observation.id.in_(subquery))
            )
            return list(latest_obs)

    def get_latest_observations_all_plants(self):
        """Returns the most recent observation for every plant (active or inactive)."""
        with self._db_lock:
            self.ensure_connection()
            subquery = (
                Observation.select(fn.MAX(Observation.id))
                .join(PlantCamera)
                .group_by(PlantCamera.plant)
            )

            return list(
                Observation.select(Observation, PlantCamera, Plant)
                .join(PlantCamera)
                .join(Plant)
                .where(Observation.id.in_(subquery))
            )

    def get_all_observations(self):
        with self._db_lock:
            self.ensure_connection()
            return list(
                Observation.select(Observation, PlantCamera, Plant)
                .join(PlantCamera)
                .join(Plant)
                .order_by(Observation.date_time.desc())
            )

    def get_plants(self):
        with self._db_lock:
            self.ensure_connection()
            return list(
                Plant.select(Plant, Specimen)
                .join(Specimen)
                .order_by(Plant.plant_description)
            )

    def get_plant(self, idPlant):
        with self._db_lock:
            self.ensure_connection()
            return Plant.get_or_none(Plant.id == idPlant)

    def get_specimen(self, idSpecimen):
        with self._db_lock:
            self.ensure_connection()
            return Specimen.get_or_none(Specimen.id == idSpecimen)

    def get_specimens(self):
        with self._db_lock:
            self.ensure_connection()
            return list(Specimen.select().order_by(Specimen.specimen_name))

    def get_last_plantCamera_for_every_plant(self):
        with self._db_lock:
            self.ensure_connection()
            subquery = (
                PlantCamera.select(fn.MAX(PlantCamera.id))
                .group_by(PlantCamera.plant)
            )

            return list(
                PlantCamera.select(PlantCamera, Plant, Camera)
                .join(Plant)
                .switch(PlantCamera)
                .join(Camera)
                .where(PlantCamera.id.in_(subquery))
            )

    def get_active_plantCameras(self):
        with self._db_lock:
            self.ensure_connection()
            return list(
                PlantCamera.select(PlantCamera, Camera, Plant, Specimen)
                .join(Camera)
                .switch(PlantCamera)
                .join(Plant)
                .join(Specimen)
                .where(PlantCamera.is_active == True)
                .order_by(Camera.index)
            )

    def get_active_Cameras(self):
        with self._db_lock:
            self.ensure_connection()
            return list(
                Camera.select()
                .join(PlantCamera)
                .where(PlantCamera.is_active == True)
            )

    def get_plant_by_camera(self, camera):
        with self._db_lock:
            self.ensure_connection()
            plant_camera = PlantCamera.get_or_none(
                (PlantCamera.camera == camera) & (PlantCamera.is_active == True)
            )
            return plant_camera.plant if plant_camera else None

    def get_camera_by_index(self, index):
        with self._db_lock:
            self.ensure_connection()
            return Camera.get_or_none(Camera.index == index)

    def get_plant_by_description(self, description):
        with self._db_lock:
            self.ensure_connection()
            return Plant.get_or_none(Plant.plant_description == description)

    def delete_plant(self, plant):
        with self._db_lock:
            self.ensure_connection()
            with db.atomic():
                plant.delete_instance(recursive=True)

    def delete_specimen(self, specimen):
        with self._db_lock:
            self.ensure_connection()
            with db.atomic():
                specimen.delete_instance(recursive=True)
