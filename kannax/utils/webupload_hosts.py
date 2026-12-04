"""Uploads para hosts de arquivos que não exigem chave de API.

Funções puras (sem importar kannax) para poderem ser testadas sem o bot.
"""

import re
from pathlib import Path

import requests

_UA = {"User-Agent": "Mozilla/5.0 (compatible; KannaX webupload)"}

HOSTS = ("pomf2", "tmpfiles", "filebin", "gofile")


def _name(path: str) -> str:
    return Path(path).name or "upload"


def upload_pomf2(path: str) -> str:
    with open(path, "rb") as stream:
        resp = requests.post(
            "https://pomf2.lain.la/upload.php",
            files={"files[]": (_name(path), stream)},
            headers=_UA,
            timeout=60,
        )
    resp.raise_for_status()
    return resp.json()["files"][0]["url"]


def upload_tmpfiles(path: str) -> str:
    with open(path, "rb") as stream:
        resp = requests.post(
            "https://tmpfiles.org/api/v1/upload",
            files={"file": (_name(path), stream)},
            headers=_UA,
            timeout=60,
        )
    resp.raise_for_status()
    page = resp.json()["data"]["url"]
    html = requests.get(page, headers=_UA, timeout=30).text
    match = re.search(r'href="(?:https://tmpfiles\.org)?(/dl/[^"]+)"', html)
    return f"https://tmpfiles.org{match.group(1)}" if match else page


def upload_filebin(path: str) -> str:
    with open(path, "rb") as stream:
        resp = requests.post(
            "https://filebin.net/",
            data=stream,
            headers={**_UA, "filename": _name(path)},
            timeout=60,
        )
    resp.raise_for_status()
    bin_id = resp.json()["bin"]["id"]
    return f"https://filebin.net/{bin_id}/{_name(path)}"


def upload_gofile(path: str) -> str:
    account = requests.post(
        "https://api.gofile.io/accounts", headers=_UA, timeout=30
    ).json()
    token = account["data"]["token"]
    servers = requests.get(
        "https://api.gofile.io/servers", headers=_UA, timeout=30
    ).json()
    server = servers["data"]["servers"][0]["name"]
    headers = {**_UA, "Authorization": f"Bearer {token}"}
    with open(path, "rb") as stream:
        resp = requests.post(
            f"https://{server}.gofile.io/contents/uploadfile",
            files={"file": (_name(path), stream)},
            headers=headers,
            timeout=120,
        )
    resp.raise_for_status()
    data = resp.json()["data"]
    return data.get("downloadPage") or f"https://gofile.io/d/{data['parentFolderCode']}"


_UPLOADERS = {
    "pomf2": upload_pomf2,
    "tmpfiles": upload_tmpfiles,
    "filebin": upload_filebin,
    "gofile": upload_gofile,
}


def upload_file(host: str, path: str) -> str:
    """Faz o upload e devolve o link; levanta ValueError para host inválido."""
    try:
        uploader = _UPLOADERS[host]
    except KeyError:
        raise ValueError(f"host inválido: {host}") from None
    return uploader(path)
