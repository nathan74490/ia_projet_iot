#!/usr/bin/env python3
import os
import json
import sys
import requests
import re

from nl_to_code import execute_code_from

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MEMOIRE_FILE = os.path.join(BASE_DIR, "memoire.md")
MEMORY_CATEGORIES = ["#TEMPERATURES:", "#OBJET DETECTE:", "#PREFERENCE UTILISATEUR:"]


def _ensure_memoire_file():
    if os.path.exists(MEMOIRE_FILE):
        return
    parent = os.path.dirname(MEMOIRE_FILE)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(MEMOIRE_FILE, "w", encoding="utf-8") as f:
        for category in MEMORY_CATEGORIES:
            f.write(f"{category}\n\n")


def _fix_mojibake(text):
    if not isinstance(text, str):
        return text
    # Répare les cas fréquents UTF-8 lu en latin-1 (ex: "tempÃ©rature")
    if "Ã" in text or "Â" in text:
        try:
            return text.encode("latin-1", errors="ignore").decode("utf-8", errors="ignore")
        except Exception:
            return text
    return text


def _normalize_temperature_content(content):
    raw = _fix_mojibake(str(content)).strip()
    match = re.search(r"(-?\d+(?:[.,]\d+)?)", raw)
    if not match:
        return raw
    value = match.group(1).replace(",", ".")
    if "." in value:
        try:
            num = float(value)
            value = str(int(num)) if num.is_integer() else f"{num}".rstrip("0").rstrip(".")
        except Exception:
            pass
    return f"{value}°C"


def compter(a,b):
    return a+b

def led(**kwargs):
    state = kwargs.get("action")
    color = kwargs.get("color")
    id = kwargs.get("id_led")

    return {
            "value":{"led_id":id, "state": state},
            "SENSOR_ID":"LED",
            "sensor_id":"LED",
            "sensorId":"LED"
    }


def read_memory(**kwargs):
    _ensure_memoire_file()
    # read the memoire.md file
    with open(MEMOIRE_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    category = kwargs.get("category", None)
    if category:
        start = content.find(category)
        if start == -1:
            return []
        start += len(category)
        end = content.find("#", start)
        if end == -1:
            end = len(content)
        content_to_split = content[start:end].strip()
        return content_to_split.splitlines()

    # extract the lines between the categories (#TEMPERATURES:,#OBJET DETECTE:, #PREFERENCE UTILISATEUR:)
    categories = ["#TEMPERATURES:", "#OBJET DETECTE:", "#PREFERENCE UTILISATEUR:"]
    memoire_data = {}
    for category in categories:
        start = content.find(category)
        if start == -1:
            continue
        start += len(category)
        end = content.find("#", start)
        if end == -1:
            end = len(content)
        content_to_split = content[start:end].strip()
        memoire_data[category] = content_to_split.splitlines()
    return memoire_data


def write_memory(**kwargs):
    _ensure_memoire_file()

    category = kwargs.get("category")
    content = kwargs.get("content")

    if not category or content is None:
        return {"error": "category et content sont obligatoires"}

    normalized = str(category).strip().upper().replace("É", "E")
    normalized = normalized.replace("#", "").replace(":", "")
    if "TEMPERATURE" in normalized:
        category = "#TEMPERATURES:"
    elif "OBJET" in normalized:
        category = "#OBJET DETECTE:"
    elif "PREFERENCE" in normalized or "UTILISATEUR" in normalized:
        category = "#PREFERENCE UTILISATEUR:"
    else:
        category = "#PREFERENCE UTILISATEUR:"

    content = _fix_mojibake(str(content)).strip()
    if not content:
        return {"error": "content vide"}
    if category == "#TEMPERATURES:":
        content = _normalize_temperature_content(content)

    # 1) Lire et parser le fichier mémoire
    with open(MEMOIRE_FILE, "r", encoding="utf-8") as f:
        raw = f.read()

    memoire_data = {fixed_category: [] for fixed_category in MEMORY_CATEGORIES}
    for fixed_category in MEMORY_CATEGORIES:
        start = raw.find(fixed_category)
        if start == -1:
            continue
        start += len(fixed_category)
        end = len(raw)
        for other in MEMORY_CATEGORIES:
            if other == fixed_category:
                continue
            idx = raw.find(other, start)
            if idx != -1 and idx < end:
                end = idx
        block = raw[start:end].strip()
        memoire_data[fixed_category] = [line.strip() for line in block.splitlines() if line.strip()]

    # 2) Ajouter la nouvelle entrée dans le bon tableau
    memoire_data[category].append(content)

    # 3) Reconstruire TOUT le fichier en une seule string puis écrire
    sections = []
    for fixed_category in MEMORY_CATEGORIES:
        lines = [fixed_category] + memoire_data[fixed_category]
        sections.append("\n".join(lines))
    file_content = "\n\n".join(sections) + "\n"

    with open(MEMOIRE_FILE, "w", encoding="utf-8") as f:
        f.write(file_content)

    return memoire_data



tool_mapping = {
    "compter": compter,
    "gerer_led":led,
    "read_memory": read_memory,
    "write_memory" : write_memory
}

if __name__ == "__main__":
    prompt = " ".join(sys.argv[1:]).strip() or "temperature = 46°C"
    res = execute_code_from(nl=prompt, filter_path="main", tools=tool_mapping)
    print("Résultat final:", res)
