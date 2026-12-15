"""Named research protocols and their kept results.

First steps, comparing renovation packages over a set of buildings::

    import epsm
    from epsm_studies import PackageComparison

    protocol = PackageComparison(
        "envelope-or-heat-pump",
        "Which package saves most carbon per krona?",
        [epsm.RenovationPackage.standard("envelope"),
         epsm.RenovationPackage.standard("heat_pump")],
    )
    result = protocol.compare(protocol.evaluate(portfolio))   # an epsm.Portfolio
    result.table()                  # also .plot(), .best(), .export(folder)

``PackageComparison`` is one page: a question, the packages and the settings, saved
with its results. ``Study`` wraps a Workflows study design with a name and a
question, and ``StudyResults`` is its permanent archive. Reusable search and
execution live in ``epsm_workflows``. Printing these objects names the next step.

The guide is at https://github.com/SB-Chalmers/epsm_studies/blob/main/docs/guide.md.
"""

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
