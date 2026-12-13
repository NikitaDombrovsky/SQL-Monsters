from pathlib import Path
import shutil,hashlib,subprocess
from zipfile import ZipFile,ZIP_DEFLATED
from windows_icon import install_icon

folder=Path('SQL-Monsters-3830926-win-x64')
def install(url,digest,dest):
    archive=Path('runtime.zip')
    subprocess.run(['curl','-fsSL','--retry','3','-o',str(archive),url],check=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=digest:
        raise ValueError('Runtime checksum mismatch')
    with ZipFile(archive) as z:
        z.extractall(dest)
    archive.unlink()

install('https://github.com/electron/electron/releases/download/v39.8.10/electron-v39.8.10-win32-x64.zip',
        '4478410a35a8399b7745085096695a37877f176755182a71e27eddc245cd98d5',folder)
install('https://www.python.org/ftp/python/3.13.9/python-3.13.9-embed-amd64.zip',
        '91d828c2da3a029b41699e918674a0cb379c02cf20dab9c501306885f837402a',folder/'resources/python')
exe=folder/'SQL Monsters.exe'
(folder/'electron.exe').rename(exe)
install_icon(exe)
shutil.copytree('payload',folder,dirs_exist_ok=True)
for path in ('resources/app/dist/index.html','resources/app/desktop/worker.py','resources/app/db/world.sqlite','resources/python/python.exe','resources/python/_sqlite3.pyd'):
    assert (folder/path).is_file()
out='SQL-Monsters-Windows-x64.zip'
with ZipFile(out,'w',ZIP_DEFLATED,compresslevel=5) as z:
    for f in sorted(folder.rglob('*')):
        if f.is_file():z.write(f)
with ZipFile(out) as z:
    assert z.testzip() is None
print(hashlib.sha256(Path(out).read_bytes()).hexdigest())
