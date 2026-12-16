##
# File:  ops.py
# Date:  28-Oct-2026
##
"""JSON request handlers for /service/console/console_*."""

import sys
import traceback

from wwpdb.apps.console.console import actions, auth, catalog, jobs, related_entries
from wwpdb.apps.workmanager.db_access.StatusDbApi import StatusDbApi
from wwpdb.utils.session.WebRequest import ResponseContent


class ConsoleOps(object):
    def __init__(self, reqObj, session_id, session_path, site_id, verbose=False, log=sys.stderr):
        self.__reqObj = reqObj
        self.__sessionId = session_id
        self.__sessionPath = session_path
        self.__siteId = site_id
        self.__verbose = verbose
        self.__lfh = log

    def _json(self, payload=None, error=None):
        self.__reqObj.setReturnFormat(return_format="json")
        rC = ResponseContent(reqObj=self.__reqObj, verbose=self.__verbose, log=self.__lfh)
        data = payload if payload is not None else {}
        data["sessionid"] = self.__sessionId
        if error:
            rC.setError(errMsg=str(error))
            data["errorflag"] = True
            data["errortext"] = str(error)
        else:
            data["errorflag"] = False
        rC.addDictionaryItems(data)
        return rC

    def _extra_for_action(self, action_id):
        extra = {}
        if action_id == catalog.ACTION_RUN_OR_RESTART_LEVEL2_MODULE:
            module_row, operation = catalog.validate_level2_choice(
                self.__reqObj.getValue("level2_module"),
                self.__reqObj.getValue("level2_operation"),
            )
            extra["level2_module"] = module_row["id"]
            extra["level2_operation"] = operation
            extra["level2_label"] = module_row["label"]
        elif action_id == catalog.ACTION_EXTEND_HOLD_DATE:
            extra["hold_months"] = catalog.validate_hold_months(self.__reqObj.getValue("hold_months"))
            extra["hold_notify"] = str(self.__reqObj.getValue("hold_notify") or "").strip().lower() in ("1", "yes", "true", "on")
        elif action_id == catalog.ACTION_SET_AUTH_VALIDATION_LETTER:
            send = str(self.__reqObj.getValue("send_letter") or "yes").strip().lower()
            extra["send_letter"] = send not in ("0", "no", "false", "off")
            remove_raw = str(self.__reqObj.getValue("remove_from_todo") or "").strip().lower()
            if remove_raw == "":
                extra["remove_from_todo"] = catalog.default_auth_remove_from_todo(self.__siteId)
            else:
                extra["remove_from_todo"] = remove_raw not in ("0", "no", "false", "off")
            parts = ["AUTH + letter" if extra["send_letter"] else "AUTH only"]
            if extra["remove_from_todo"]:
                parts.append("remove from TO DO")
            extra["send_letter_label"] = " · ".join(parts)
        elif action_id == catalog.ACTION_SEND_TEMPLATE_MESSAGE:
            row = catalog.validate_message_template(self.__reqObj.getValue("message_template_id"))
            extra["message_template_id"] = row["id"]
            extra["message_template_label"] = row["label"]
        elif action_id == catalog.ACTION_ADD_INTERNAL_NOTE:
            extra["note_subject"] = str(self.__reqObj.getValue("note_subject") or "").strip()
            extra["note_body"] = str(self.__reqObj.getRawValue("note_body") or "").strip()
            if not extra["note_subject"] or not extra["note_body"]:
                raise ValueError("Enter a note subject and body.")
            # Default on: matches Communication, which turns the WFM notes star on after Send.
            raw_enable = self.__reqObj.getValue("enable_notes_flag")
            if raw_enable is None or str(raw_enable).strip() == "":
                extra["enable_notes_flag"] = True
            else:
                extra["enable_notes_flag"] = str(raw_enable).strip().lower() in ("1", "yes", "true", "on")
        elif action_id == catalog.ACTION_SET_INTERNAL_NOTES_FLAG:
            extra["notes_flag"] = catalog.validate_notes_flag(self.__reqObj.getValue("notes_flag"))
        elif action_id == catalog.ACTION_SUPPRESS_TITLE_AUTHORS:
            extra["title_suppression"] = catalog.validate_title_suppression(
                self.__reqObj.getValue("title_suppression")
            )
            extra["title_suppression_label"] = (
                "Suppress (Y)" if extra["title_suppression"] == "Y" else "Do not suppress (N)"
            )
        elif action_id == catalog.ACTION_MAKE_RELATED_ENTRIES:
            extra["em_content_type"] = catalog.validate_em_content_type(self.__reqObj.getValue("em_content_type"))
            extra["dry_run"] = catalog.validate_dry_run(self.__reqObj.getValue("dry_run"))
            extra["mode_label"] = "Dry run" if extra["dry_run"] else "Write"
        elif action_id == catalog.ACTION_LIGMOD_ASSIGN_AS_IS:
            force_raw = str(self.__reqObj.getValue("force_assign_if_missing") or "").strip().lower()
            extra["force_assign_if_missing"] = force_raw not in ("", "0", "no", "false", "off")
            if extra["force_assign_if_missing"]:
                extra["force_assign_label"] = "force assign if CCD not in match list"
        return extra

    def login(self):
        username = str(self.__reqObj.getValue("username") or "").strip()
        password = str(self.__reqObj.getValue("password") or "")
        if not username or not password:
            return self._json(error="Enter your Work Manager username and password.")
        db = StatusDbApi(siteId=self.__siteId, verbose=self.__verbose, log=self.__lfh)
        user_info = db.Autenticate(username, password)
        if not user_info:
            return self._json(error="Invalid login.")
        if not auth.group_allowed(user_info):
            return self._json(error="This page is for annotators (ANN / LANN).")
        stored = auth.write_auth(self.__sessionPath, user_info)
        return self._json(
            {
                "annotator": stored["annotator"],
                "first_name": stored["first_name"],
                "last_name": stored["last_name"],
                "group_code": stored["group_code"],
                "group_name": stored["group_name"],
                "site_id": self.__siteId,
                "auth_remove_from_todo_default": catalog.default_auth_remove_from_todo(self.__siteId),
            }
        )

    def logout(self):
        auth.clear_auth(self.__sessionPath)
        return self._json({"ok": True})

    def whoami(self):
        try:
            user = auth.require_console_user(self.__sessionPath, self.__reqObj.getValue("annotator"))
        except ValueError as exc:
            return self._json(error=str(exc))
        return self._json(
            {
                "annotator": user["annotator"],
                "first_name": user.get("first_name") or "",
                "last_name": user.get("last_name") or "",
                "group_code": user.get("group_code") or "",
                "group_name": user.get("group_name") or "",
                "site_id": self.__siteId,
                "auth_remove_from_todo_default": catalog.default_auth_remove_from_todo(self.__siteId),
            }
        )

    def _start_make_related(self, user):
        """One job for the whole set. Dry run is the default; write is explicit."""
        try:
            tokens = jobs.parse_entry_tokens(self.__reqObj.getValue("deposition_ids"))
            if len(tokens) < 2:
                raise ValueError("Enter at least two deposition or accession ids.")
            if len(tokens) > catalog.MAX_RELATED_ENTRIES:
                raise ValueError("At most %s ids in one run." % catalog.MAX_RELATED_ENTRIES)
            extra = self._extra_for_action(catalog.ACTION_MAKE_RELATED_ENTRIES)
            lookup = related_entries.SqlDepositionLookup()
            archive = related_entries.PathInfoArchive(
                self.__siteId, self.__sessionPath, verbose=self.__verbose, log=self.__lfh
            )
            plan = related_entries.prepare(tokens, extra["em_content_type"], lookup, archive)
        except ValueError as exc:
            return self._json(error=str(exc))
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc(file=self.__lfh)
            return self._json(error=str(exc) or "Could not prepare related entries.")
        depids = list(plan["deposition_ids"])
        if len(depids) < 2:
            return self._json(error="At least two depositions are required.")
        if len(depids) > catalog.MAX_RELATED_ENTRIES:
            return self._json(error="At most %s depositions in one run." % catalog.MAX_RELATED_ENTRIES)
        extra["citations"] = list(plan["citations"])
        annotator = user["annotator"]
        progress = jobs.new_job(
            self.__sessionPath, catalog.ACTION_MAKE_RELATED_ENTRIES, annotator, depids, extra=extra
        )
        job_id = progress["job_id"]
        mode = "dry run" if extra["dry_run"] else "write"
        title = catalog.action_label(catalog.ACTION_MAKE_RELATED_ENTRIES)
        jobs.append_log(
            self.__sessionPath,
            job_id,
            "Started %s as %s (%s, %s IDs)" % (title, annotator, mode, len(depids)),
        )
        for cite in plan["citations"]:
            cited = "%s %s (%s)" % (cite["db_name"], cite["db_id"], cite["content_type"])
            jobs.append_log(
                self.__sessionPath,
                job_id,
                "%s cited as %s" % (cite["deposition_id"], cited),
            )
        try:
            cancelled = related_entries.apply_plan(
                self.__sessionPath, job_id, plan, extra["dry_run"], archive
            )
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc(file=self.__lfh)
            jobs.finish_job(self.__sessionPath, job_id, status="done", error=str(exc) or "Action failed.")
            return self._json(jobs.load_progress(self.__sessionPath, job_id))
        if cancelled:
            jobs.finish_job(self.__sessionPath, job_id, status="done", error="Cancelled.")
        else:
            jobs.finish_job(self.__sessionPath, job_id, status="done")
        return self._json(jobs.load_progress(self.__sessionPath, job_id))

    def start(self):
        try:
            user = auth.require_console_user(self.__sessionPath, self.__reqObj.getValue("annotator"))
        except ValueError as exc:
            return self._json(error=str(exc))
        action_id = str(self.__reqObj.getValue("action_id") or "").strip()
        if action_id not in catalog.IMPLEMENTED_ACTION_IDS:
            return self._json(error="Unknown or not-yet-implemented action.")
        if action_id in catalog.SET_LEVEL_ACTION_IDS:
            return self._start_make_related(user)
        extra = {}
        try:
            extra = self._extra_for_action(action_id)
            if action_id in catalog.CCD_PAIR_ACTION_IDS:
                pairs = jobs.parse_deposition_ccd_pairs(self.__reqObj.getValue("deposition_ids"))
                if not pairs:
                    raise ValueError("Enter D_id,CCD[,CCD...] pairs (one per line).")
                deposition_ids = [dep for dep, _ccds in pairs]
                extra["ccd_by_deposition"] = {dep: list(ccds) for dep, ccds in pairs}
            else:
                deposition_ids = jobs.parse_deposition_ids(self.__reqObj.getValue("deposition_ids"))
                if not deposition_ids:
                    raise ValueError("No valid deposition IDs (expected D_1234567890).")
        except ValueError as exc:
            return self._json(error=str(exc))
        annotator = user["annotator"]
        progress = jobs.new_job(self.__sessionPath, action_id, annotator, deposition_ids, extra=extra)
        job_id = progress["job_id"]
        jobs.append_log(self.__sessionPath, job_id, "Started %s as %s (%s IDs)" % (catalog.action_label(action_id), annotator, len(deposition_ids)))
        cancelled = False
        for dep_id in deposition_ids:
            if jobs.cancel_requested(self.__sessionPath, job_id):
                cancelled = True
                jobs.append_log(self.__sessionPath, job_id, "Cancel requested; remaining IDs skipped.")
                break
            jobs.set_row(self.__sessionPath, job_id, dep_id, "running")
            jobs.append_log(self.__sessionPath, job_id, "[%s] running" % dep_id)
            try:
                detail = actions.run_action(
                    self.__siteId,
                    action_id,
                    dep_id,
                    annotator,
                    extra,
                    verbose=self.__verbose,
                    log=self.__lfh,
                    req_obj=self.__reqObj,
                )
                jobs.set_row(self.__sessionPath, job_id, dep_id, "ok", "")
                jobs.append_log(self.__sessionPath, job_id, "[%s] OK %s" % (dep_id, detail))
            except Exception as exc:  # noqa: BLE001
                traceback.print_exc(file=self.__lfh)
                err = str(exc) or "Action failed."
                jobs.set_row(self.__sessionPath, job_id, dep_id, "failed", err)
                jobs.append_log(self.__sessionPath, job_id, "[%s] FAILED %s" % (dep_id, err))
        if cancelled:
            jobs.finish_job(self.__sessionPath, job_id, status="done", error="Cancelled.")
        else:
            jobs.finish_job(self.__sessionPath, job_id, status="done")
        return self._json(jobs.load_progress(self.__sessionPath, job_id))

    def status(self):
        try:
            auth.require_console_user(self.__sessionPath, self.__reqObj.getValue("annotator"))
        except ValueError as exc:
            return self._json(error=str(exc))
        job_id = str(self.__reqObj.getValue("job_id") or "").strip()
        progress = jobs.load_progress(self.__sessionPath, job_id)
        if not progress:
            return self._json(error="Job not found.")
        return self._json(progress)

    def cancel(self):
        try:
            auth.require_console_user(self.__sessionPath, self.__reqObj.getValue("annotator"))
        except ValueError as exc:
            return self._json(error=str(exc))
        job_id = str(self.__reqObj.getValue("job_id") or "").strip()
        if not jobs.request_cancel(self.__sessionPath, job_id):
            return self._json(error="Job not found.")
        return self._json({"ok": True, "job_id": job_id})
