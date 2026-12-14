"""Regional aircraft excrescence drag estimation."""
from .schema import Case
from .io import load_case, write_results, verify_results
from .version import __version__
from .accounting import evaluate
from .comparison import compare_saved, verify_comparison, write_comparison

__all__ = ["Case", "load_case", "evaluate", "write_results", "verify_results",
           "compare_saved", "verify_comparison", "write_comparison", "__version__"]
