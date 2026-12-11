##
# File:  depui_ops.py
# Date:  11-Dec-2026
##
"""DepUI batch actions for the annotator console (in-process deposit helpers)."""

import os
import sys


def _ensure_django():
    """Deposit DepUI helpers need Django; the WFM console process does not set it up."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "wwpdb.apps.deposit.settings")
    import django
    from django.apps import apps

    if not apps.ready:
        django.setup()


def _deposit_depui():
    _ensure_django()
    from wwpdb.apps.deposit.depui import depui_ops as deposit_depui  # pylint: disable=import-error,no-name-in-module

    return deposit_depui


def _detail(result):
    if not isinstance(result, dict):
        return "ok"
    msg = str(result.get("message") or "ok").strip() or "ok"
    if "progress" in result and result.get("progress") is not None:
        msg = "%s (progress %s%%)" % (msg, result.get("progress"))
    return msg


def _run(fn, *args, **kwargs):
    deposit_depui = _deposit_depui()
    try:
        return _detail(fn(*args, **kwargs))
    except deposit_depui.DepuiOpsError as exc:
        raise ValueError(str(exc.message if hasattr(exc, "message") else exc)) from exc


def run_suppress_title_authors(deposition_id, value="Y", verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().suppress_title_and_authors, deposition_id, value)


def run_accept_assemblies(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().accept_assemblies, deposition_id)


def run_declare_ligand_of_interest(deposition_id, ccd_ids, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().declare_ligand_of_interest, deposition_id, ccd_ids=ccd_ids)


def run_resolve_ligand_mismatches(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().resolve_ligand_mismatches, deposition_id)


def run_download_preliminary_validation(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().download_preliminary_validation_report, deposition_id)


def run_accept_preliminary_validation(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().accept_preliminary_validation_report, deposition_id)


def run_accept_terms(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().accept_terms_and_conditions, deposition_id)


def run_recalculate_progress(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().get_progress, deposition_id, recalculate=True)


def run_submit_deposition(deposition_id, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(_deposit_depui().submit_deposition, deposition_id)


def run_complete_and_submit(deposition_id, ccd_ids=None, skip_ligands=False, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return _run(
        _deposit_depui().complete_and_submit,
        deposition_id,
        skip_ligands=skip_ligands,
        ccd_ids=ccd_ids,
    )


def ccd_ids_for_deposition(extra, deposition_id):
    """Return the CCD id list mapped for this deposition from job extra."""
    by_dep = (extra or {}).get("ccd_by_deposition") or {}
    raw = by_dep.get(deposition_id)
    if raw is None:
        raw = (extra or {}).get("ccd_ids") or (extra or {}).get("ccd_id")
    if isinstance(raw, (list, tuple)):
        codes = [str(item).strip().upper() for item in raw if str(item).strip()]
    elif raw:
        codes = [str(raw).strip().upper()]
    else:
        codes = []
    # Unique, preserve order.
    seen = set()
    out = []
    for ccd in codes:
        if ccd in seen:
            continue
        seen.add(ccd)
        out.append(ccd)
    if not out:
        raise ValueError("At least one CCD id is required for this deposition.")
    return out
