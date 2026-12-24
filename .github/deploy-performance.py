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


def upload(pages):
    address, username, password = load_credentials()
    with ftplib.FTP_TLS(context=ssl.create_default_context(), timeout=20) as ftp:
        ftp.connect(address, 21)
        # The panel lists the FTP server IP, while its certificate covers hstgr.io.
        ftp.host = "hstgr.io"
        ftp.login(username, password)
        ftp.prot_p()
        ftp.cwd("/")
        if set(ftp.nlst()) != set(pages):
            raise SystemExit("A raiz da conta FTPS precisa conter somente os HTMLs da campanha.")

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
        query = f"?deploy-verificacao={uuid.uuid4().hex}"
        try:
            for name, path in PAGES.items():
                request = urllib.request.Request(
                    PUBLIC_BASE + path + query, headers={"Cache-Control": "no-cache"}
                )
                with urllib.request.urlopen(request, timeout=12) as response:
                    if response.read() != pages[name]:
                        break
            else:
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
