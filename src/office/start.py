"""Single entry point for a language-specific offline presentation. Windows setup is opt-in."""
from __future__ import annotations
import argparse, hashlib, json, os, ssl, subprocess, sys, time
from pathlib import Path
from urllib.request import urlopen
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

def ask(text, default=False):
    try:
        a = input(text).strip().lower()
        return default if not a else a in ('y', 'yes', 'c', 'co', 'có')
    except EOFError:
        return False

def probe(lang, port, tls=False):
    try:
        context = None
        if tls:
            # Both editions use CN=localhost. OpenSSL can choose the other
            # self-signed leaf when the Windows roots are loaded together.
            der = (HERE / 'Local_TLS' / 'localhost.cer').read_bytes()
            if not any(raw == der and enc == 'x509_asn' and
                       (trust is True or ssl.Purpose.SERVER_AUTH.oid in trust)
                       for raw, enc, trust in ssl.enum_certificates('ROOT')):
                return False
            context = ssl.create_default_context(cadata=der)
        with urlopen(f"{('https' if tls else 'http')}://localhost:{port}/addin/identity.json", context=context, timeout=2) as r:
            d = json.load(r)
        return d.get('application') == 'ACO-WSN-content' and d.get('language') == lang and (d.get('package') == hashlib.sha256(str(ROOT).encode()).hexdigest()) and (d.get('ready') is True)
    except (OSError, ValueError):
        return False

def deps(exe, embedded=False):
    code = 'import numpy; assert (1,26)<=tuple(map(int,numpy.__version__.split(".")[:2]))<(3,0)' + ('; import cryptography; assert 49 <= int(cryptography.__version__.split(".")[0]) < 52' if embedded else '')
    return subprocess.run([exe, '-c', code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0

def prepare(embedded):
    exe = sys.executable
    venv = ROOT / '.venv_addin'
    v = venv / 'Scripts/python.exe'
    if v.is_file() and deps(str(v), embedded):
        return str(v)
    if deps(exe, embedded):
        return exe
    if not ask('Install missing Python packages locally from PyPI? [y/N]: '):
        return exe
    if not v.is_file():
        subprocess.run([exe, '-m', 'venv', '--system-site-packages', str(venv)], check=True)
    packages = ['numpy>=1.26,<3'] + (['cryptography>=49,<52'] if embedded else [])
    subprocess.run([str(v), '-m', 'pip', 'install', '--disable-pip-version-check', '--only-binary=:all:', '--retries', '1', '--timeout', '15', *packages], check=True, timeout=180)
    return str(v)

def trust_local(exe):
    if not deps(exe, True):
        print('Embedded requires compatible NumPy and cryptography >=49,<52. Use browser mode or install updated packages.')
        return False
    subprocess.run([exe, str(HERE / 'server.py'), '--cert'], check=True)
    cert = HERE / 'Local_TLS' / 'localhost.cer'
    digest = hashlib.sha256(cert.read_bytes()).hexdigest()
    if any((hashlib.sha256(raw).hexdigest() == digest for raw, enc, _ in ssl.enum_certificates('ROOT') if enc == 'x509_asn')):
        return True
    print('A unique, 90-day localhost-only server certificate was generated on this PC. Never share Local_TLS. SHA256:', digest)
    if not ask('Trust this exact certificate in your current user certificate store? [y/N]: '):
        return False
    subprocess.run(['certutil', '-user', '-addstore', 'Root', str(cert)], check=True)
    return True

def register_catalog(lang):
    import winreg, uuid
    guid = {'VI': '{9386DCD0-3269-4ED5-BF62-7557125A41C1}', 'EN': '{9386DCD0-3269-4ED5-BF62-7557125A41C2}'}[lang]
    keypath = 'Software\\Microsoft\\Office\\16.0\\WEF\\TrustedCatalogs' + '\\' + guid
    name = f'ACO_WSN_{lang}.xml'
    local = HERE / 'Catalog' / name

    def valid(unc):
        try:
            return unc.startswith('\\\\') and len(list(Path(unc).iterdir())) == 1 and ((Path(unc) / name).read_bytes() == local.read_bytes())
        except OSError:
            return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, keypath) as k:
            url = winreg.QueryValueEx(k, 'Url')[0]
            if valid(url):
                return
    except OSError:
        pass
    print('One-time Office setup: share ONLY this folder with your own account (read access):', HERE / 'Catalog')
    print('Do not share Local_TLS. If Office is open, close it before registering. Institutional policies may prevent this.')
    try:
        unc = input('Existing UNC catalog share path, or Enter to skip and use browser: ').strip()
    except EOFError:
        return
    if not unc:
        return
    if not valid(unc):
        print('Catalog mismatch or inaccessible. Use the documented manual setup.')
        return
    if not ask('Register this exact share in your Office current-user Trusted Catalogs? [y/N]: '):
        return
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, keypath) as k:
        winreg.SetValueEx(k, 'Id', 0, winreg.REG_SZ, guid)
        winreg.SetValueEx(k, 'Url', 0, winreg.REG_SZ, unc)
        winreg.SetValueEx(k, 'Flags', 0, winreg.REG_DWORD, 1)
    print('Catalog registered. Restart PowerPoint; insert the Content Add-in once on slide 41, then save.')

