##
# File:  ligmod_ops.py
# Date:  14-Dec-2026
##
"""Ligand Module actions for the annotator batch console (assign as-is + Finish)."""

import os
import re
import sys
import time

_LIGMOD_CLASSES = ("LigMod", "LigModUI")
_LOAD_POLL_SECONDS = 5
_LOAD_TIMEOUT_SECONDS = 1800
_NOT_ASSIGNED = "Not Assigned"


def _waiting_ligmod(site_id, deposition_id, verbose, log):
    from wwpdb.apps.workmanager.db_access.StatusDbApi import StatusDbApi

    sdb = StatusDbApi(siteId=site_id, verbose=verbose, log=log)
    last = sdb.getLastInstance(depositionid=deposition_id)
    if not last:
        raise ValueError("No workflow instance for this deposition.")
    class_id = str(last.get("wf_class_id") or last.get("class_id") or "").strip()
    inst_id = str(last.get("wf_inst_id") or last.get("inst_id") or "").strip()
    status = str(last.get("inst_status") or "").strip().lower()
    method = str(last.get("dep_exp_method") or "").strip()
    if status != "waiting":
        raise ValueError("LigMod is not waiting (status is %s)." % (last.get("inst_status") or "unknown"))
    if class_id not in _LIGMOD_CLASSES:
        raise ValueError("Current module is %s, not LigMod." % (class_id or "unknown"))
    if not inst_id:
        raise ValueError("No waiting LigMod instance id.")
    return class_id, inst_id, method


def _new_ligmod_req(site_id, values, verbose, log):
    from wwpdb.utils.config.ConfigInfo import ConfigInfo
    from wwpdb.utils.config.ConfigInfoApp import ConfigInfoAppCommon
    from wwpdb.utils.session.WebRequest import InputRequest

    cI = ConfigInfo(site_id)
    cICommon = ConfigInfoAppCommon(site_id)
    top_path = cI.get("SITE_WEB_APPS_TOP_PATH")
    req = InputRequest({}, verbose=verbose, log=log)
    req.setValue("TopSessionPath", cICommon.get_site_web_apps_top_sessions_path())
    req.setValue("SessionsPath", cICommon.get_site_web_apps_sessions_path())
    req.setValue("TopPath", top_path)
    req.setValue("TemplatePath", os.path.join(str(top_path or ""), "htdocs", "ccmodule"))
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


def _do_ligmod(req, verbose, log):
    from wwpdb.apps.ccmodule.webapp.ChemCompWebApp import ChemCompWebAppWorker  # pylint: disable=import-error,no-name-in-module

    worker = ChemCompWebAppWorker(reqObj=req, verbose=verbose, log=log)
    return worker.doOp()


def _wait_for_batch(req, semaphore, verbose, log):
    deadline = time.time() + _LOAD_TIMEOUT_SECONDS
    while True:
        req.setValue("semaphore", semaphore)
        req.setValue("delay", "0")
        req.setValue("request_path", "/service/cc/assign/view/batch/data_check")
        rC = _do_ligmod(req, verbose, log)
        if rC is None or rC.isError():
            raise ValueError(_error_text(rC, "LigMod batch data check failed. LigMod is open; Finish was not run."))
        status = str(_payload(rC).get("statuscode") or "").strip().lower()
        if status == "completed":
            return
        if status == "failed":
            raise ValueError("LigMod batch data load failed. LigMod is open; Finish was not run.")
        if time.time() >= deadline:
            raise ValueError("LigMod batch data load timed out. LigMod is open; Finish was not run.")
        time.sleep(_LOAD_POLL_SECONDS)


def _load_datastore(req, verbose, log):
    from wwpdb.apps.ccmodule.io.ChemCompAssignDataStore import ChemCompAssignDataStore  # pylint: disable=import-error,no-name-in-module

    cc_ads = ChemCompAssignDataStore(req, verbose=verbose, log=log)
    if not cc_ads.wasBorn():
        raise ValueError("LigMod session opened but assignment datastore was not created.")
    return cc_ads


def unassigned_groups(cc_ads):
    """Map author CCD group -> instance ids that are still Not Assigned."""
    groups = {}
    for inst_id in list(cc_ads.getAuthAssignmentKeys() or []):
        annot = str(cc_ads.getAnnotAssignment(inst_id) or _NOT_ASSIGNED).strip()
        if annot and annot != _NOT_ASSIGNED:
            continue
        group = str(cc_ads.getAuthAssignment(inst_id) or "").strip()
        if not group:
            continue
        groups.setdefault(group, []).append(inst_id)
    return groups


def ccd_in_top_hits(cc_ads, inst_ids, ccd_id):
    """True when ccd_id appears in the candidate hit list for every instance."""
    wanted = str(ccd_id or "").strip().upper()
    if not wanted:
        return False
    for inst_id in inst_ids:
        hits = cc_ads.getTopHitsList(inst_id) or []
        if not any(str((tup or ("",))[0] or "").strip().upper() == wanted for tup in hits):
            return False
    return True


