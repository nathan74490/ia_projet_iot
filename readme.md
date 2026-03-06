# README - `exec_function_ai`

Ce dossier contient 2 outils principaux :
- `main.py` : exécution des fonctionnalités IA (compter, LED, mémoire).
- `ia_memory_listener.py` : écoute WebSocket et mise à jour automatique de `memoire.md` avec les capteurs.

## 1) Préparer l'environnement Python (`.venv`)

Depuis `/Users/digital/Documents/exec_function_ai` :

```bash
cd /Users/digital/Documents/exec_function_ai
```

Si le `.venv` n'existe pas :

```bash
python3 -m venv .venv
```

Activer le `.venv` :

```bash
source .venv/bin/activate
```

Installer/mettre à jour les dépendances minimales :

```bash
python -m pip install --upgrade pip
pip install requests websocket-client
```

## 2) Configurer les variables d'environnement

Créer le fichier local :

```bash
cp .env.example .env
```

Puis adapter les valeurs dans `.env` (notamment `LLAMA_API_KEY`).

Charger les variables dans ton shell courant :

```bash
set -a
source .env
set +a
```

Initialiser un fichier mémoire local (optionnel, `main.py` le crée aussi automatiquement si absent) :

```bash
cp memoire.example.md memoire.md
```

### Pour `main.py` (appel LLM local)

```bash
export LLAMA_BASE_URL="http://localhost:8080"
export LLAMA_API_KEY="sk-no-key"
export LLAMA_MODEL="gpt-3.5-turbo"
export LLAMA_STREAM="1"
```

`main.py` appelle l'endpoint : `\$LLAMA_BASE_URL/v1/chat/completions`.

### Pour `ia_memory_listener.py` (WebSocket)

```bash
export IA_MEMORY_CLIENT="IA_MEMORY"
export WS_SERVER_URL="ws://127.0.0.1:9000"
export IA_MEMOIRE_FILE="/Users/digital/Documents/exec_function_ai/memoire.md"
```

## 3) Lancer les outils

### Outil 1 : routeur IA principal

```bash
python main.py "additionne 12 et 30"
```

Exemples par fonctionnalité :

```bash
# compter
python main.py "calcule 7 + 5"

# gerer_led
python main.py "allume la led 1 en vert"

# write_memory
python main.py "je m'appelle Toto"
python main.py "la température est 25 degrés"

# read_memory
python main.py "lis la mémoire des températures"
python main.py "que sais-tu sur mes préférences ?"
```

### Outil 2 : listener mémoire WebSocket

```bash
cd /Users/digital/Documents/exec_function_ai
source /Users/digital/Documents/serveur_web/serverWS/.venv/bin/activate
python -m pip install websocket-client
export WS_SERVER_URL=ws://192.168.10.103:9000
export IA_MEMORY_CLIENT=IA_MEMORY
python ia_memory_listener.py

```

Le listener reste actif et reconnecte automatiquement si la connexion WS tombe.

## 4) Lancer le serveur WebSocket (si nécessaire)

Si tu veux tester `ia_memory_listener.py` localement avec ton serveur WS du projet :

```bash
cd /Users/digital/Documents/serveur_web/serverWS
python -m pip install websocket-server websocket-client flask
python WSServer.py
```

Ensuite, dans un autre terminal (avec le `.venv` de `exec_function_ai`) :

```bash
cd /Users/digital/Documents/exec_function_ai
source .venv/bin/activate
export WS_SERVER_URL="ws://127.0.0.1:9000"
python ia_memory_listener.py
```

## 5) Lancer les clients (CLI et UI)

Les clients sont dans `serveur_web/serverWS`.

### Client CLI (`WSClient.py`)

Dans un nouveau terminal :

```bash
cd /Users/digital/Documents/serveur_web/serverWS
source .venv/bin/activate
python WSClient.py
```


### Client UI (`WSClientUI.py`)

Dans un nouveau terminal :

```bash
cd /Users/digital/Documents/serveur_web/serverWS
source .venv/bin/activate
python WSClientUI.py
```

Notes UI :
- Le script utilise `Context.prod()` par défaut (`192.168.10.103:9000`).
- Si ton serveur tourne ailleurs, change host/port dans l'interface avant `Connect`.
- `python-vlc` est recommandé pour la lecture vidéo.

## 6) Vérification rapide

Voir l'état de la mémoire :

```bash
cat /Users/digital/Documents/exec_function_ai/memoire.md
```

Sortir du `.venv` :

```bash
deactivate
```

## Notes

- Les capacités listées dans `main.md` ne sont pas toutes implémentées côté `tool_mapping` de `main.py`.
- Les outils actuellement branchés dans `main.py` sont : `compter`, `gerer_led`, `read_memory`, `write_memory`.
