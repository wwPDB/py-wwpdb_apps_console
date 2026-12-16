##
# File:  catalog.py
# Date:  28-Oct-2026
#
# Action ids and Level 2 module choices for the annotator batch console.
##
"""Catalog of console actions. Keep in sync with htdocs/console/js/console.js labels."""

ACTION_ADD_TO_MY_TODO = "add_to_my_todo"
ACTION_REMOVE_FROM_MY_TODO = "remove_from_my_todo"
ACTION_RUN_OR_RESTART_LEVEL2_MODULE = "run_or_restart_level2_module"
ACTION_RELOAD_DATA_FILE = "reload_data_file"
ACTION_EXTEND_HOLD_DATE = "extend_hold_date"
ACTION_SET_AUTH_VALIDATION_LETTER = "set_auth_validation_letter"
ACTION_SEND_TEMPLATE_MESSAGE = "send_template_message"
ACTION_ADD_INTERNAL_NOTE = "add_internal_note"
ACTION_SET_INTERNAL_NOTES_FLAG = "set_internal_notes_flag"
ACTION_ANNMOD_FINISH = "annmod_finish"
ACTION_ANNMOD_ASSIGN_ALL_MONOMERS = "annmod_assign_all_monomers"
ACTION_ANNMOD_ASSIGN_WHOLE_MOLECULE = "annmod_assign_whole_molecule"
ACTION_SEQMOD_SAVE_AND_DONE = "seqmod_save_and_done"
ACTION_TRANSMOD_MERGE_MATCH_AND_FINISH = "transmod_merge_match_and_finish"
ACTION_LIGMOD_ASSIGN_AS_IS = "ligmod_assign_as_is"
ACTION_ALLOW_SUBMIT = "allow_submit"
ACTION_BLOCK_SUBMIT = "block_submit"
ACTION_ALLOW_UPLOAD = "allow_upload"
ACTION_PREVENT_UPLOAD = "prevent_upload"
ACTION_RERUN_DEPWF = "rerun_depwf"
ACTION_MAKE_RELATED_ENTRIES = "make_related_entries"
ACTION_COMPLETE_DEPUI_SUBMISSION = "complete_depui_submission"
ACTION_COMPLETE_DEPUI_SUBMISSION_WITH_CCD = "complete_depui_submission_with_ccd"
ACTION_SUPPRESS_TITLE_AUTHORS = "suppress_title_authors"
ACTION_ACCEPT_ASSEMBLIES = "accept_assemblies"
ACTION_DECLARE_LIGAND_OF_INTEREST = "declare_ligand_of_interest"
ACTION_RESOLVE_LIGAND_MISMATCHES = "resolve_ligand_mismatches"
ACTION_DOWNLOAD_PRELIMINARY_VALIDATION = "download_preliminary_validation"
ACTION_ACCEPT_PRELIMINARY_VALIDATION = "accept_preliminary_validation"
ACTION_ACCEPT_TERMS = "accept_terms"
ACTION_RECALCULATE_DEPUI_PROGRESS = "recalculate_depui_progress"
ACTION_SUBMIT_DEPOSITION = "submit_deposition"

# One job uses the whole id list. Each entry's edit can depend on the others.
SET_LEVEL_ACTION_IDS = frozenset((ACTION_MAKE_RELATED_ENTRIES,))
# Actions whose textarea is "D_id,CCD" pairs (one CCD per deposition).
CCD_PAIR_ACTION_IDS = frozenset(
    (
        ACTION_COMPLETE_DEPUI_SUBMISSION_WITH_CCD,
        ACTION_DECLARE_LIGAND_OF_INTEREST,
    )
)
MAX_RELATED_ENTRIES = 30
EM_CONTENT_TYPES = (
    "other EM volume",
    "consensus EM volume",
    "focused EM volume",
)

