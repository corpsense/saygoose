"""Only explicit cloud configurations reach these methods."""

from functools import lru_cache

import httpx2 as http
import win32cred

KEY = "FlowVoice/OpenAI"


def key():
    try:
        return win32cred.CredRead(KEY, win32cred.CRED_TYPE_GENERIC)["CredentialBlob"].decode(
            "utf-16-le"
        )
    except win32cred.error as e:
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
                CredentialBlob=value.encode("utf-16-le"),
                Persist=win32cred.CRED_PERSIST_LOCAL_MACHINE,
            )
        )
    elif key():
        win32cred.CredDelete(KEY, win32cred.CRED_TYPE_GENERIC)


@lru_cache(maxsize=1)
def client():
    return http.Client(base_url="https://api.openai.com/v1/", timeout=20, follow_redirects=False)


def post(cfg, endpoint, **kwargs):
    if cfg["local"]:
        raise PermissionError("Только локальный режим")
    token = key()
    if not token:
        raise ValueError("Добавьте ключ OpenAI")
    r = client().post(endpoint, headers={"Authorization": "Bearer " + token}, **kwargs)
    r.raise_for_status()
    return r.json()


def recognize(cfg, data):
    if cfg["engine"] != "openai":
        raise PermissionError()
    fields = {"model": cfg["cloud_model"]}
    if cfg["language"] != "auto":
        fields["language"] = cfg["language"]
    return post(
        cfg, "audio/transcriptions", data=fields, files={"file": ("speech.wav", data, "audio/wav")}
    )["text"].strip()


def edit(cfg, prompt, text):
    if cfg["edit"] != "openai":
        raise PermissionError()
    data = {
        "model": cfg["chat_model"],
        "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": text}],
    }
    return post(cfg, "chat/completions", json=data, timeout=8)["choices"][0]["message"][
        "content"
    ].strip()
