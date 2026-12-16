##
# File:  depui_ops.py
# Date:  11-Dec-2026
##
"""DepUI actions for the annotator batch console.

Covers WFM Summary DepUI overrides (submit/upload pickles, rerun depWF) and
in-process deposit DepUI helpers (complete/submit, LOI, assemblies, etc.).
"""

import datetime
import os
import pickle
import sys

SUBMIT_OK = "submitOK.pkl"
UPLOAD_OK = "uploadOK.pkl"


def _pickle_dir(deposition_id):
    from wwpdb.apps.wf_engine.engine.WFEapplications import getPicklePath

    path = getPicklePath(str(deposition_id or "").strip())
    if not path:
        raise ValueError("Could not resolve deposition pickle path.")
    return path


def _pickle_path(deposition_id, pickle_file):
    return os.path.join(_pickle_dir(deposition_id), pickle_file)


def _dump_override(path, annotator, reason):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    data = {
        "annotator_initials": str(annotator or "").strip(),
        "reason": reason,
        "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(path, "wb") as handle:
        pickle.dump(data, handle)


def run_allow_override(deposition_id, annotator, pickle_file, already_detail, ok_detail, reason):
    path = _pickle_path(deposition_id, pickle_file)
    if os.path.exists(path):
        return already_detail
    try:
        _dump_override(path, annotator, reason)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Failed to allow override: %s" % exc) from exc
    return ok_detail


def run_prevent_override(deposition_id, pickle_file, already_detail, ok_detail):
    path = _pickle_path(deposition_id, pickle_file)
    if not os.path.exists(path):
        return already_detail
    try:
        os.remove(path)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Failed to remove override: %s" % exc) from exc
    return ok_detail


def run_allow_submit(deposition_id, annotator, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return run_allow_override(
        deposition_id,
        annotator,
        SUBMIT_OK,
        "already allowed submit",
        "allowed submit",
        "Allow submit by Annotator from Console",
    )


def run_block_submit(deposition_id, annotator=None, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return run_prevent_override(
        deposition_id,
        SUBMIT_OK,
        "already blocked submit",
        "blocked submit",
    )


def run_allow_upload(deposition_id, annotator, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return run_allow_override(
        deposition_id,
        annotator,
        UPLOAD_OK,
        "already allowed upload",
        "allowed upload",
        "Allow upload by Annotator from Console",
    )


def run_prevent_upload(deposition_id, annotator=None, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    return run_prevent_override(
        deposition_id,
        UPLOAD_OK,
        "already prevented upload",
        "prevented upload",
    )


def run_rerun_depwf(deposition_id, annotator=None, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    from wwpdb.apps.wf_engine.engine.WFEapplications import reRunWorkflow

    status = reRunWorkflow(str(deposition_id or "").strip())
    if status != "OK":
        raise ValueError(status or "Rerun was not set")
    return "reran depWF"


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
