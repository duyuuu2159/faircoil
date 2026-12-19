"""FairCoil: build and independently audit multi-round table plans."""

from .audit import verify
from .core import FairCoilError, Impossible, SearchLimit, parse
from .solver import solve

__all__ = ["FairCoilError", "Impossible", "SearchLimit", "parse", "solve", "verify"]
__version__ = "0.1.0"
