#!/usr/bin/env python3
import ast
import json
import os
import re
import time

import websocket


CLIENT_NAME = os.environ.get("IA_MEMORY_CLIENT", "IA_MEMORY")
WS_SERVER_URL = os.environ.get("WS_SERVER_URL", "ws://127.0.0.1:9000")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMOIRE_FILE = os.environ.get("IA_MEMOIRE_FILE", os.path.join(BASE_DIR, "memoire.md"))
MEMORY_CATEGORIES = ("#TEMPERATURES:", "#CAPTEURS:", "#OBJET DETECTE:", "#PREFERENCE UTILISATEUR:")


def _ensure_memoire_file():
    if os.path.exists(MEMOIRE_FILE):
        return
    parent = os.path.dirname(MEMOIRE_FILE)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(MEMOIRE_FILE, "w", encoding="utf-8") as f:
        for category in MEMORY_CATEGORIES:
            f.write(f"{category}\n\n")


def _read_memoire():
    _ensure_memoire_file()
    with open(MEMOIRE_FILE, "r", encoding="utf-8") as f:
        content = f.read()
    parsed = {category: [] for category in MEMORY_CATEGORIES}
    for category in MEMORY_CATEGORIES:
        start = content.find(category)
        if start == -1:
            continue
        start += len(category)
        end = len(content)
        for other in MEMORY_CATEGORIES:
            if other == category:
                continue
            idx = content.find(other, start)
            if idx != -1 and idx < end:
                end = idx
        block = content[start:end].strip()
        parsed[category] = [line.strip() for line in block.splitlines() if line.strip()]
    return parsed


def _write_memoire(memoire_data):
    with open(MEMOIRE_FILE, "w", encoding="utf-8") as f:
        for category in MEMORY_CATEGORIES:
            f.write(f"{category}\n")
            for item in memoire_data.get(category, []):
                f.write(f"{item}\n")
            f.write("\n")


def _parse_jsonish(value):
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        s = value.strip()
        if not s:
            return value
        try:
            return json.loads(s)
        except Exception:
            try:
                parsed = ast.literal_eval(s)
                if isinstance(parsed, (dict, list)):
                    return parsed
            except Exception:
                pass
    return value


def _normalize_sensor_id(sensor_id):
    if sensor_id is None:
        return None
    sid = str(sensor_id).strip().upper()
    return sid if sid else None


def _resolve_sensor(payload_data):
    sensor_id = _normalize_sensor_id(payload_data.get("sensor_id") or payload_data.get("sensorId"))
    value = _parse_jsonish(payload_data.get("value"))
    if sensor_id is None and isinstance(value, dict):
        sensor_id = _normalize_sensor_id(
            value.get("sensor_id") or value.get("sensorId") or value.get("SENSOR_ID") or value.get("sensor")
        )
        if sensor_id is None and isinstance(value.get("value"), dict):
            nested = value.get("value")
            sensor_id = _normalize_sensor_id(
                nested.get("sensor_id") or nested.get("sensorId") or nested.get("SENSOR_ID")
            )
    return sensor_id, value


def _sensor_category(sensor_id):
    sid = str(sensor_id or "").upper()
    if "TEMP" in sid:
        return "#TEMPERATURES:"
    return "#CAPTEURS:"


def _sensor_key(sensor_id):
    sid = str(sensor_id or "UNKNOWN").strip().upper()
    if "TEMP" in sid:
        return "TEMPERATURE"
    if "BUTTON" in sid:
        return "BUTTON"
    return sid


def _extract_sensor_payload(value):
    if isinstance(value, dict):
        nested = value.get("value")
        if isinstance(nested, dict):
            return nested
    return value


def _yes_no(raw):
    if isinstance(raw, bool):
        return "oui" if raw else "non"
    if isinstance(raw, (int, float)):
        return "oui" if raw != 0 else "non"
    text = str(raw or "").strip().lower()
    return "oui" if text in ("1", "true", "on", "yes", "oui", "pressed", "click", "clicked", "down") else "non"


