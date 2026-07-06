#!/usr/bin/env python3
"""Safari Share Sheet -> GitHub Issue. Repo + Token sind editierbare Felder im Shortcut."""

import plistlib
import subprocess
import uuid
from pathlib import Path

PROJECT_DIR = Path(__file__).parent
OUT_DIR = PROJECT_DIR / "output"
OUT_DIR.mkdir(exist_ok=True)

NAME = "GitHub Issue erstellen"
VERSION = "v14"
UNSIGNED = OUT_DIR / f"{NAME}_unsigned.shortcut"
SIGNED = OUT_DIR / f"{NAME}.shortcut"

PLACEHOLDER = "￼"


def uid():
    return str(uuid.uuid4()).upper()


def ext_input():
    return {"Value": {"Type": "ExtensionInput"}, "WFSerializationType": "WFTextTokenAttachment"}


def action_ref(out_uuid, name):
    return {
        "Value": {"OutputUUID": out_uuid, "Type": "ActionOutput", "OutputName": name},
        "WFSerializationType": "WFTextTokenAttachment",
    }


def wf_text(s):
    return {"Value": {"string": s, "attachmentsByRange": {}}, "WFSerializationType": "WFTextTokenString"}


def wf_text_with_vars(parts):
    s, attachments = "", {}
    for part in parts:
        if isinstance(part, str):
            s += part
        else:
            val = part["Value"]
            pos = len(s)
            s += PLACEHOLDER
            attachments[f"{{{pos}, 1}}"] = {k: val[k] for k in val}
    return {"Value": {"string": s, "attachmentsByRange": attachments}, "WFSerializationType": "WFTextTokenString"}


def dict_str(key, value_token):
    return {"WFItemType": 0, "WFKey": wf_text(key), "WFValue": value_token}


def dict_array(key, strings):
    # "Value" is the array directly -- NOT nested under a "WFArrayParameterValueItems"
    # key. That wrong nesting (copied from an unverified reference) crashed the
    # Shortcuts app itself on save with "attempt to insert nil object" deep in
    # WFDictionaryParameterKeyValuePair serializedRepresentation.
    return {
        "WFItemType": 2,
        "WFKey": wf_text(key),
        "WFValue": {
            "Value": [
                {"WFItemType": 0, "WFValue": wf_text(s)} for s in strings
            ],
            "WFSerializationType": "WFArrayParameterState",
        },
    }


def cond_var(token):
    """Wraps a variable/action-output token for use as a conditional's WFInput.
    The is.workflow.actions.conditional action needs this extra Type=Variable
    wrapper -- a bare WFTextTokenAttachment (fine everywhere else) silently
    fails the condition check at runtime."""
    return {"Type": "Variable", "Variable": token}


# UUIDs
comment_uuid = uid()
token_uuid = uid()
repo_uuid = uid()
title_uuid = uid()
ask_note_uuid = uid()
body_uuid = uid()
dict_uuid = uid()
http_uuid = uid()
issuenum_uuid = uid()
link_uuid = uid()
errmsg_uuid = uid()
if_uuid = uid()
else_uuid = uid()
end_uuid = uid()
group_id = uid()
notif_uuid = uid()
alert_uuid = uid()

