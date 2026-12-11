##
# File:  msg_ops.py
# Date:  28-Oct-2026
##
"""Communication Module actions for the annotator batch console."""

import os
import sys

from wwpdb.apps.console.console import catalog


def _exp_method(site_id, deposition_id, verbose, log):
    from wwpdb.apps.workmanager.db_access.StatusDbApi import StatusDbApi

    sdb = StatusDbApi(siteId=site_id, verbose=verbose, log=log)
    last = sdb.getLastInstance(depositionid=deposition_id)
    if last and last.get("dep_exp_method"):
        return str(last.get("dep_exp_method") or "")
    return ""


def _is_em(exp_method):
    text = str(exp_method or "").upper()
    return ("ELECTRON MICROSCOPY" in text) or ("ELECTRON CRYSTALLOGRAPHY" in text)


def _entry_shape(template_dict):
    """Return (em_entry, map_only, map_and_model) from a filled message template dict."""
    data = template_dict or {}
    em_entry = str(data.get("em_entry") or "").lower() == "true"
    map_only = str(data.get("maponly") or "").lower() == "true" or str(data.get("pdb_id") or "") == "[PDBID NOT AVAIL]"
    map_and_model = str(data.get("mapandmodel") or "").lower() == "true"
    return em_entry, map_only, map_and_model


def _mark_em_request(req_obj, template_dict):
    """Tell MessagingIo this is map-only so it does not build a public model review file.

    cif2pdbx-public fails on a map-only model (no coordinates). The Communication
    page skips that copy when em_map_only is set, and it does not offer the
    internal model as an attachment.
    """
    em_entry, map_only, map_and_model = _entry_shape(template_dict)
    if em_entry:
        req_obj.setValue("em_entry", "true")
    if em_entry and map_only:
        req_obj.setValue("em_map_only", "true")
    elif map_and_model:
        req_obj.setValue("em_map_and_model", "true")
    return em_entry, map_only


def _without_model_files(file_refs):
    return [ref for ref in (file_refs or []) if ref not in ("model", "model_pdb")]


def _prepare_req(req_obj, deposition_id, annotator, exp_method):
    req_obj.setValue("identifier", deposition_id)
    req_obj.setValue("filesource", "archive")
    req_obj.setValue("annotator", annotator)
    req_obj.setValue("sender", annotator)
    req_obj.setValue("expmethod", exp_method or "")
    req_obj.setValue("content_type", "msgs")
    if _is_em(exp_method):
        req_obj.setValue("em_entry", "true")
    else:
        req_obj.setValue("em_entry", "false")


def _messaging_io(req_obj, verbose, log):
    from wwpdb.apps.msgmodule.io.MessagingIo import MessagingIo

    return MessagingIo(req_obj, verbose=verbose, log=log)


def _process(mio, msg_obj):
    ok, _updated, failed_refs = mio.processMsg(msg_obj)
    if not ok:
        extra = ""
        if failed_refs:
            extra = " Failed file types: " + ", ".join(failed_refs)
        raise ValueError("Failed to send message." + extra)
    return "message sent"


