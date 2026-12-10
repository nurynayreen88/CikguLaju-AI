"""Read-only, private Google Drive source for the approved PJ SK T1 edition."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from time import monotonic
import json
import re

SOURCE = Path('/etc/secrets/cikgulaju-pj-drive.json')
SCOPE = 'https://www.googleapis.com/auth/drive.readonly'
TOKEN_URI = 'https://oauth2.googleapis.com/token'
PINS = {
    'rph': (8242681, 'bbf05a903c7c597a0e4e6afed37f60b5b0e34b86dca44600cfabae45a49c0c2b'),
    'docx': (79374, 'eb0f71c9feba37e08fec222ad20c9efe7184f5f7e8a1496bec5547c08a90edd6'),
    'pdf': (351835, 'ad9e4c6c135a31ef86030c400e5c21975948129024f0e8a4cdf51dbeba8f810d'),
}
ALIASES = ('rph', 'docx', 'pdf')
class Unavailable(ValueError):
    pass

def _config():
    try:
        with SOURCE.open('rb') as f:
            raw = f.read(20_001)
        if len(raw) > 20_000:
            raise ValueError
        cfg = json.loads(raw)
        if cfg.get('enabled') is not True:
            raise ValueError
        ids, account = cfg['files'], cfg['service_account']
        if set(ids) != set(ALIASES) or len(set(ids.values())) != 3:
            raise ValueError
        if any(not isinstance(v, str) or not re.fullmatch(r'[A-Za-z0-9_-]{10,128}',v) for v in ids.values()):
            raise ValueError
        if (account.get('type') != 'service_account' or account.get('token_uri') != TOKEN_URI
            or account.get('universe_domain', 'googleapis.com') != 'googleapis.com'
            or not re.fullmatch(r'[a-zA-Z0-9._-]+@[a-zA-Z0-9._-]+\.iam\.gserviceaccount\.com',account.get('client_email',''))):
            raise ValueError
        # Use only the expected credential fields; never forward custom auth settings.
        account = {k: account[k] for k in ('type','client_email','token_uri','private_key','project_id')}
        return ids, account
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        raise Unavailable('Drive source not configured') from exc

def _download(session, kind, file_id):
    size, digest = PINS[kind]
    url = 'https://www.googleapis.com/drive/v3/files/' + file_id
    with session.get(url, params={'alt':'media','supportsAllDrives':'true'},
                     stream=True, allow_redirects=False, timeout=(4, 12)) as response:
        if response.status_code != 200:
            raise Unavailable('Drive file unavailable')
        data = bytearray()
        for block in response.iter_content(64*1024):
            if len(data)+len(block)>size:
                raise Unavailable('Drive file exceeded pinned size')
            data.extend(block)
    if len(data)!=size or sha256(data).hexdigest()!=digest:
        raise Unavailable('Drive file did not match the approved version')
    return bytes(data)

def _load():
    ids, account = _config()
    try:
        from google.auth.exceptions import GoogleAuthError
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2.service_account import Credentials
        from requests.exceptions import RequestException
    except ImportError as exc:
        raise Unavailable('Drive client unavailable') from exc
    try:
        credentials = Credentials.from_service_account_info(account, scopes=[SCOPE])
        with AuthorizedSession(credentials, refresh_timeout=6) as session:
            return tuple(_download(session, k, ids[k]) for k in ALIASES)
    except (GoogleAuthError, RequestException, OSError, ValueError, TypeError) as exc:
        raise Unavailable('Private Drive source unavailable') from exc

@lru_cache(maxsize=2)
def _recent(_window, _config_stamp):
    try:
        return _load()
    except Unavailable:
        return None

def snapshot():
    try:
        st=SOURCE.stat()
        got = _recent(int(monotonic()//90), (st.st_ino,st.st_mtime_ns,st.st_size))
    except OSError as exc:
        raise Unavailable('Drive source not configured') from exc
    if got is None:
        raise Unavailable('Drive source unavailable')
    return got
