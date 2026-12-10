##
# File:  depui_ops.py
# Date:  10-Dec-2026
##
"""WFM Summary DepUI overrides used by the annotator batch console.

Mirrors Work Manager Summary actions that write/remove deposition pickle
overrides or re-queue deposition-phase workflow (not lock/unlock).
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
