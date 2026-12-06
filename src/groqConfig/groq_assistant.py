import base64
import json
import mimetypes
import os
import re
import sys
import threading
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

# Detecta si corre desde el .exe o desde Python normal
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys._MEIPASS)
    DEFAULT_CONTEXT_PATH = BASE_DIR / "groqConfig" / "groq_context.txt"
    _ENV_CANDIDATES = [
        Path(sys.executable).parent / ".env",
        Path.cwd() / ".env",
        BASE_DIR / ".env",
    ]
else:
    _MODULE_DIR = Path(__file__).resolve().parent
    BASE_DIR = _MODULE_DIR.parent
    DEFAULT_CONTEXT_PATH = _MODULE_DIR / "groq_context.txt"
    _ENV_CANDIDATES = [
        Path.cwd() / ".env",
        BASE_DIR.parent / ".env",
        BASE_DIR / ".env",
        _MODULE_DIR / ".env",
    ]

for _env_path in _ENV_CANDIDATES:
    if _env_path.is_file():
        load_dotenv(dotenv_path=_env_path, override=False)
        break
else:
    load_dotenv(override=False)

VALID_HEALTH_STATES = {"excellent": "Excellent", "good": "Good", "fair": "Fair", "poor": "Poor", "critical": "Critical", "dead": "Dead"}
VALID_TENDENCIES = {"improving": "Improving", "stable": "Stable", "declining": "Declining"}

_client = None
_client_lock = threading.Lock()


def is_groq_configured() -> bool:
    return bool(os.getenv("GROQ_API_KEY", "").strip())


def _get_client() -> Groq:
    global _client
    with _client_lock:
        if _client is None:
            api_key = os.getenv("GROQ_API_KEY", "").strip()
            if not api_key:
                raise ValueError(
                    "GROQ_API_KEY is not set. Add GROQ_API_KEY=<your_key> to a .env file."
                )
            _client = Groq(api_key=api_key)
        return _client


def encode_image(image_path) -> tuple[str, str]:
    path = Path(image_path)
    mime_type, _ = mimetypes.guess_type(str(path))
    if not mime_type or not mime_type.startswith("image/"):
        mime_type = "image/jpeg"
    with open(path, "rb") as image_file:
        encoded = base64.b64encode(image_file.read()).decode("utf-8")
    return encoded, mime_type


@lru_cache(maxsize=4)
def load_context(context_path) -> str:
    with open(context_path, "r", encoding="utf-8") as f:
        return f.read()


def _parse_json_response(response_text: str) -> dict:
    if not response_text:
        return {}

    cleaned = response_text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    # Fallback: extract first JSON object from mixed prose
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

    print(f"Error parsing JSON from Groq. Raw response: {response_text}")
    return {}


def _normalize_result(raw: dict) -> dict:
    if not raw:
        return {}

    health_raw = str(raw.get("health_state", "Fair")).strip()
    health_state = VALID_HEALTH_STATES.get(health_raw.lower(), health_raw or "Fair")

    tendency_raw = str(raw.get("health_tendency", "Stable")).strip()
    tendency = VALID_TENDENCIES.get(tendency_raw.lower(), "Stable")

    pests_raw = str(raw.get("pests", "No")).strip()
    if pests_raw.lower() in ("yes", "true", "detected", "present"):
        pests = "Yes"
    elif pests_raw.lower() in ("no", "none", "false", "absent", ""):
        pests = "No"
    else:
        pests = pests_raw

    return {
        "health_state": health_state,
        "maturation_phase": str(raw.get("maturation_phase", "Unknown")).strip() or "Unknown",
        "foliage_color": str(raw.get("foliage_color", "Unknown")).strip() or "Unknown",
        "soil_condition": str(raw.get("soil_condition", "Unknown")).strip() or "Unknown",
        "pests": pests,
        "health_tendency": tendency,
    }


def analyze_plant(
    image_path,
    specimen_data: dict,
    context_path=DEFAULT_CONTEXT_PATH,
    recent_history: list | None = None,
) -> dict:
    base64_image, mime_type = encode_image(image_path)
    context = load_context(str(context_path))

    payload = {"specimen_info": specimen_data}
    if recent_history:
        payload["recent_observations"] = recent_history

    specimen_info = json.dumps(payload, ensure_ascii=False, default=str)
    client = _get_client()

    chat_completion = client.chat.completions.create(
        messages=[
            {
                "role": "system",
                "content": context,
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": specimen_info,
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{base64_image}",
                        },
                    },
                ],
            },
        ],
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        temperature=0.2,
    )

    response_text = chat_completion.choices[0].message.content if chat_completion.choices else ""
    parsed = _parse_json_response(response_text)
    return _normalize_result(parsed)
