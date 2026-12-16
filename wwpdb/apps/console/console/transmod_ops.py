##
# File:  transmod_ops.py
# Date:  11-Dec-2026
##
"""Transformer Module actions for the annotator batch console (merge MATCH pairs + Finish)."""

import os
import re
import sys

_TRANSMOD_CLASSES = ("TransMod", "TransModUI")
_EXACT_MATCH = "MATCH"


def _waiting_transmod(site_id, deposition_id, verbose, log):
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
        raise ValueError("TransMod is not waiting (status is %s)." % (last.get("inst_status") or "unknown"))
    if class_id not in _TRANSMOD_CLASSES:
        raise ValueError("Current module is %s, not TransMod." % (class_id or "unknown"))
    if not inst_id:
        raise ValueError("No waiting TransMod instance id.")
    return class_id, inst_id, method


def _new_transmod_req(site_id, values, verbose, log):
    from wwpdb.utils.config.ConfigInfo import ConfigInfo
    from wwpdb.utils.session.WebRequest import InputRequest

    cI = ConfigInfo(site_id)
    top_path = cI.get("SITE_WEB_APPS_TOP_PATH")
    req = InputRequest({}, verbose=verbose, log=log)
    req.setValue("TopSessionPath", cI.get("SITE_WEB_APPS_TOP_SESSIONS_PATH"))
    req.setValue("TopPath", top_path)
    req.setValue("TemplatePath", os.path.join(str(top_path or ""), "htdocs", "entity_transform_ui", "templates"))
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


def _html_text(rC):
    html = str(_payload(rC).get("htmlcontent") or "")
    text = re.sub(r"<[^>]+>", " ", html)
    return " ".join(text.split())


def _do_transmod(req, verbose, log):
    from wwpdb.apps.entity_transform.webapp.EntityWebApp import EntityWebAppWorker  # pylint: disable=import-error,no-name-in-module

    worker = EntityWebAppWorker(reqObj=req, verbose=verbose, log=log)
    return worker.doOp()


def _is_exact_match(hit):
    status = str((hit or {}).get("value") or "").strip().upper()
    return status == _EXACT_MATCH and bool(str((hit or {}).get("ccid") or "").strip())


def select_exact_merge_matches(summary_cif):
    """Pick unique exact MATCH graph hits for merge_* instances.

    Returns (selections, multi_match_inst_ids, merge_inst_count) where
    selections is a list of {"instid", "ccid"} dicts.
    """
    all_ids = list(summary_cif.getAllInstIds() or [])
    merge_ids = [inst_id for inst_id in all_ids if str(inst_id).startswith("merge")]
    selections = []
    multi_match = []
    for inst_id in merge_ids:
        result = summary_cif.getMatchResult(inst_id) or {}
        graph_hits = list(result.get("graph") or [])
        exact = [hit for hit in graph_hits if _is_exact_match(hit)]
        if len(exact) == 1:
            selections.append(
                {
                    "instid": inst_id,
                    "ccid": str(exact[0].get("ccid") or "").strip(),
                }
            )
        elif len(exact) > 1:
            multi_match.append(inst_id)
    return selections, multi_match, len(merge_ids)


def _load_summary(session_path, deposition_id, verbose, log):
    from wwpdb.apps.entity_transform.utils.SummaryCifUtil import SummaryCifUtil  # pylint: disable=import-error,no-name-in-module

    summary_path = os.path.join(session_path, deposition_id + "_prd-summary_P1.cif")
    if not os.access(summary_path, os.F_OK):
        raise ValueError("TransMod opened but prd-summary was not imported.")
    return SummaryCifUtil(summaryFile=summary_path, verbose=verbose, log=log)


def _apply_merge_selections(req, selections):
    req.setValue("count", str(len(selections)))
    req.setValue("option", "-merge_polymer_residue")
    for idx, row in enumerate(selections):
        inst_id = row["instid"]
        ccid = row["ccid"]
        req.setValue("id_" + str(idx), inst_id)
        req.setValue("match_id_" + str(idx), inst_id + "," + ccid)


def _update_succeeded(rC):
    text = _html_text(rC).lower()
    if not text:
        return False
    if "updated" in text:
        return True
    return False


def _format_result(class_id, inst_id, selections, multi_match, merge_count):
    finished = "finished %s %s" % (class_id, inst_id)
    notes = []
    if merge_count == 0:
        return "nothing to merge; %s" % finished
    if not selections:
        base = "no match detected; %s" % finished
        if multi_match:
            notes.append(
                "skipped %d instance(s) with multiple MATCH hits (%s)"
                % (len(multi_match), ", ".join(multi_match))
            )
            return "%s; %s" % (base, "; ".join(notes))
        return base
    ccids = sorted({row["ccid"] for row in selections})
    parts = ["merged %d residue pair(s) (%s)" % (len(selections), ", ".join(ccids))]
    if multi_match:
        parts.append(
            "skipped %d instance(s) with multiple MATCH hits (%s)"
            % (len(multi_match), ", ".join(multi_match))
        )
    parts.append(finished)
    return "; ".join(parts)


def run_merge_match_and_finish(req_obj, deposition_id, annotator, verbose=False, log=sys.stderr):
    """Open waiting TransMod, merge unique exact MATCH residue pairs, then Finish.

    UI Refresh after Update is display-only; Update already rewrites the session
    model that Finish exports, so Refresh is not required here.
    """
    site_id = str((req_obj.getValue("WWPDB_SITE_ID") if req_obj is not None else "") or "")
    class_id, inst_id, method = _waiting_transmod(site_id, deposition_id, verbose, log)
    req = _new_transmod_req(
        site_id,
        {
            "identifier": deposition_id,
            "idcode": deposition_id,
            "instance": inst_id,
            "classID": class_id,
            "filesource": "wf-instance",
            "method": method,
            "annotator": annotator,
            "expmethod": method,
        },
        verbose,
        log,
    )
    req.setValue("request_path", "/service/entity/new_session/wf")
    rC = _do_transmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(_error_text(rC, "Failed to open TransMod."))
    session_id = str(req.getSessionId() or "").strip()
    if not session_id:
        raise ValueError("TransMod session was not created.")
    session_path = req.getSessionObj().getPath()

    summary = _load_summary(session_path, deposition_id, verbose, log)
    selections, multi_match, merge_count = select_exact_merge_matches(summary)

    if selections:
        _apply_merge_selections(req, selections)
        req.setValue("request_path", "/service/entity/update_file")
        rC = _do_transmod(req, verbose, log)
        if rC is None or rC.isError():
            raise ValueError(
                _error_text(rC, "Merge update failed. TransMod is open; Finish was not run.")
            )
        if not _update_succeeded(rC):
            detail = _html_text(rC) or "Merge update failed."
            raise ValueError("%s TransMod is open; Finish was not run." % detail)

    # Keep close context explicit; session ops may not persist all WF keys.
    req.setValue("identifier", deposition_id)
    req.setValue("instance", inst_id)
    req.setValue("classID", class_id)
    req.setValue("filesource", "wf-instance")
    req.setValue("request_path", "/service/entity/exit_finished")
    rC = _do_transmod(req, verbose, log)
    if rC is None or rC.isError():
        raise ValueError(
            _error_text(rC, "Merge step succeeded but Finish failed. TransMod may still be open.")
        )
    return _format_result(class_id, inst_id, selections, multi_match, merge_count)