actions = [
    # 0. Hinweis + Versionsmarker (bei jeder Aenderung hochzaehlen, damit sichtbar
    #    ist ob die aktuelle Version installiert ist).
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.comment",
        "WFWorkflowActionParameters": {
            "UUID": comment_uuid,
            "WFCommentActionText": (
                f"[{VERSION}] Konfiguration: die beiden Textfelder unten mit deinem "
                "GitHub Personal Access Token und dem Ziel-Repo (owner/repo) befuellen."
            ),
        },
    },
    # 1. GitHub PAT (editierbar).
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.gettext",
        "WFWorkflowActionParameters": {
            "UUID": token_uuid,
            "WFTextActionText": wf_text("ghp_DEIN_TOKEN_HIER"),
            "CustomOutputName": "GitHub PAT",
        },
    },
    # 2. Ziel-Repo (editierbar, Format owner/repo).
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.gettext",
        "WFWorkflowActionParameters": {
            "UUID": repo_uuid,
            "WFTextActionText": wf_text("owner/repo"),
            "CustomOutputName": "GitHub Repo",
        },
    },
    # 3. Seitentitel ueber die generische "Namen abrufen"-Action (funktioniert fuer
    #    jeden Input-Typ inkl. Safari-Webseite, keine Content-Item-Property noetig).
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.getitemname",
        "WFWorkflowActionParameters": {
            "UUID": title_uuid,
            "WFInput": ext_input(),
            "CustomOutputName": "Seitentitel",
        },
    },
    # 4. Optionaler Kommentar.
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.ask",
        "WFWorkflowActionParameters": {
            "UUID": ask_note_uuid,
            "WFAskActionPrompt": "Kommentar zum Issue (optional)",
            "WFAskActionDefaultAnswer": wf_text(""),
            "WFInputType": "Text",
            "CustomOutputName": "Kommentar",
        },
    },
    # 5. Issue-Body aus Kommentar + Link zusammensetzen. Die Safari-Seite wird
    #    direkt eingebettet (kein getvalueforkey/detect.dictionary/properties.*
    #    noetig) -- Shortcuts wandelt einen WFSafariWebPageContentItem-Token bei
    #    Text-Einbettung automatisch in seine URL um. Real-Device-verifiziert.
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.gettext",
        "WFWorkflowActionParameters": {
            "UUID": body_uuid,
            "WFTextActionText": wf_text_with_vars([
                action_ref(ask_note_uuid, "Kommentar"),
                "\n\n",
                ext_input(),
            ]),
            "CustomOutputName": "Issue Body",
        },
    },
    # 7. JSON-Payload fuer die GitHub API.
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.dictionary",
        "WFWorkflowActionParameters": {
            "UUID": dict_uuid,
            "WFItems": {
                "Value": {
                    "WFDictionaryFieldValueItems": [
                        dict_str("title", action_ref(title_uuid, "Seitentitel")),
                        dict_str("body", action_ref(body_uuid, "Issue Body")),
                        dict_array("labels", ["capture"]),
                    ]
                },
                "WFSerializationType": "WFDictionaryFieldValue",
            },
            "CustomOutputName": "Issue",
        },
    },
    # 8. POST an die GitHub REST API.
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
        "WFWorkflowActionParameters": {
            "UUID": http_uuid,
            "WFURL": wf_text_with_vars([
                "https://api.github.com/repos/",
                action_ref(repo_uuid, "GitHub Repo"),
                "/issues",
            ]),
            "WFHTTPMethod": "POST",
            "WFHTTPHeaders": {
                "Value": {
                    "WFDictionaryFieldValueItems": [
                        dict_str("Authorization", wf_text_with_vars([
                            "token ", action_ref(token_uuid, "GitHub PAT"),
                        ])),
                        dict_str("Content-Type", wf_text("application/json")),
                        dict_str("Accept", wf_text("application/vnd.github+json")),
                        dict_str("X-GitHub-Api-Version", wf_text("2022-11-28")),
                    ]
                },
                "WFSerializationType": "WFDictionaryFieldValue",
            },
            "WFHTTPBodyType": "File",
            "WFRequestVariable": action_ref(dict_uuid, "Issue"),
            "CustomOutputName": "Response",
        },
    },
    # 9. "number" aus der Antwort holen -- ist bei jedem erfolgreich angelegten
    #    Issue garantiert vorhanden (im Gegensatz zu html_url, das sich als
    #    unzuverlaessig extrahierbar herausgestellt hat).
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.getvalueforkey",
        "WFWorkflowActionParameters": {
            "UUID": issuenum_uuid,
            "WFInput": action_ref(http_uuid, "Response"),
            "WFDictionaryKey": "number",
            "WFGetDictionaryValueType": "Value",
            "CustomOutputName": "Issue Nummer",
        },
    },
    # 10. Erfolg -> Notification mit Link, sonst -> Fehler-Alert mit Rohantwort.
    #     WFCondition muss ein Integer sein (100 = "Has Any Value"), nicht der
    #     String -- und WFInput braucht hier zusaetzlich den Type=Variable-Wrapper.
    #     Beides ist beim generischen WFInput ueberall sonst falsch/unnoetig,
    #     aber bei is.workflow.actions.conditional Pflicht (sonst wird die
    #     Bedingung beim Import stillschweigend als false ausgewertet).
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
        "WFWorkflowActionParameters": {
            "UUID": if_uuid,
            "GroupingIdentifier": group_id,
            "WFControlFlowMode": 0,
            "WFCondition": 100,
            "WFInput": cond_var(action_ref(issuenum_uuid, "Issue Nummer")),
        },
    },
    # Link selbst zusammenbauen statt aus der Antwort zu extrahieren.
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.gettext",
        "WFWorkflowActionParameters": {
            "UUID": link_uuid,
            "WFTextActionText": wf_text_with_vars([
                "https://github.com/", action_ref(repo_uuid, "GitHub Repo"),
                "/issues/", action_ref(issuenum_uuid, "Issue Nummer"),
            ]),
            "CustomOutputName": "Issue Link",
        },
    },
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.notification",
        "WFWorkflowActionParameters": {
            "UUID": notif_uuid,
            "WFNotificationActionTitle": f"GitHub Issue erstellt [{VERSION}]",
            "WFNotificationActionBody": wf_text_with_vars([
                action_ref(link_uuid, "Issue Link"),
            ]),
            "WFNotificationActionSound": True,
        },
    },
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
        "WFWorkflowActionParameters": {
            "UUID": else_uuid,
            "GroupingIdentifier": group_id,
            "WFControlFlowMode": 1,
        },
    },
    # Aussagekraeftige Fehlermeldung statt der rohen JSON-Antwort: GitHub liefert
    # bei Validierungsfehlern (z.B. fehlendes Label "capture") ein "message"-Feld
    # wie "Validation Failed" -- dazu einen konkreten Hinweis, was zu tun ist.
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.getvalueforkey",
        "WFWorkflowActionParameters": {
            "UUID": errmsg_uuid,
            "WFInput": action_ref(http_uuid, "Response"),
            "WFDictionaryKey": "message",
            "WFGetDictionaryValueType": "Value",
            "CustomOutputName": "Fehlermeldung",
        },
    },
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.alert",
        "WFWorkflowActionParameters": {
            "UUID": alert_uuid,
            "WFAlertActionTitle": "Fehler beim Erstellen des Issues",
            "WFAlertActionMessage": wf_text_with_vars([
                "GitHub: ", action_ref(errmsg_uuid, "Fehlermeldung"),
                "\n\nFalls das Label \"capture\" im Ziel-Repo noch nicht existiert: "
                "unter Issues → Labels → New label anlegen.",
            ]),
            "WFAlertActionCancelButtonShown": False,
        },
    },
    {
        "WFWorkflowActionIdentifier": "is.workflow.actions.conditional",
        "WFWorkflowActionParameters": {
            "UUID": end_uuid,
            "GroupingIdentifier": group_id,
            "WFControlFlowMode": 2,
        },
    },
]

