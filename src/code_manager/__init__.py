import importlib.util
from pathlib import Path

def main():
    path = Path(__file__).with_name("code-manager.py")
    spec = importlib.util.spec_from_file_location("code_manager_cli", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.main()

