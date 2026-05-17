import os
import json

CONFIG_FILE = os.path.expanduser("~/.isverceorc")
DEFAULT_GATEWAY = "https://api.isverceo.com" 

def load_config():
    """Carga la configuración desde el archivo oculto."""
    if not os.path.exists(CONFIG_FILE):
        return {"gateway_url": DEFAULT_GATEWAY, "api_key": None}
    try:
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"gateway_url": DEFAULT_GATEWAY, "api_key": None}

def save_config(api_key, gateway_url=None):
    """Guarda la configuración local en el archivo oculto."""
    config = load_config()
    config["api_key"] = api_key
    if gateway_url:
        config["gateway_url"] = gateway_url
        
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)