IMPLEMENTED_ACTION_IDS = frozenset(
    (
        ACTION_ADD_TO_MY_TODO,
        ACTION_REMOVE_FROM_MY_TODO,
        ACTION_RUN_OR_RESTART_LEVEL2_MODULE,
        ACTION_RELOAD_DATA_FILE,
        ACTION_EXTEND_HOLD_DATE,
        ACTION_SET_AUTH_VALIDATION_LETTER,
        ACTION_SEND_TEMPLATE_MESSAGE,
        ACTION_ADD_INTERNAL_NOTE,
        ACTION_SET_INTERNAL_NOTES_FLAG,
        ACTION_ANNMOD_FINISH,
        ACTION_ANNMOD_ASSIGN_ALL_MONOMERS,
        ACTION_ANNMOD_ASSIGN_WHOLE_MOLECULE,
        ACTION_SEQMOD_SAVE_AND_DONE,
        ACTION_TRANSMOD_MERGE_MATCH_AND_FINISH,
        ACTION_LIGMOD_ASSIGN_AS_IS,
        ACTION_ALLOW_SUBMIT,
        ACTION_BLOCK_SUBMIT,
        ACTION_ALLOW_UPLOAD,
        ACTION_PREVENT_UPLOAD,
        ACTION_RERUN_DEPWF,
        ACTION_MAKE_RELATED_ENTRIES,
        ACTION_COMPLETE_DEPUI_SUBMISSION,
        ACTION_COMPLETE_DEPUI_SUBMISSION_WITH_CCD,
        ACTION_SUPPRESS_TITLE_AUTHORS,
        ACTION_ACCEPT_ASSEMBLIES,
        ACTION_DECLARE_LIGAND_OF_INTEREST,
        ACTION_RESOLVE_LIGAND_MISMATCHES,
        ACTION_DOWNLOAD_PRELIMINARY_VALIDATION,
        ACTION_ACCEPT_PRELIMINARY_VALIDATION,
        ACTION_ACCEPT_TERMS,
        ACTION_RECALCULATE_DEPUI_PROGRESS,
        ACTION_SUBMIT_DEPOSITION,
    )
)

ACTION_LABELS = {
    ACTION_ADD_TO_MY_TODO: "Add to my TO DO",
    ACTION_REMOVE_FROM_MY_TODO: "Remove from my TO DO",
    ACTION_RUN_OR_RESTART_LEVEL2_MODULE: "Run or Restart a module",
    ACTION_RELOAD_DATA_FILE: "Reload data file",
    ACTION_EXTEND_HOLD_DATE: "Extend hold date",
    ACTION_SET_AUTH_VALIDATION_LETTER: "Set to AUTH and send Validation Letter",
    ACTION_SEND_TEMPLATE_MESSAGE: "Send template message",
    ACTION_ADD_INTERNAL_NOTE: "Add internal note",
    ACTION_SET_INTERNAL_NOTES_FLAG: "Enable or disable internal notes",
    ACTION_ANNMOD_FINISH: "Open AnnMod and Finish",
    ACTION_ANNMOD_ASSIGN_ALL_MONOMERS: "Open AnnMod, assign all monomers, and Finish",
    ACTION_ANNMOD_ASSIGN_WHOLE_MOLECULE: "Open AnnMod, assign whole molecule as one assembly, and Finish",
    ACTION_SEQMOD_SAVE_AND_DONE: "Open SeqMod, Save Assignments, and All Done",
    ACTION_TRANSMOD_MERGE_MATCH_AND_FINISH: "Open TransMod, merge MATCH-modified residues, and Finish",
    ACTION_LIGMOD_ASSIGN_AS_IS: "Open LigMod, assign all ligands as is, and Finish",
    ACTION_ALLOW_SUBMIT: "Allow submit",
    ACTION_BLOCK_SUBMIT: "Block submit",
    ACTION_ALLOW_UPLOAD: "Allow upload",
    ACTION_PREVENT_UPLOAD: "Prevent upload",
    ACTION_RERUN_DEPWF: "Rerun depWF",
    ACTION_MAKE_RELATED_ENTRIES: "Make related entries",
    ACTION_COMPLETE_DEPUI_SUBMISSION: "Complete DepUI and submit",
    ACTION_COMPLETE_DEPUI_SUBMISSION_WITH_CCD: "Complete DepUI and submit (with LOI)",
    ACTION_SUPPRESS_TITLE_AUTHORS: "Suppress title and authors",
    ACTION_ACCEPT_ASSEMBLIES: "Accept assemblies",
    ACTION_DECLARE_LIGAND_OF_INTEREST: "Declare ligand of interest",
    ACTION_RESOLVE_LIGAND_MISMATCHES: "Resolve ligand mismatches",
    ACTION_DOWNLOAD_PRELIMINARY_VALIDATION: "Download preliminary validation",
    ACTION_ACCEPT_PRELIMINARY_VALIDATION: "Accept preliminary validation",
    ACTION_ACCEPT_TERMS: "Accept terms and conditions",
    ACTION_RECALCULATE_DEPUI_PROGRESS: "Recalculate DepUI progress",
    ACTION_SUBMIT_DEPOSITION: "Submit deposition",
}

# Communication UI ids (cmps_*) and the context_type stored on the message.
MESSAGE_TEMPLATES = (
    {"id": "cmps_default", "context": "default", "label": "Default"},
    {"id": "cmps_vldtn", "context": "vldtn", "label": "Validation Report"},
    {"id": "cmps_approval-expl", "context": "approval-expl", "label": "Approval Explicit"},
    {"id": "cmps_approval-impl", "context": "approval-impl", "label": "Approval Implicit"},
    {"id": "cmps_reminder", "context": "reminder", "label": "Reminder"},
    {"id": "cmps_extension-3mo", "context": "extension-3mo", "label": "Extension 3 months"},
    {"id": "cmps_extension-6mo", "context": "extension-6mo", "label": "Extension 6 months"},
    {"id": "cmps_release-publ", "context": "release-publ", "label": "Release w/ Publication"},
    {"id": "cmps_release-nopubl", "context": "release-nopubl", "label": "Release w/o Publication"},
    {"id": "cmps_system-unlocked", "context": "system-unlocked", "label": "System Unlocked"},
    {"id": "cmps_withdrawn", "context": "withdrawn", "label": "Withdrawn"},
)