def send_template(req_obj, deposition_id, annotator, template_id, verbose=False, log=sys.stderr):
    from wwpdb.apps.msgmodule.depict.MessagingTemplates import MessagingTemplates
    from wwpdb.apps.msgmodule.models.Message import AutoMessage

    row = catalog.validate_message_template(template_id)
    context = row["context"]
    site_id = str(req_obj.getValue("WWPDB_SITE_ID") or "")
    exp_method = _exp_method(site_id, deposition_id, verbose, log)
    _prepare_req(req_obj, deposition_id, annotator, exp_method)
    mio = _messaging_io(req_obj, verbose, log)

    if context in catalog.AUTOMSG_CONTEXTS:
        result = mio.autoMsg([deposition_id], p_tmpltType=context, p_isEmdbEntry=_is_em(exp_method), p_sender=annotator)
        info = (result or {}).get(deposition_id) or {}
        if str(info.get("success") or "").lower() != "true":
            raise ValueError(info.get("append_msg") or "Failed to send message.")
        return "sent %s" % row["label"]

    if context in catalog.HOLD_EXTENSION_CONTEXTS:
        months = catalog.HOLD_EXTENSION_CONTEXTS[context]
        hold_date = ""
        try:
            from wwpdb.apps.console.console import status_ops

            _du, file_path = status_ops.fetch_model(req_obj, deposition_id, verbose, log)
            info, em = status_ops.read_entry_info(file_path, verbose, log)
            hold_date = str(info.get("hold_coord_date") or em.get("em_map_hold_date") or "").strip()
        except Exception:  # noqa: BLE001
            hold_date = ""
        if not hold_date:
            raise ValueError("No hold date on the model; cannot send an extension letter.")
        if not mio.sendHoldExtensionNotice(deposition_id, months, hold_date, annotator):  # pylint: disable=no-member
            raise ValueError("Failed to send extension message.")
        return "sent %s" % row["label"]

    # modelFileData.db is the first entry opened in this console session.
    # Validation, default, withdrawn, and system-unlocked read this deposition's own model.
    mio.loadDepositionModel(deposition_id)
    template_dict = {"identifier": deposition_id}
    mio.getMsgTmpltDataItems(template_dict)
    starter = mio.getStarterMsgBody()
    template_dict["starter_msg_body"] = starter if starter is not None else ""
    acc = template_dict.get("accession_ids") or deposition_id
    em_entry, map_only = _mark_em_request(req_obj, template_dict)
    sent_label = row["label"]
    attach = True
    try:
        if context == "vldtn":
            file_refs = list(mio.checkAvailFiles(deposition_id) or [])
            # Map-only AUTH uses the Communication "EM Map-Only Post-Annotation"
            # letter (context maponly-authstatus-em), not the model validation letter.
            if em_entry and map_only:
                body = MessagingTemplates.msgTmplt_mapOnly_authStatus_em % template_dict
                subject = "Annotation of your %s" % acc
                context = "maponly-authstatus-em"
                sent_label = "EM Map-Only Post-Annotation"
                file_refs = _without_model_files(file_refs)
            else:
                body = MessagingTemplates.msgTmplt_vldtn % template_dict
                files_bit = "Processed files" if map_only else "Validation report and processed files"
                subject = "%s - %s are ready for your review" % (acc, files_bit)
        elif context == "default":
            tmpl = MessagingTemplates.msgTmplt_default_em if em_entry else MessagingTemplates.msgTmplt_default
            body = tmpl % template_dict
            subject = "Communication regarding %s" % acc
            file_refs = []
            attach = False
        elif context == "withdrawn":
            if em_entry and map_only:
                tmpl = MessagingTemplates.msgTmplt_withdrawn_em_map_only
            elif em_entry:
                tmpl = MessagingTemplates.msgTmplt_withdrawn_em
            else:
                tmpl = MessagingTemplates.msgTmplt_withdrawn
            body = tmpl % template_dict
            has_have = template_dict.get("has_have") or "has "
            subject = "%s %sbeen withdrawn" % (acc, has_have)
            file_refs = mio.checkAvailFiles(deposition_id)
        elif context == "system-unlocked":
            status_code = str(template_dict.get("status_code") or "")
            pdb_id = str(template_dict.get("pdb_id") or "")
            if status_code == "REL" and pdb_id != "[PDBID NOT AVAIL]":
                tmpl = MessagingTemplates.msgTmplt_systemUnlockedPostRel
            elif em_entry:
                tmpl = MessagingTemplates.msgTmplt_systemUnlocked_em
            else:
                tmpl = MessagingTemplates.msgTmplt_systemUnlocked
            body = tmpl % template_dict
            subject = "System Unlocked"
            file_refs = []
            attach = False
        else:
            raise ValueError("Choose a Communication template.")
    except KeyError as exc:
        raise ValueError("Could not fill Communication template (missing %s)." % (exc,))  # pylint: disable=raise-missing-from
    if not attach:
        file_refs = []
    message_dict = {
        "deposition_data_set_id": deposition_id,
        "sender": annotator,
        "context_type": context,
        "context_value": None,
        "message_subject": subject,
        "message_text": body,
        "send_status": "Y",
        "message_type": "text",
    }
    msg_obj = AutoMessage(message_dict, file_refs or [], verbose, log)
    _process(mio, msg_obj)
    return "sent %s" % sent_label


def add_internal_note(req_obj, deposition_id, annotator, extra, verbose=False, log=sys.stderr):
    from wwpdb.apps.msgmodule.models.Message import Note

    subject = str((extra or {}).get("note_subject") or "").strip()
    body = str((extra or {}).get("note_body") or "").strip()
    if not subject or not body:
        raise ValueError("Enter a note subject and body.")
    site_id = str(req_obj.getValue("WWPDB_SITE_ID") or "")
    exp_method = _exp_method(site_id, deposition_id, verbose, log)
    _prepare_req(req_obj, deposition_id, annotator, exp_method)
    req_obj.setValue("content_type", "notes")
    mio = _messaging_io(req_obj, verbose, log)
    message_dict = {
        "deposition_data_set_id": deposition_id,
        "sender": annotator,
        "context_type": "note",
        "context_value": None,
        "message_subject": subject,
        "message_text": body,
        "send_status": "Y",
        "message_type": "text",
        "message_state": "livemsg",
    }
    note = Note(message_dict, [], verbose, log)
    _process(mio, note)
    parts = ["note added"]
    if _truthy((extra or {}).get("enable_notes_flag")):
        # Same as Communication after Send: turn the WFM notes star on for this entry.
        flag_extra = {"notes_flag": "enable"}
        parts.append(set_notes_flag(req_obj, deposition_id, annotator, flag_extra, verbose=verbose, log=log))
    return "; ".join(parts)