shortcut = {
    "WFWorkflowClientVersion": "2700.0.4",
    "WFWorkflowMinimumClientVersion": 900,
    "WFWorkflowMinimumClientVersionString": "900",
    "WFWorkflowHasOutputFallback": False,
    "WFWorkflowHasShortcutInputVariables": True,
    # Glyph 59708 "uploadArrow" ist Apples eigenes Share-Pfeil-Symbol, dessen
    # offizielle Synonymliste explizit auch "push" enthaelt (git push) -- der
    # naechstliegende Single-Icon-Treffer fuer "Share -> GitHub", da das
    # .shortcut-Format kein Compositing zweier Icons erlaubt. Grau (255) als
    # neutraler, GitHub-naher Farbton.
    "WFWorkflowIcon": {
        "WFWorkflowIconGlyphNumber": 59708,
        "WFWorkflowIconStartColor": 255,
    },
    "WFWorkflowInputContentItemClasses": ["WFSafariWebPageContentItem", "WFURLContentItem"],
    "WFWorkflowOutputContentItemClasses": [],
    "WFWorkflowTypes": ["WFWorkflowTypeActionExtension"],
    "WFWorkflowImportQuestions": [],
    "WFWorkflowActions": actions,
}

with open(UNSIGNED, "wb") as f:
    plistlib.dump(shortcut, f, fmt=plistlib.FMT_BINARY)

print("Signing ...")
result = subprocess.run(
    ["shortcuts", "sign", "--mode", "anyone", "--input", str(UNSIGNED), "--output", str(SIGNED)],
    capture_output=True, text=True,
)
UNSIGNED.unlink(missing_ok=True)

if result.returncode != 0:
    print(f"Signing failed:\n{result.stderr}")
    raise SystemExit(1)

print(f"OK: {SIGNED}")
