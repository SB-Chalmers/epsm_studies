EPSM Studies API reference
==========================

Start with the `README <https://github.com/SB-Chalmers/epsm_studies#readme>`_ and the
`portable study notebook <https://github.com/SB-Chalmers/epsm_studies/blob/main/examples/01_portable_study.ipynb>`_.
Use this reference when you need the details of an input, result or operation.

Studies
-------

.. autoclass:: epsm_studies.Study
   :members: open, save, to_dict, from_dict, set, vary, add_subject, add_weather, add_scenario, resolve_inputs, validate, preview, prepare, run, cancel, resume, archive, results, summary

.. autoclass:: epsm_studies.StudySpec
   :members: to_dict, from_dict, schema, summary, with_workflow

.. autoclass:: epsm_studies.PaperStudy
   :members: to_dict, from_dict, save

Results
-------

.. autoclass:: epsm_studies.StudyResults
   :members: open, collect, table, select, coverage, attempts, evaluation_metadata, hourly, time_axis, verify, aggregate_energy, portfolio_total, describe, difference, compare_engines, export, summary

Engine comparison
-----------------

.. autofunction:: epsm_studies.compare_energy_results

.. autofunction:: epsm_studies.write_comparison_report

Package comparison
------------------

.. autoclass:: epsm_studies.PackageComparison
   :members: open, save, from_study, id, package_names, evaluate_options, packages, evaluate, compare

.. autofunction:: epsm_studies.compare_packages

.. autoclass:: epsm_studies.packages.PackageComparisonResult
   :members: best, export
