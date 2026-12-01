"""Staging registry for the additional Year 1 combined A/B RPTs.

This registry is deliberately separate from the approved production bundle.
Do not expose a subject until its content, cover personalization and download
checks are approved and its immutable bundle is installed.
"""
from types import MappingProxyType

SUBJECTS = MappingProxyType({
    "bahasa_inggeris_sk": (151, 150),
    "bahasa_arab": (113, 113),
    "pendidikan_islam": (113, 113),
    "pendidikan_moral": (113, 113),
})
DRIVE_QA_FILE_ID = "1mRHbe9N1cCUjIUgu76-R6utxMaiI5Uai"
RELEASE_STATUS = "HOLD"

def registered(subject):
    return subject in SUBJECTS

def ready(subject):
    # Fail closed until an approved immutable bundle and tests are available.
    return False