def _format_sensor_line(sensor_id, value):
    key = _sensor_key(sensor_id)
    sid = key.lower()
    payload = _extract_sensor_payload(value)

    if sid == "button":
        clicked = None
        if isinstance(payload, dict):
            for key in ("clicked", "pressed", "click", "state", "status", "value"):
                if key in payload:
                    clicked = payload.get(key)
                    break
        else:
            clicked = payload
        return f"button : clique: {_yes_no(clicked)}"

    if "temp" in sid:
        temp_val = payload
        if isinstance(payload, dict):
            for key in ("temperature", "temp", "value"):
                if key in payload:
                    temp_val = payload.get(key)
                    break
        temp_txt = str(temp_val).strip()
        if temp_txt and not re.search(r"[cC°]", temp_txt):
            temp_txt = f"{temp_txt}°C"
        return f"temperature : valeur: {temp_txt}"

    if isinstance(payload, dict):
        compact = ", ".join(f"{k}: {v}" for k, v in payload.items())
        return f"{sid} : {compact}" if compact else f"{sid} : valeur: inconnu"
    return f"{sid} : valeur: {payload}"


def _upsert_sensor_memory(emitter, receiver, sensor_id, value):
    sid = _sensor_key(sensor_id)
    entry = _format_sensor_line(sid, value)
    memoire_data = _read_memoire()
    category = _sensor_category(sensor_id)
    memoire_data.setdefault(category, [])

    # Remplace l'ancienne valeur du même sensor_id, sinon ajoute une nouvelle ligne.
    replaced = False
    updated_rows = []
    for row in memoire_data[category]:
        try:
            parsed_row = json.loads(row)
        except Exception:
            parsed_row = None
        row_sid = None
        if isinstance(parsed_row, dict):
            row_sid = _sensor_key(parsed_row.get("sensor_id"))
        else:
            txt = str(row).strip()
            if ":" in txt:
                row_sid = txt.split(":", 1)[0].strip().upper()
        if row_sid == sid:
            if not replaced:
                updated_rows.append(entry)
                replaced = True
            continue
        updated_rows.append(row)
    if not replaced:
        updated_rows.append(entry)
    memoire_data[category] = updated_rows

    _write_memoire(memoire_data)
    print(f"[memoire][{category}] {'update' if replaced else 'insert'} {entry}")


def _declaration_message():
    return json.dumps(
        {
            "message_type": "DECLARATION",
            "data": {"emitter": CLIENT_NAME, "receiver": "", "value": ""},
        }
    )


def _sys_message(value):
    return json.dumps(
        {
            "message_type": "SYS_MESSAGE",
            "data": {"emitter": CLIENT_NAME, "receiver": "", "value": value},
        }
    )


def on_open(ws):
    print(f"[open] connecté à {WS_SERVER_URL} comme {CLIENT_NAME}")
    ws.send(_declaration_message())


def on_message(ws, raw):
    try:
        msg = json.loads(raw)
    except Exception:
        print(f"[warn] message non json: {raw}")
        return

    message_type = msg.get("message_type")
    data = msg.get("data", {}) or {}

    if message_type == "SYS_MESSAGE" and data.get("value") == "ping":
        ws.send(_sys_message("pong"))
        return

    if message_type in ("RECEPTION_TEXT", "RECEPTION_IMAGE", "RECEPTION_AUDIO", "RECEPTION_VIDEO", "RECEPTION_SENSOR"):
        ws.send(_sys_message("MESSAGE OK"))

    sensor_id, value = _resolve_sensor(data)
    if message_type in ("RECEPTION_SENSOR", "ENVOI_SENSOR") or sensor_id is not None:
        _upsert_sensor_memory(
            emitter=str(data.get("emitter") or ""),
            receiver=str(data.get("receiver") or ""),
            sensor_id=sensor_id,
            value=value,
        )


def on_error(ws, error):
    print(f"[error] {error}")


def on_close(ws, status_code, close_msg):
    print(f"[close] code={status_code} msg={close_msg}")


def main():
    while True:
        ws = websocket.WebSocketApp(
            WS_SERVER_URL,
            on_open=on_open,
            on_message=on_message,
            on_error=on_error,
            on_close=on_close,
        )
        ws.run_forever()
        time.sleep(2)


if __name__ == "__main__":
    main()
