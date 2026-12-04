"""Sub-feature modules for TaxOntOy."""

import importlib.util
import sys
from pathlib import Path
from threading import RLock

_ROOT = Path(__file__).resolve().parents[1]
_CLI_LOCK = RLock()


def load_cli_args():
    """Bootstrap the locked CLI provider once, independently of sibling checkouts."""
    source = (_ROOT / "vendor/cli_args.py").resolve(strict=True)
    name = "taxontoy_cli_args"
    with _CLI_LOCK:
        if name in sys.modules:
            module = sys.modules[name]
            origin = getattr(module, "__file__", None)
            if not isinstance(origin, (str, Path)) or Path(origin).resolve() != source:
                raise ImportError("TaxOntOy CLI provider has a different source")
            return module
        spec = importlib.util.spec_from_file_location(name, source)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load TaxOntOy CLI provider: {source}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
            if sys.modules.get(name) is not module:
                raise ImportError("TaxOntOy CLI provider changed its registered identity")
        except BaseException:
            sys.modules.pop(name, None)
            raise
        return module
