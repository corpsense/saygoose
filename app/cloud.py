"""Only explicit cloud configurations reach these methods."""

from functools import lru_cache

import pywintypes
import win32cred

KEY = "FlowVoice/OpenAI"


def key():
    try:
        return win32cred.CredRead(KEY, win32cred.CRED_TYPE_GENERIC)["CredentialBlob"].decode(
            "utf-16-le"
        )
    except pywintypes.error as e:
        if e.winerror != 1168:
            raise
        return ""


def set_key(value):
    if value:
        win32cred.CredWrite(
            dict(
                Type=win32cred.CRED_TYPE_GENERIC,
                TargetName=KEY,
                UserName="Flow",
                CredentialBlob=value,
                Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE,
            )
        )
    elif key():
        win32cred.CredDelete(KEY, win32cred.CRED_TYPE_GENERIC)


@lru_cache(maxsize=1)
def client():
    import httpx2 as http

    return http.Client(base_url="https://api.openai.com/v1/", timeout=20, follow_redirects=False)


def _check_cancel(cancel):
    if cancel is not None and cancel.is_set():
        raise InterruptedError


def post(cfg, endpoint, *, cancel=None, **kwargs):
    if cfg.get("local") is not False or cfg.get("private"):
        raise PermissionError("Только локальный режим")
    _check_cancel(cancel)
    token = key()
    _check_cancel(cancel)
    if not token:
        raise ValueError("Добавьте ключ OpenAI")
    http_client = client()
    # Reading credentials and creating the HTTP client can both block. Check
    # once again at dispatch. A request already handed to HTTP cannot be recalled.
    _check_cancel(cancel)
    r = http_client.post(endpoint, headers={"Authorization": "Bearer " + token}, **kwargs)
    r.raise_for_status()
    return r.json()


def recognize(cfg, data, *, cancel=None):
    if cfg["engine"] != "openai":
        raise PermissionError()
    fields = {"model": cfg["cloud_model"]}
    if cfg["language"] != "auto":
        fields["language"] = cfg["language"]
    return post(
        cfg, "audio/transcriptions", cancel=cancel, data=fields,
        files={"file": ("speech.wav", data, "audio/wav")}
    )["text"].strip()


def edit(cfg, prompt, text, *, cancel=None):
    if cfg["edit"] != "openai":
        raise PermissionError()
    data = {
        "model": cfg["chat_model"],
        "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": text}],
    }
    return post(cfg, "chat/completions", cancel=cancel, json=data, timeout=8)["choices"][0]["message"][
        "content"
    ].strip()