AUTOMSG_CONTEXTS = frozenset(
    ("approval-expl", "approval-impl", "reminder", "release-publ", "release-nopubl")
)
HOLD_EXTENSION_CONTEXTS = {"extension-3mo": "3", "extension-6mo": "6"}

# id -> workflow class_id used in status.communication / wf_class_dict
LEVEL2_MODULES = (
    {"id": "reportmod", "class_id": "ReportMod", "label": "ReportMod", "has_run_ui": False},
    {"id": "transmod", "class_id": "TransMod", "label": "TransMod", "has_run_ui": True},
    {"id": "ligmod", "class_id": "LigMod", "label": "LigMod", "has_run_ui": True},
    {"id": "seqmod", "class_id": "SeqMod", "label": "SeqMod", "has_run_ui": True},
    {"id": "annmod", "class_id": "AnnMod", "label": "AnnMod", "has_run_ui": True},
    {"id": "valmod", "class_id": "ValMod", "label": "ValMod", "has_run_ui": False},
    {"id": "reportmod2", "class_id": "ReportMod2", "label": "ReportMod2", "has_run_ui": False},
    {"id": "statmod", "class_id": "StatMod", "label": "StatMod", "has_run_ui": False},
)

LEVEL2_OPERATIONS = (
    {"id": "run", "label": "Run"},
    {"id": "run_ui", "label": "Run+UI"},
    {"id": "restart", "label": "Restart"},
)


def action_label(action_id):
    return ACTION_LABELS.get(action_id, action_id)


def default_auth_remove_from_todo(site_id):
    """EBI/PDBe sites default the AUTH 'Remove from my TO DO' checkbox on."""
    sid = str(site_id or "").strip().upper()
    return sid.startswith("PDBE")


def level2_module_by_id(module_id):
    wanted = str(module_id or "").strip().lower()
    for row in LEVEL2_MODULES:
        if row["id"] == wanted:
            return row
    return None


def validate_level2_choice(module_id, operation):
    row = level2_module_by_id(module_id)
    op = str(operation or "").strip().lower()
    if not row:
        raise ValueError("Choose a Level 2 module.")
    if op not in ("run", "run_ui", "restart"):
        raise ValueError("Choose Run, Run+UI, or Restart.")
    if op == "run_ui" and not row.get("has_run_ui"):
        raise ValueError("Run+UI is not available for that module. Choose Run or Restart.")
    return row, op


def message_template_by_id(template_id):
    wanted = str(template_id or "").strip()
    if wanted.startswith("cmps_"):
        wanted_ctx = wanted[5:]
    else:
        wanted_ctx = wanted
    for row in MESSAGE_TEMPLATES:
        if row["id"] == wanted or row["context"] == wanted or row["context"] == wanted_ctx:
            return row
    return None


def validate_message_template(template_id):
    row = message_template_by_id(template_id)
    if not row:
        raise ValueError("Choose a Communication template.")
    return row


def validate_hold_months(raw):
    months = str(raw or "").strip()
    if months not in ("3", "6"):
        raise ValueError("Choose 3 or 6 months.")
    return months


def validate_em_content_type(raw):
    val = str(raw or "").strip()
    if not val:
        return EM_CONTENT_TYPES[0]
    if val not in EM_CONTENT_TYPES:
        raise ValueError("Choose an EM content type.")
    return val


def validate_dry_run(raw):
    """True means report only. An empty value is a dry run."""
    val = str(raw or "").strip().lower()
    if val in ("", "1", "yes", "true", "on", "dry_run", "dry-run"):
        return True
    if val in ("0", "no", "false", "off", "write"):
        return False
    raise ValueError("Choose dry run or write.")


def validate_notes_flag(raw):
    val = str(raw or "").strip().lower()
    if val in ("enable", "on", "true", "yes", "1"):
        return "true"
    if val in ("disable", "off", "false", "no", "0"):
        return "false"
    raise ValueError("Choose enable or disable for the notes flag.")


def validate_title_suppression(raw):
    val = str(raw or "").strip().upper()
    if val in ("Y", "YES", "TRUE", "1", "SUPPRESS"):
        return "Y"
    if val in ("N", "NO", "FALSE", "0"):
        return "N"
    raise ValueError("Choose Y or N for title and authors suppression.")
