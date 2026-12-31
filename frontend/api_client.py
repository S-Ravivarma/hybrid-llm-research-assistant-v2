"""All HTTP calls from Streamlit to FastAPI."""
import os

import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


class ApiError(Exception):
    pass


def call(method: str, path: str, timeout: int = 30, **kwargs):
    try:
        response = requests.request(method, API_URL + path, timeout=timeout, **kwargs)
    except requests.RequestException:
        raise ApiError("Cannot reach the backend. Is FastAPI running on " + API_URL + "?")
    if response.ok:
        return response.json()
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError):
        detail = None
    raise ApiError(detail if isinstance(detail, str) else f"Request failed ({response.status_code}).")