def _truthy(raw):
    return str(raw or "").strip().lower() in ("1", "yes", "true", "on", "enable")


def _notes_flag_path(req_obj, deposition_id, verbose, log, subtype=""):
    from wwpdb.io.locator.PathInfo import PathInfo

    site_id = str(req_obj.getValue("WWPDB_SITE_ID") or "")
    session_path = req_obj.getSessionPath()
    pI = PathInfo(siteId=site_id, sessionPath=session_path, verbose=verbose, log=log)
    archive_pth = pI.getArchivePath(deposition_id)
    suffix = "_" + subtype.upper() if subtype else ""
    return os.path.join(archive_pth, "NOTES_FLAGGING_STATUS" + suffix)


def _read_notes_flag_file(path, default="true"):
    if not os.access(path, os.R_OK):
        return default
    fp = open(path, "r")
    try:
        return (fp.read() or "").strip().lower() or default
    finally:
        fp.close()


def _write_notes_flag_file(path, wanted, deposition_id):
    dest_dir = os.path.dirname(path)
    if dest_dir and not os.path.isdir(dest_dir):
        raise ValueError("Archive path not found for %s." % deposition_id)
    fp = open(path, "w")
    try:
        fp.write("%s\n" % wanted)
    finally:
        fp.close()


def _aggregate_notify_flags(mio, notes_flagging_active, bmrb_flagging_active):
    """Rebuild deposition.notify the same way MessagingWebApp._checkGlobalMsgStatus does.

    Flags: N=unread, T=todo, R=release, A=approval, *=annotator notes (when flagging on), B=BMRB notes.
    """
    new_msgs = "" if mio.areAllMsgsRead() else "N"
    need_action = "" if mio.areAllMsgsActioned() else "T"
    for_release = "R" if mio.anyReleaseFlags() else ""
    approval = "A" if mio.anyUnactionApprovalWithoutCorrection() else ""
    _any_notes, annot_notes, bmrb_notes, _num = mio.anyNotesExist()
    notes_star = "*" if annot_notes and notes_flagging_active else ""
    aggregate = new_msgs + need_action + for_release + approval + notes_star
    if bmrb_notes and bmrb_flagging_active:
        aggregate += "B"
    return aggregate


def _sync_wf_notify(req_obj, deposition_id, notes_flagging_active, verbose, log):
    """Update deposition.notify from live message/notes state (Communication check_global_msg_status)."""
    from wwpdb.apps.workmanager.db_access.StatusDbApi import StatusDbApi

    site_id = str(req_obj.getValue("WWPDB_SITE_ID") or "")
    exp_method = _exp_method(site_id, deposition_id, verbose, log)
    annotator = str(req_obj.getValue("annotator") or req_obj.getValue("sender") or "")
    _prepare_req(req_obj, deposition_id, annotator, exp_method)
    mio = _messaging_io(req_obj, verbose, log)
    bmrb_path = _notes_flag_path(req_obj, deposition_id, verbose, log, subtype="bmrb")
    bmrb_active = _read_notes_flag_file(bmrb_path, default="true") == "true"
    notify = _aggregate_notify_flags(mio, notes_flagging_active, bmrb_active)
    sdb = StatusDbApi(siteId=site_id, verbose=verbose, log=log)
    sdb.runUpdate(
        table="deposition",
        where={"dep_set_id": str(deposition_id).upper()},
        data={"notify": notify},
    )
    return notify


def set_notes_flag(req_obj, deposition_id, annotator, extra, verbose=False, log=sys.stderr):  # pylint: disable=unused-argument
    wanted = catalog.validate_notes_flag((extra or {}).get("notes_flag"))
    path = _notes_flag_path(req_obj, deposition_id, verbose, log)
    current = _read_notes_flag_file(path, default="")
    # Always write + rebuild notify. Communication creates NOTES_FLAGGING_STATUS as
    # "true" on first open, so a naive "already on" skip left dep_notify without '*'
    # for entries that already had received messages (opened in Communication before).
    _write_notes_flag_file(path, wanted, deposition_id)
    _sync_wf_notify(req_obj, deposition_id, wanted == "true", verbose, log)
    if current == wanted:
        return "notes flag already %s (WFM notify synced)" % ("on" if wanted == "true" else "off")
    return "notes flag %s" % ("enabled" if wanted == "true" else "disabled")
