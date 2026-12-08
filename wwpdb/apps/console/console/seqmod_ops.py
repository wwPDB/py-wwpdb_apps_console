##
# File:  seqmod_ops.py
# Date:  8-Dec-2026
##
"""Sequence Module actions for the annotator batch console (open, save, All Done)."""

import os
import re
import sys
import time

from wwpdb.apps.workmanager.db_access.StatusDbApi import StatusDbApi
from wwpdb.utils.config.ConfigInfo import ConfigInfo

_SEQMOD_CLASSES = ("SeqMod", "SeqModUI")
_LOAD_POLL_SECONDS = 5
_LOAD_TIMEOUT_SECONDS = 1800


def _waiting_seqmod(site_id, deposition_id, verbose, log):
    sdb = StatusDbApi(siteId=site_id, verbose=verbose, log=log)
    last = sdb.getLastInstance(depositionid=deposition_id)
    if not last:
        raise ValueError("No workflow instance for this deposition.")
    class_id = str(last.get("wf_class_id") or last.get("class_id") or "").strip()
    inst_id = str(last.get("wf_inst_id") or last.get("inst_id") or "").strip()
    status = str(last.get("inst_status") or "").strip().lower()
    method = str(last.get("dep_exp_method") or "").strip()
    if status != "waiting":
        raise ValueError("SeqMod is not waiting (status is %s)." % (last.get("inst_status") or "unknown"))
    if class_id not in _SEQMOD_CLASSES:
        raise ValueError("Current module is %s, not SeqMod." % (class_id or "unknown"))
    if not inst_id:
        raise ValueError("No waiting SeqMod instance id.")
    return class_id, inst_id, method


def _new_seqmod_req(site_id, values, verbose, log):
    from wwpdb.apps.seqmodule.webapp.SeqModWebRequest import SeqModInputRequest  # pylint: disable=import-error,no-name-in-module

    cI = ConfigInfo(site_id)
    top_path = cI.get("SITE_WEB_APPS_TOP_PATH")
    req = SeqModInputRequest({}, verbose=verbose, log=log)
    req.setValue("TopSessionPath", cI.get("SITE_WEB_APPS_TOP_SESSIONS_PATH"))
    req.setValue("TopPath", top_path)
    req.setValue("TemplatePath", os.path.join(str(top_path or ""), "htdocs", "seqmodule"))
    req.setValue("WWPDB_SITE_ID", site_id)
    for key, val in values.items():
        if val is None:
            continue
        req.setValue(key, val)
    return req


def _error_text(rC, fallback):
    if rC is None:
        return fallback
    try:
        if rC.isError():
            payload = getattr(rC, "_cD", {})  # pylint: disable=protected-access
            text = str(payload.get("errortext") or payload.get("statustext") or "").strip()
            text = re.sub(r"<[^>]+>", " ", text)
            text = " ".join(text.split())
            if text:
                return text
    except Exception:  # noqa: BLE001
        pass
    return fallback


def _payload(rC):
    if rC is None:
        return {}
    return getattr(rC, "_cD", {}) or {}  # pylint: disable=protected-access


def _do_seqmod(req, verbose, log):
    from wwpdb.apps.seqmodule.webapp.SeqModWebApp_v2 import SeqModWebAppWorker  # pylint: disable=import-error,no-name-in-module

    worker = SeqModWebAppWorker(reqObj=req, verbose=verbose, log=log)
    return worker.doOp()


def _wait_for_load(req, semaphore, verbose, log):
    deadline = time.time() + _LOAD_TIMEOUT_SECONDS
    while True:
        req.setValue("semaphore", semaphore)
        req.setValue("delay", "0")
        req.setValue("request_path", "/service/sequence_editor/load_data/check/wf")
        rC = _do_seqmod(req, verbose, log)
        if rC is None or rC.isError():
            raise ValueError(_error_text(rC, "SeqMod data load check failed. SeqMod is open; Save/All Done were not run."))
        status = str(_payload(rC).get("statuscode") or "").strip().lower()
        if status == "completed":
            return
        if status == "failed":
            raise ValueError("SeqMod data load failed. SeqMod is open; Save/All Done were not run.")
        if time.time() >= deadline:
            raise ValueError("SeqMod data load timed out. SeqMod is open; Save/All Done were not run.")
        time.sleep(_LOAD_POLL_SECONDS)


def run_save_and_done(req_obj, deposition_id, annotator, verbose=False, log=sys.stderr):
    """Open waiting SeqMod, load defaults, Save Assignments, then All Done (close completed).

    The browser confirmation dialog after All Done is UI-only; this calls close_completed
    directly, which is what Done does after that confirm.
    """
    site_id = str((req_obj.getValue("WWPDB_SITE_ID") if req_obj is not None else "") or "")
    class_id, inst_id, method = _waiting_seqmod(site_id, deposition_id, verbose, log)
    req = _new_seqmod_req(
        site_id,
        {
            "identifier": deposition_id,
            "idcode": deposition_id,
            "instance": inst_id,
            "classID": class_id,
            "classid": class_id,
            "filesource": "wf-instance",
            "method": method,
            "annotator": annotator,
            "expmethod": method,
        },
        verbose,
        log,
    )
    req.setValue("request_path", "/service/sequence_editor/new_session/wf")
    rC = _do_seqmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Failed to open SeqMod."))
    session_id = str(req.getSessionId() or "").strip()
    if not session_id:
        raise ValueError("SeqMod session was not created.")

    req.setValue("request_path", "/service/sequence_editor/load_data/start/wf")
    rC = _do_seqmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Failed to start SeqMod data load. SeqMod is open."))
    semaphore = str(_payload(rC).get("semaphore") or req.getValue("semaphore") or "").strip()
    if not semaphore:
        raise ValueError("SeqMod data load did not return a semaphore. SeqMod is open.")
    _wait_for_load(req, semaphore, verbose, log)

    req.setValue("operation", "load")
    req.setValue("activegroupid", "1")
    req.setValue("selectids", "")
    req.setValue("request_path", "/service/sequence_editor/load_summary")
    rC = _do_seqmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "SeqMod load summary failed. SeqMod is open; Save/All Done were not run."))

    req.setValue("request_path", "/service/sequence_editor/save")
    rC = _do_seqmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Save Assignments failed. SeqMod is open; All Done was not run."))

    # Keep close context explicit; classid is not persisted in UtilDataStore.
    req.setValue("identifier", deposition_id)
    req.setValue("instance", inst_id)
    req.setValue("classid", class_id)
    req.setValue("classID", class_id)
    req.setValue("filesource", "wf-instance")
    req.setValue("request_path", "/service/sequence_editor/close_completed")
    rC = _do_seqmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Save Assignments succeeded but All Done failed. SeqMod may still be open."))
    return "saved assignments and closed %s %s" % (class_id, inst_id)
