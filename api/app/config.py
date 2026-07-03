import os
import yaml

class ConfigNamespace:
    def __init__(self, d):
        for k, v in d.items():
            if isinstance(v, dict):
                setattr(self, k, ConfigNamespace(v))
            else:
                setattr(self, k, v)

CONFIG_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "config.yaml"))

def _load_settings():
    with open(CONFIG_PATH, "r") as f:
        data = yaml.safe_load(f)
        return ConfigNamespace(data)

settings = _load_settings()
