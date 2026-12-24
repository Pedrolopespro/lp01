"""Upload the two campaign pages using a Hostinger account rooted at performance."""

import ftplib
import io
import json
import os
import ssl
import time
import urllib.request
import uuid
from pathlib import Path

PUBLIC_BASE = "https://audeagencia.com.br/performance/"
PAGES = {"index.html": "", "privacidade.html": "privacidade.html"}


def load_credentials():
    secret = os.environ.get("HOSTINGER_FTPS", "")
    if not secret:
        raise SystemExit("Configure o secret HOSTINGER_FTPS antes de publicar.")
    try:
        credentials = json.loads(secret)
        return tuple(credentials[key] for key in ("address", "username", "password"))
    except (KeyError, TypeError, ValueError):
        raise SystemExit("HOSTINGER_FTPS precisa de address, username e password.") from None


def fetch_public(path, timeout=12):
    query = f"?deploy-verificacao={uuid.uuid4().hex}"
    request = urllib.request.Request(
        PUBLIC_BASE + path + query, headers={"Cache-Control": "no-cache"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def normalize(content):
    return content.replace(b"\r\n", b"\n").rstrip()


def check_destination(ftp):
    for name, path in PAGES.items():
        remote = io.BytesIO()
        ftp.retrbinary(f"RETR {name}", remote.write)
        if normalize(remote.getvalue()) != normalize(fetch_public(path)):
            raise SystemExit(f"O arquivo {name} na conta FTPS difere da página pública.")


def upload(pages):
    address, username, password = load_credentials()
    with ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=20) as ftp:
        ftp.connect(address, 21)
        # The panel lists the FTP server IP, while its certificate covers hstgr.io.
        ftp.host = "hstgr.io"
        ftp.login(username, password)
        ftp.prot_p()
        ftp.cwd("/")
        check_destination(ftp)

        # Stage both files before replacing either live page.
        temporary = {}
        try:
            for name, content in pages.items():
                temporary[name] = f".deploy-{uuid.uuid4().hex}.tmp"
                ftp.storbinary(f"STOR {temporary[name]}", io.BytesIO(content))
            for name in pages:
                ftp.rename(temporary[name], name)
                del temporary[name]
                print(f"Publicado via FTPS: {name}", flush=True)
        finally:
            for path in temporary.values():
                try:
                    ftp.delete(path)
                except ftplib.error_perm:
                    pass


def verify(pages):
    for attempt in range(6):
        try:
            if all(fetch_public(path) == pages[name] for name, path in PAGES.items()):
                print("Os dois HTMLs no domínio oficial correspondem ao GitHub.", flush=True)
                return
        except OSError:
            pass
        if attempt < 5:
            time.sleep(5)
    raise SystemExit("O conteúdo público não corresponde aos arquivos enviados.")


if __name__ == "__main__":
    files = {name: Path(name).read_bytes() for name in PAGES}
    upload(files)
    verify(files)