def offered_hit_ids(cc_ads, inst_ids):
    """Union of candidate CCD ids offered for the given instances."""
    offered = set()
    for inst_id in inst_ids:
        for tup in cc_ads.getTopHitsList(inst_id) or []:
            ccd = str((tup or ("",))[0] or "").strip()
            if ccd and ccd.upper() != "NONE":
                offered.add(ccd.upper())
    return sorted(offered)


def _format_result(class_id, inst_id, assigned_groups, force_groups):
    finished = "finished %s %s" % (class_id, inst_id)
    if not assigned_groups:
        return "nothing to assign; %s" % finished
    parts = ["assigned %d group(s) as-is (%s)" % (len(assigned_groups), ", ".join(assigned_groups))]
    if force_groups:
        parts.append("force-assigned %d (%s)" % (len(force_groups), ", ".join(force_groups)))
    parts.append(finished)
    return "; ".join(parts)


def _assign_group(req, group, inst_ids, ccd_id, force, verbose, log):
    inst_list = ",".join(inst_ids)
    ccd = str(ccd_id).strip().upper()
    if force:
        req.setValue("vldtmode", "full")
        req.setValue("instncmode", "all")
        req.setValue("instidlist", inst_list)
        req.setValue("ccid", ccd)
        req.setValue("auth_assgn_grp", group)
        req.setValue("request_path", "/service/cc/assign/validate_ccid")
        rC = _do_ligmod(req, verbose, log)
        if rC is None or rC.isError():
            raise ValueError(
                _error_text(
                    rC,
                    'Force Assign validation failed for group %s as "%s". LigMod is open; Finish was not run.'
                    % (group, ccd),
                )
            )
    req.setValue("instidlist", inst_list)
    req.setValue("ccid", ccd)
    req.setValue("assgn_mode", "glbl")
    req.setValue("auth_assgn_grp", group)
    req.setValue("frc_assgn_mode", "yes" if force else "no")
    req.setValue("request_path", "/service/cc/assign/assign_instance")
    rC = _do_ligmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(
            _error_text(
                rC,
                'Assign failed for group %s as "%s". LigMod is open; Finish was not run.' % (group, ccd),
            )
        )


def run_assign_as_is(req_obj, deposition_id, annotator, extra=None, verbose=False, log=sys.stderr):
    """Open waiting LigMod, assign Not Assigned groups as their current CCD, then Finish.

    Prefer candidate hit radios. When force_assign_if_missing is set, Force Assign
    (validate_ccid full + assign_instance) when the current CCD is not offered.
    The browser Force Assign confirmation dialog is UI-only; validate_ccid is the
    backend equivalent.
    """
    extra = extra or {}
    allow_force = bool(extra.get("force_assign_if_missing"))
    site_id = str((req_obj.getValue("WWPDB_SITE_ID") if req_obj is not None else "") or "")
    class_id, inst_id, method = _waiting_ligmod(site_id, deposition_id, verbose, log)
    req = _new_ligmod_req(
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
    req.setValue("request_path", "/service/cc/new_session/wf")
    rC = _do_ligmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Failed to open LigMod."))
    session_id = str(req.getSessionId() or "").strip()
    if not session_id:
        raise ValueError("LigMod session was not created.")

    req.setValue("request_path", "/service/cc/assign/view/batch")
    rC = _do_ligmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Failed to start LigMod batch data load. LigMod is open."))
    semaphore = str(_payload(rC).get("semaphore") or req.getValue("semaphore") or "").strip()
    if not semaphore:
        raise ValueError("LigMod batch data load did not return a semaphore. LigMod is open.")
    _wait_for_batch(req, semaphore, verbose, log)

    cc_ads = _load_datastore(req, verbose, log)
    groups = unassigned_groups(cc_ads)
    assigned_groups = []
    force_groups = []

    for group, inst_ids in sorted(groups.items()):
        ccd_id = str(group).strip()
        in_hits = ccd_in_top_hits(cc_ads, inst_ids, ccd_id)
        if not in_hits:
            if not allow_force:
                offered = offered_hit_ids(cc_ads, inst_ids)
                raise ValueError(
                    'Ligand group %s: current CCD "%s" is not offered as a candidate. '
                    % (group, ccd_id)
                    + (
                        "Candidates: %s. " % ", ".join(offered)
                        if offered
                        else "No candidates offered. "
                    )
                    + 'Enable "Force assign if CCD not in list of match" to force-assign it. '
                    "LigMod is open; Finish was not run."
                )
            _assign_group(req, group, inst_ids, ccd_id, True, verbose, log)
            force_groups.append(ccd_id)
        else:
            _assign_group(req, group, inst_ids, ccd_id, False, verbose, log)
        assigned_groups.append(ccd_id)

    req.setValue("identifier", deposition_id)
    req.setValue("instance", inst_id)
    req.setValue("classID", class_id)
    req.setValue("classid", class_id)
    req.setValue("filesource", "wf-instance")
    req.setValue("request_path", "/service/cc/assign/wf/exit_finished")
    rC = _do_ligmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(
            _error_text(rC, "Assign step succeeded but Finish failed. LigMod may still be open.")
        )
    return _format_result(class_id, inst_id, assigned_groups, force_groups)