def start_server(exe, lang, tls, children):
    port = (5443 if lang == 'VI' else 5444) if tls else 5453 if lang == 'VI' else 5454
    if probe(lang, port, tls):
        return True
    args = [exe, str(HERE / 'server.py'), '--lang', lang] + ([] if tls else ['--http'])
    proc = subprocess.Popen(args, cwd=str(ROOT))
    children.append(proc)
    for _ in range(90):
        if probe(lang, port, tls):
            return True
        if proc.poll() is not None:
            break
        time.sleep(0.3)
    if proc.poll() is None:
        proc.terminate()
    print('Server failed or certificate is not trusted. Port:', port)
    return False

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--lang', choices=['VI', 'EN'], required=True)
    p.add_argument('--setup-embedded', action='store_true')
    a = p.parse_args()
    lang = a.lang
    if os.name != 'nt':
        return 2
    print('ACO–WSN / ' + lang + ' / 57 slides. One launcher for Embedded and live browser.')
    embedded = a.setup_embedded
    exe = sys.executable
    children = []
    embedded_ready = False
    try:
        try:
            if embedded:
                exe = prepare(True)
            else:
                v = ROOT / '.venv_addin' / 'Scripts' / 'python.exe'
                if v.is_file() and deps(str(v), False):
                    exe = str(v)
                if not deps(exe, False):
                    print('NumPy missing; Synthetic needs NumPy. Use optional Embedded setup to install dependencies.')
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
            print('Dependency setup unavailable:', e)
        http = start_server(exe, lang, False, children)
        if embedded:
            try:
                if trust_local(exe) and start_server(exe, lang, True, children):
                    embedded_ready = True
                    print('Embedded HTTPS ready. Content Add-in must already be inserted, or insert it once on slide 41.')
                    register_catalog(lang)
                else:
                    print('Embedded setup incomplete; use browser button on slide 41.')
            except (OSError, RuntimeError, subprocess.CalledProcessError) as e:
                print('Embedded unavailable; browser fallback:', e)
        else:
            cert = HERE / 'Local_TLS' / 'localhost.cer'
            try:
                if cert.is_file() and (HERE / 'Local_TLS' / 'localhost.crt').is_file() and (HERE / 'Local_TLS' / 'localhost.key').is_file():
                    digest = hashlib.sha256(cert.read_bytes()).hexdigest()
                    if any((hashlib.sha256(raw).hexdigest() == digest for raw, enc, _ in ssl.enum_certificates('ROOT') if enc == 'x509_asn')):
                        embedded_ready = start_server(exe, lang, True, children)
            except (OSError, RuntimeError, ValueError) as e:
                print('Embedded unavailable; use browser:', e)
        deck = ROOT / f'Presentation_{lang}.pptx'
        saved = ROOT / f'Presentation_{lang}_Embedded.pptx'
        if embedded_ready and saved.is_file():
            try:
                from verify_office import verify_pptx
                if verify_pptx(saved, lang)['structure_verified']:
                    deck = saved
                else:
                    print('Saved Embedded copy has no matching Add-in on slide 41; opening original.')
            except Exception as e:
                print('Saved Embedded copy could not be checked; opening original:', e)
        if not deck.exists():
            raise RuntimeError('Presentation missing')
        try:
            os.startfile(str(deck))
        except OSError:
            os.startfile(str(ROOT / f'Presentation_{lang}.pdf'))
        if not http:
            print('Live browser unavailable; open saved results from the slide.')
            os.startfile(str(ROOT / 'Demo' / f'Interactive_{lang}.html'))
        print('Slide 41 = live demo. Keep this window open. Ctrl+C stops servers launched here.', flush=True)
        while any((c.poll() is None for c in children)):
            time.sleep(1)
        return 0
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError) as e:
        print('Startup:', e)
        return 1
    finally:
        for c in children:
            if c.poll() is None:
                c.terminate()
        for c in children:
            try:
                c.wait(timeout=5)
            except subprocess.TimeoutExpired:
                c.kill()
                c.wait()
if __name__ == '__main__':
    sys.exit(main())
