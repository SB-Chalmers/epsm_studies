"""Named research protocols; reusable search/execution lives in epsm_workflows."""

import logging as _stdlib_logging

from .study import PaperStudy
from .spec import StudySpec
from .facade import Study
from .results import StudyResults
from .comparison import compare_energy_results, write_comparison_report
from .packages import PackageComparison, compare_packages

__version__ = "0.5.1"
__all__ = ["Study", "StudySpec", "StudyResults", "PaperStudy", "compare_energy_results", "write_comparison_report",
           "PackageComparison", "compare_packages"]

# A library emits no output until its host selects handlers.

_stdlib_logging.getLogger("epsm_studies").addHandler(_stdlib_logging.NullHandler())
