import datetime
import os
from pathlib import Path
from peewee import (
    BooleanField,
    CharField,
    DateTimeField,
    FloatField,
    ForeignKeyField,
    IntegerField,
    Model,
    SqliteDatabase,
)

_appdata = os.getenv("APPDATA")
if _appdata:
    DB_DIR = Path(_appdata) / "PlantMonitor"
else:
    DB_DIR = Path.home() / ".plantmonitor"

DB_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR = DB_DIR / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

db = SqliteDatabase(
    str(DB_DIR / "plant_monitoring.db"),
    pragmas={
        "journal_mode": "wal",
        "cache_size": -8000,
        "foreign_keys": 1,
        "synchronous": "normal",
        "busy_timeout": 5000,
    },
    timeout=15,
)


class BaseModel(Model):
    class Meta:
        database = db


class Specimen(BaseModel):
    specimen_name = CharField(unique=True)
    care_instructions = CharField()
    common_color_description = CharField()
    maduration_description = CharField()


class Plant(BaseModel):
    plant_description = CharField(unique=True)
    specimen = ForeignKeyField(Specimen, backref="plants")


class Camera(BaseModel):
    STATE_CHOICES = (
        ("active", "Active"),
        ("inactive", "Inactive"),
    )
    index = IntegerField(unique=True)
    state = CharField(choices=STATE_CHOICES)


class PlantCamera(BaseModel):
    plant = ForeignKeyField(Plant, backref="camera_assignments")
    camera = ForeignKeyField(Camera, backref="plant_assignments")
    assignament_date = DateTimeField(default=datetime.datetime.now)
    is_active = BooleanField(default=True)
    observation_interval = FloatField()


class Observation(BaseModel):
    plant_camera = ForeignKeyField(PlantCamera, backref="observations")
    health_state = CharField()
    maduration_phase = CharField()
    foliage_color = CharField()
    soil_condition = CharField()
    pests = CharField()
    health_tendence = CharField()
    date_time = DateTimeField(default=datetime.datetime.now)
