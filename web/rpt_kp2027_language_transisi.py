"""Private candidates for KP2027 language RPT, independent of the RPH banks."""
import json
from base64 import b64decode
from hashlib import sha256
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from web.kp2027_pj_private_web import _settings, _headers, NoRedirects

PINS = {
    "iban_sk": {
        "docx": [
            "eb73858b047713ddbb3da4c6331fb51a54806104b868e1f909ebb1b4151fe933",
            75900
        ],
        "pdf": [
            "d9874ea8325881b0fdb8e5cd2bd3c1d98fb22110c4906355c3f81d947b388759",
            431213
        ]
    },
    "tamil_sk": {
        "docx": [
            "6f1c07e98f9bc1b31f234fd1a64a48c30fe9ddd7199823ede0bb9b718d190c5a",
            74844
        ],
        "pdf": [
            "4050e399808ce7d7ec37b6d808b1dd2753243cf8e769ce57f52d647660fcbf20",
            419958
        ]
    }
}
TABLE = "kp2027_language_transisi_private_rpt"


def candidate(config, subject, fmt, *, opener=None):
    """Return the exact approved asset or None; never change the legacy gate."""
    if subject not in PINS or fmt not in PINS[subject]:
        return None
    pins = PINS[subject]
    client = opener or build_opener(NoRedirects()).open

    def fetch(asset_format=None):
        query = dict(subject="eq." + subject, release_state="eq.approved",
                     select="format,sha256", limit="3")
        cap = 2048
        if asset_format:
            query.update(format="eq." + asset_format, select="format,sha256,payload_b64", limit="2")
            cap += 4 * ((pins[asset_format][1] + 2) // 3)
        req = Request(base + "/rest/v1/" + TABLE + "?" + urlencode(query), headers=_headers(key))
        with client(req, timeout=6) as response:
            if response.status != 200:
                raise ValueError("Private candidate unavailable")
            raw = response.read(cap + 1)
        if len(raw) > cap:
            raise ValueError("Candidate exceeds the pinned byte limit")
        rows = json.loads(raw)
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise ValueError("Invalid candidate inventory")
        return rows

    try:
        base, key = _settings(config)
        rows = fetch()
        if len(rows) != 2 or {row.get("format"):row.get("sha256") for row in rows} != {k:v[0] for k,v in pins.items()}:
            return None
        row, = fetch(fmt)
        digest, count = pins[fmt]
        if row.get("format") != fmt or row.get("sha256") != digest:
            return None
        data = b64decode(row["payload_b64"], validate=True)
        prefix = b"%PDF-" if fmt == "pdf" else b"PK\x03\x04"
        return data if len(data) == count and data.startswith(prefix) and sha256(data).hexdigest() == digest else None
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return None
