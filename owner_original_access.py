"""Owner-only original-shell staging adapter. Does not create a legacy session,
does not enable any general member routes, and never grants administrator writes.
Existing owner proof and exact paid scope must be verified on every request.
The original shell reuses the existing explicitly enabled owner pilot.
No additional Render environment variable slots are required. Non-owner
sessions and all other material gates remain closed.
"""
from collections.abc import Mapping
import os
from native_original_access import install
from web_v1_backup_main_owner import COOKIE,TOKEN,enabled,resolve_context,_session_digest,_authorize_digest,revoke_owner
from web_v1_backup_owner_bridge import broker_call

PREFIX="CIKGULAJU_D1_OWNER_ORIGINAL_"
# The existing exact owner pilot is the narrow opt-in. These four defaults
# avoid consuming new provider configuration slots. Explicit 0 overrides;
# every other route remains off, and every request authenticates the owner.
OWNER_PILOT_DEFAULTS=frozenset({"SHELL_ENABLED","CATALOG_ENABLED","MATERIALS_ENABLED","KP2027_ENABLED"})
class OwnerFlags(Mapping):
    """Translate only named route gates, without mutating or enabling global settings."""
    def __init__(self,env):self.env=env
    def __getitem__(self,k):
        if k=="CIKGULAJU_NATIVE_RAKAN_ENABLED":
            return "1" if owner_original_enabled(self.env) else "0"
        if k.startswith("CIKGULAJU_NATIVE_ORIGINAL_"):
            suffix=k.removeprefix("CIKGULAJU_NATIVE_ORIGINAL_")
            return self.env.get(PREFIX+suffix,"1" if suffix in OWNER_PILOT_DEFAULTS else "0")
        return self.env[k]
    def __iter__(self):return iter(self.env)
    def __len__(self):return len(self.env)

def owner_original_enabled(env):
    return enabled(env) and env.get(PREFIX+"SHELL_ENABLED","1")=="1"

def owner_original_context(ticket,env,call=broker_call):
    if not owner_original_enabled(env):return None
    digest=_session_digest(ticket)
    if digest is None:return None
    if not _authorize_digest(digest,env,call,"app-login"):return None
    c=resolve_context(ticket,env,call)
    if c is None or c.get("account_context_verified") is not True or c.get("rakan_pembangun") is not True:return None
    # Exact existing paid download authorization is mandatory as a further guard;
    # no access follows simply because a browser carries an owner cookie.
    if not _authorize_digest(digest,env,call,"rakan-download"):return None
    return {"subject":env["CIKGULAJU_WEB_ADMIN_IDS"].strip(),"rakan_pembangun":True,"scope":"native-read-only"}

def install_owner_original(app,env=os.environ,call=broker_call):
    flags=OwnerFlags(env)
    install(app,lambda ticket,_:owner_original_context(ticket,env,call),
            lambda ticket,_:revoke_owner(ticket,env,call),flags,
            session_cookie=COOKIE,token_pattern=TOKEN,session_same_site="Strict",status_label="Pemilik CikguLaju",ignore_prefixes=("/api/auth/backup-owner",))
