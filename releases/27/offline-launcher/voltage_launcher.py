#!/usr/bin/env python3
"""VOLTAGE client installer and launcher (v27 fast-startup + WMI-safe build)."""
import argparse
import base64
import gzip
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit
import zipfile

# Prevent Python 3.12's platform._wmi_query() from deadlocking indefinitely if Windows Winmgmt is hung.
if sys.platform == 'win32':
    import platform as _platform
    def _voltage_no_wmi(*_args, **_kwargs):
        raise OSError('WMI bypassed by VOLTAGE launcher')
    _platform._wmi_query = _voltage_no_wmi

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE / 'vendor'))
import requests

_mcl_mod = None
def _mcl():
    global _mcl_mod
    if _mcl_mod is None:
        import minecraft_launcher_lib as _m
        _mcl_mod = _m
    return _mcl_mod

GAME = ROOT / 'client-forge-1.20.1'
JAVA = ROOT / 'runtime' / 'java17' / 'bin' / 'java.exe'
LOCK = json.loads((ROOT / 'pack-lock.json').read_text(encoding='utf-8-sig'))
PACK = ROOT / 'client' / 'Voltage-0.2.0.mrpack'
VERSION = LOCK['minecraft'] + '-forge-' + LOCK['forge']
LOCAL_MOD = 'voltageclient-1.0.9.jar'
LOCAL_MOD_HASH = '496038da3e196c81433879871b2ca3d7a225d65500f691bbf07f5798a0315c168117b47e0fcf2effd5c3127ac090a77ddad96764c3caa2a6eec1dea32348eae4'
V8_LOCAL_MOD = 'voltageclient-1.0.8.jar'
V8_LOCAL_MOD_HASH = '6c5477924556781e0dccbfac7341fa2e5c9fa2c4a9a05126e7530b18e67bca8331a891fb304775b71f700558cb13591fff5e9390f85534a101d5800acff34531'
V7_LOCAL_MOD = 'voltageclient-1.0.7.jar'
V7_LOCAL_MOD_HASH = '27e939030d16b20b51954fd2c952b2650f2b7aabc0a44de0fcebd10a3292ba151edea0d8d811a5a6eda1d3ac08d6c9b52d547cc3ca11d5b4f736a25b964cac01'
V6_LOCAL_MOD = 'voltageclient-1.0.6.jar'
V6_LOCAL_MOD_HASH = '8e6b58c3b4b38dd15af7dd5f8fd3b1e501224e1836fc7372853c4cca8c13b4b226dbd97156677da4ccca14754dbe8aee976a736bdda9ce1af06e8476c4f09408'
V5_LOCAL_MOD = 'voltageclient-1.0.5.jar'
V5_LOCAL_MOD_HASH = '64423d9f35b66c0eb2630e8ec6670f09e063c8823d117b26ccc1d7b13f0a3ed3d57ce0bafcd076e3c0b7fb673e9744aec13188f3af9a18b9bc59cdb9ec0d7c81'
V4_LOCAL_MOD = 'voltageclient-1.0.4.jar'
V4_LOCAL_MOD_HASH = 'bbb45dd7db5aecb5be5aa69c4e454891c24feeebdd0ee34f3762c112a8cb629a4bf7f80d448cf3e480bff6434139c60c751a48b13265babf6a4be1f02f9fb8a9'
V2_LOCAL_MOD = 'voltageclient-1.0.2.jar'
V2_LOCAL_MOD_HASH = 'dc7c4bf8e200c457c2d32772fb69c2b1b59b8517147bf01f996c1a08776f2ac3fb769d2ac2acd39af01a759996f8ea27a13b048069f1759c73e5271712d5790e'
PREVIOUS_LOCAL_MOD = 'voltageclient-1.0.1.jar'
PREVIOUS_LOCAL_MOD_HASH = '4b5180e6e8545d8eadde0c499009bd8dd253e0def06d1522a836452019d70f1e751c746a98eff78d9f0363b96a667e1542dbca02809d1bd26e18e3f2fedad42d'
OLD_LOCAL_MOD = 'voltageclient-1.0.0.jar'
OLD_LOCAL_MOD_HASH = 'b8d4175ea6418ae2a05d7fdfe171e902acc27d7d08c4f67280a2dd44f6bf55e345583e9d5be4133ee977c1119757b0c7694e90e2273673ddcb8ff6b02f907e43'
AGENT_HASH = '9c7f4343e6c82034958ffb48c14a2cb0c85928be7283103ce17da00c6d5a7b10'
RADAR_DEFAULT = 'H4sIAAAAAAACCu2YUW/aMBDH3/kUKM+sAlo2qW/dJjQkCg88TNNURW5yBGuJjWynbVbx3WfHgdjBIbDC2qL1oRK+8+Xu/7tLLD+32m1vgVg4IkGchuBdtz1EMrHAJPI6yoi1YYy5kMafd9XFEZmlS2BfkICIskz6CJZC7gVPudct1XGnk/EPzzSsY8oluZhgAgFDc3EdxfTRxwISf85QAvkey8GwSZNOiahf8ilRii+eEDDqAxFYZH5QZOYzSoV+/pJRAYHAlJjpchBClj19AMZwCFzanvWTQ8yXMcq+AY4WKuPuRbdjWSA0AilFc8/PiEM4RHn1hpEBCYFNmfxnxQpoTNVK77IafiJr+74AMgooGSIcczugLnSSJvd5xF63WwZF8SPK+NcyjkCR2j5HMV/vD6mY4d8qy/5mHxeICZm7FOTGLrlIX6p0iwlO0HLItPS9jQuWeXJrRdHhVhgt0RgnWIXvd63NswDFRUi5uNJ40vuiyXAeSreNJrTdxDF+WLewjupo46qhvpW1zDXtbBqtlq50LWIJZb4UloReYS/TaG7fakXOJtbs6hrZ0X4b4nYLXuXCq79VGdYJwITgApGPB+Nex/Spo3EYkUYqLjL2s5pld+Zfq32z/g4GH00GzuEYdLdcNqgGG1QWrgZkVWwudISW3wHLbxe+wxHuhbER5Z4451IJOX9bO3cSraW62vaqKn5neVQ2NBEQDAW/IDwrArU1/R2Cio/x9elbg+FQ/+i4uCz+gwCUnBUwVZXvruptTo11gD0XCvJdDCzHwE83OvZ36dMRBsj4VVqMMLuODgvKBY7h3R4dnPkf9+hwebKPv5DlndeHp8Dh11R2mhkavPIMOd+F72mI9IEtzl46Rf9nYx+V/+1wXJ1sOFrmShG07qpA3SbxV7spOOQKoJLpcW4Aeu4bgP4+NwB76bv1CnrLEutjVr6qanyx1ms9BwfIqe40W6s/Jg0vApsVAAA='

def configured_ram_gb():
    pref = HERE / 'ram-gb.txt'
    if pref.is_file() and not pref.is_symlink() and not pref.is_junction():
        try:
            gb = int(pref.read_text(encoding='ascii').strip())
            if 4 <= gb <= 16:
                return gb
        except (OSError, ValueError, UnicodeDecodeError):
            pass
    return 6


def build_jvm_tuning():
    return [
        '-Xms1G', f'-Xmx{configured_ram_gb()}G',
        '-XX:+UseG1GC',
        '-XX:+ParallelRefProcEnabled',
        '-XX:+UseStringDeduplication',
        '-XX:MaxGCPauseMillis=100',
        '-XX:+UnlockExperimentalVMOptions',
        '-XX:G1NewSizePercent=20',
        '-XX:G1MaxNewSizePercent=40',
        '-XX:G1HeapRegionSize=16M',
        '-XX:G1ReservePercent=15',
        '-XX:SoftRefLRUPolicyMSPerMB=50',
        '-Dfile.encoding=UTF-8',
    ]


JVM_TUNING = build_jvm_tuning()

MODERNFIX_PERF_OPTIONS = {
    'mixin.perf.dynamic_resources': 'true',
    'mixin.perf.dynamic_entity_renderers': 'true',
    'mixin.perf.blast_search_trees.force': 'true',
    'mixin.perf.faster_item_rendering': 'true',
    'mixin.perf.deduplicate_location': 'true',
}

_say_lock = threading.Lock()
_say_buffer = None


def say(message):
    with _say_lock:
        if _say_buffer is not None:
            _say_buffer.append(message)
            return
    print(message, flush=True)


def flush_say_buffer(items):
    for item in items:
        print(item, flush=True)


class ProgressReporter:
    """Report measurable progress for the current task, not a made-up overall ETA."""
    def __init__(self):
        self.total = 0
        self.last = None

    def busy(self):
        self.total = 0
        self.last = None
        say('VOLTAGE_PROGRESS:busy')

    def maximum(self, total):
        try: self.total = max(0, int(total))
        except (TypeError, ValueError, OverflowError): self.total = 0
        self.last = None
        if self.total: self.current(0)
        else: self.busy()

    def current(self, value):
        if self.total <= 0: return
        try: value = max(0, int(value))
        except (TypeError, ValueError, OverflowError): return
        percent = min(100, value * 100 // self.total)
        if percent != self.last:
            self.last = percent
            say('VOLTAGE_PROGRESS:' + str(percent))

    def complete(self):
        self.last = 100
        say('VOLTAGE_PROGRESS:100')


reporter = ProgressReporter()


class VerifyCache:
    """Size + mtime_ns cache for cryptographically verified game files."""
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.dirty = False
        self.files = {}
        self.meta = {}

    def load(self):
        self.files = {}
        self.meta = {}
        self.dirty = False
        if not self.path.is_file() or self.path.is_symlink() or self.path.is_junction():
            return
        try:
            raw = self.path.read_bytes()
            if len(raw) > 4 * 1024 * 1024:
                return
            data = json.loads(raw.decode('utf-8'))
            if isinstance(data, dict) and data.get('schema') == 1:
                files = data.get('files')
                meta = data.get('meta')
                if isinstance(files, dict):
                    self.files = files
                if isinstance(meta, dict):
                    self.meta = meta
        except (OSError, ValueError, UnicodeDecodeError):
            self.files = {}
            self.meta = {}

    def _key(self, target):
        try:
            return target.relative_to(ROOT).as_posix()
        except ValueError:
            return str(target)

    def matches(self, target, algorithm, expected):
        try:
            st = os.lstat(target)
            if not stat.S_ISREG(st.st_mode) or (getattr(st, 'st_file_attributes', 0) & 0x400):
                return False
        except OSError:
            return False
        key = self._key(target)
        want = [st.st_size, st.st_mtime_ns, algorithm, expected.lower()]
        with self.lock:
            return self.files.get(key) == want

    def record(self, target, algorithm, expected):
        try:
            st = os.lstat(target)
            if not stat.S_ISREG(st.st_mode) or (getattr(st, 'st_file_attributes', 0) & 0x400):
                return
        except OSError:
            return
        key = self._key(target)
        val = [st.st_size, st.st_mtime_ns, algorithm, expected.lower()]
        with self.lock:
            if self.files.get(key) != val:
                self.files[key] = val
                self.dirty = True

    def get_meta(self, name):
        with self.lock:
            return self.meta.get(name)

    def set_meta(self, name, value):
        with self.lock:
            if self.meta.get(name) != value:
                self.meta[name] = value
                self.dirty = True

    def save(self):
        with self.lock:
            if not self.dirty:
                return
            if self.path.is_symlink() or self.path.is_junction():
                return
            payload = json.dumps({'schema': 1, 'files': self.files, 'meta': self.meta}, separators=(',', ':')).encode('utf-8')
            self.dirty = False
        tmp = self.path.with_suffix('.tmp')
        if tmp.is_symlink() or tmp.is_junction():
            return
        try:
            tmp.write_bytes(payload)
            os.replace(tmp, self.path)
        except OSError:
            tmp.unlink(missing_ok=True)


verify_cache = VerifyCache(GAME / '.voltage-verify-cache.json')


def digest(path, algorithm):
    h = hashlib.new(algorithm)
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def verify_or_check(target, algorithm, expected):
    if verify_cache.matches(target, algorithm, expected):
        return True
    if not target.is_file():
        return False
    if digest(target, algorithm).lower() == expected.lower():
        verify_cache.record(target, algorithm, expected)
        return True
    return False


def get_verified(url, target, expected, algorithm='sha512'):
    reporter.busy()
    if not url.startswith('https://'):
        raise ValueError('Only HTTPS downloads are accepted')
    if target.exists():
        if not verify_or_check(target, algorithm, expected):
            raise ValueError(f'Existing file does not match the pack; preserved: {target}')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(target.suffix + '.download')
    try:
        with requests.get(url, stream=True, timeout=(30, 120)) as response:
            response.raise_for_status()
            try: total = int(response.headers.get('Content-Length', '0'))
            except ValueError: total = 0
            reporter.maximum(total)
            downloaded = 0
            with temp.open('wb') as stream:
                for block in response.iter_content(1024 * 1024):
                    stream.write(block)
                    downloaded += len(block)
                    if total > 0: reporter.current(min(downloaded, max(total - 1, 0)))
        if digest(temp, algorithm).lower() != expected.lower():
            raise ValueError(f'Incorrect checksum: {target.name}')
        os.replace(temp, target)
        verify_cache.record(target, algorithm, expected)
        reporter.complete()
    finally:
        temp.unlink(missing_ok=True)


def status(message):
    if not re.fullmatch(r'Download [0-9a-f]{40}', str(message)):
        say(str(message))


def migrate_managed_mods(mod_dir, expected):
    """Back up verified files from the previous release before changing them."""
    inventory = GAME / 'voltage-managed-mods.json'
    if not inventory.exists(): return
    previous = json.loads(inventory.read_text(encoding='utf-8'))
    if not isinstance(previous, dict): raise ValueError('Invalid managed mod inventory; files preserved')
    for name, checksum in previous.items():
        if (not isinstance(name, str) or Path(name).name != name or not name.lower().endswith('.jar')
                or not isinstance(checksum, str) or not re.fullmatch(r'[0-9a-f]{128}', checksum)):
            raise ValueError('Invalid managed mod inventory; files preserved')
        if expected.get(name) == checksum: continue
        old = mod_dir / name
        if not old.exists(): continue
        if not old.is_file() or old.is_symlink() or digest(old, 'sha512') != checksum:
            raise ValueError('Existing managed mod has changed; preserved: ' + name)
        backup_root = GAME / 'previous-managed-mods'
        if backup_root.is_symlink() or backup_root.is_junction():
            raise ValueError('Linked mod backup directory is not allowed')
        backup_root.mkdir(exist_ok=True)
        archive = backup_root / checksum
        if archive.is_symlink() or archive.is_junction():
            raise ValueError('Linked mod backup directory is not allowed')
        archive.mkdir(exist_ok=True)
        backup = archive / name
        if backup.is_symlink() or backup.is_junction() or (backup.exists() and (not backup.is_file() or digest(backup, 'sha512') != checksum)):
            raise ValueError('Previous managed mod backup has changed; preserved: ' + name)
        if not backup.exists(): shutil.copyfile(old, backup)
        old.unlink()


def ensure_java():
    if JAVA.is_file():
        return
    spec = LOCK['windows_java']
    archive_path = ROOT / '.downloads' / spec['name']
    say('Installing Java 17')
    get_verified(spec['url'], archive_path, spec['sha256'], 'sha256')
    runtime = JAVA.parent.parent.parent
    runtime.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.java-install-', dir=runtime))
    try:
        with zipfile.ZipFile(archive_path) as archive:
            total = 0
            for info in archive.infolist():
                name = info.filename.replace('\\', '/')
                parts = name.split('/')
                if (name.startswith('/') or ':' in name or '..' in parts
                        or stat.S_ISLNK(info.external_attr >> 16)):
                    raise ValueError('Unsafe path in Java archive')
                total += info.file_size
                if total > 2 * 1024 * 1024 * 1024:
                    raise ValueError('Java archive is unexpectedly large')
            archive.extractall(stage)
        folders = [p for p in stage.iterdir() if (p / 'bin' / 'java.exe').is_file()]
        if len(folders) != 1:
            raise ValueError('Unexpected Java package layout')
        target = runtime / 'java17'
        if target.exists():
            raise ValueError('Java target already exists; preserved')
        os.replace(folders[0], target)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def _atomic_config_update(target, updated_bytes, backup_prefix, ext='.txt'):
    original = target.read_bytes() if target.exists() else None
    if original == updated_bytes:
        return
    if original is not None:
        backup_dir = GAME / 'voltage-config-backups'
        if backup_dir.is_symlink() or backup_dir.is_junction():
            raise ValueError('Linked settings backup is not allowed')
        backup_dir.mkdir(exist_ok=True)
        backup = backup_dir / (backup_prefix + hashlib.sha256(original).hexdigest() + ext)
        if backup.is_symlink() or backup.is_junction():
            raise ValueError('Linked backup is not allowed')
        if backup.exists() and backup.read_bytes() != original:
            raise ValueError('Settings backup differs')
        if not backup.exists():
            backup.write_bytes(original)
    temp = target.with_suffix(target.suffix + '.voltage-tmp')
    if temp.exists() or temp.is_symlink() or temp.is_junction():
        raise ValueError('Temporary config file already exists')
    try:
        temp.write_bytes(updated_bytes)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def configure_player_radar():
    """Keep player icons while disabling non-player radar categories."""
    directory = GAME / 'config' / 'xaero' / 'minimap'
    target = directory / 'default_radar_categories_client.json'
    if any(p.is_symlink() or p.is_junction() for p in (GAME / 'config', GAME / 'config' / 'xaero', directory, target)):
        raise ValueError('Linked radar settings are not supported')
    directory.mkdir(parents=True, exist_ok=True)
    original = target.read_bytes() if target.exists() else None
    data = json.loads(original if original is not None else gzip.decompress(base64.b64decode(RADAR_DEFAULT)))
    hidden = {'gui.xaero_entity_category_hostile', 'gui.xaero_entity_category_friendly',
              'gui.xaero_entity_category_items', 'gui.xaero_entity_category_other_entities'}
    found = set()
    def walk(node, hide=False):
        if not isinstance(node, dict): raise ValueError('Invalid radar category')
        name = node.get('name')
        if name in hidden: found.add(name); hide = True
        settings = node.setdefault('settingOverrides', {})
        if not isinstance(settings, dict): raise ValueError('Invalid radar category settings')
        if hide: settings['displayed'] = False
        if name == 'gui.xaero_entity_category_players': settings['displayed'] = True
        for child in node.get('subCategories', []): walk(child, hide)
    walk(data)
    if found != hidden: raise ValueError('Radar category layout is not recognised')
    updated = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if original == updated: return
    _atomic_config_update(target, updated, 'xaero-radar-', '.json')


def apply_startup_performance_configs():
    """Enable ModernFix dynamic resources and disable blocking startup network checks."""
    config_dir = GAME / 'config'
    if config_dir.is_symlink() or config_dir.is_junction():
        raise ValueError('Linked config directory is not allowed')
    config_dir.mkdir(exist_ok=True)

    # 1. ModernFix dynamic resources & startup memory/render optimizations
    mf_path = config_dir / 'modernfix-mixins.properties'
    if mf_path.is_symlink() or mf_path.is_junction():
        raise ValueError('Linked ModernFix config is not allowed')
    mf_lines = mf_path.read_text(encoding='utf-8').splitlines() if mf_path.exists() else ['# Managed VOLTAGE ModernFix performance overrides']
    seen_mf = set()
    new_mf = []
    for line in mf_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('#') and '=' in stripped:
            k = stripped.split('=', 1)[0].strip()
            if k in MODERNFIX_PERF_OPTIONS:
                if k not in seen_mf:
                    new_mf.append(f'{k}={MODERNFIX_PERF_OPTIONS[k]}')
                    seen_mf.add(k)
                continue
        new_mf.append(line)
    for k, v in MODERNFIX_PERF_OPTIONS.items():
        if k not in seen_mf:
            new_mf.append(f'{k}={v}')
    _atomic_config_update(mf_path, ('\n'.join(new_mf) + '\n').encode('utf-8'), 'modernfix-mixins-', '.properties')

    # 2. Xaero: disable blocking Render-thread version & patreon HTTP checks
    for parts, key, value in (
        (('xaero', 'lib', 'common.cfg'), 'allow_internet_access', 'false'),
        (('xaero', 'minimap', 'client.cfg'), 'update_notifications', 'false'),
        (('xaero', 'world-map', 'client.cfg'), 'update_notifications', 'false'),
    ):
        cur = config_dir
        for part in parts[:-1]:
            cur = cur / part
            if cur.is_symlink() or cur.is_junction():
                raise ValueError('Linked Xaero config directory is not allowed')
            cur.mkdir(exist_ok=True)
        target = cur / parts[-1]
        if target.is_symlink() or target.is_junction():
            raise ValueError('Linked Xaero config file is not allowed')
        lines = target.read_text(encoding='utf-8').splitlines() if target.exists() else []
        replaced = False
        out = []
        for line in lines:
            s = line.strip()
            if s.startswith(key + ' ') or s.startswith(key + '='):
                out.append(f'{key} = {value}')
                replaced = True
            else:
                out.append(line)
        if not replaced:
            out.append(f'{key} = {value}')
        _atomic_config_update(target, ('\n'.join(out) + '\n').encode('utf-8'), f'xaero-{parts[1]}-', '.cfg')

    # 3. Forge FML: disable online mod update checks on startup
    fml_path = config_dir / 'fml.toml'
    if fml_path.is_symlink() or fml_path.is_junction():
        raise ValueError('Linked FML config is not allowed')
    if fml_path.exists():
        fml_text = fml_path.read_text(encoding='utf-8')
        fml_updated = re.sub(r'^versionCheck\s*=\s*true\b', 'versionCheck = false', fml_text, flags=re.MULTILINE)
        if fml_updated != fml_text:
            _atomic_config_update(fml_path, fml_updated.encode('utf-8'), 'fml-', '.toml')


def apply_language_preference():
    """Prepare the actual Forge 1.20.1 options before Minecraft starts."""
    choice = HERE / 'language.txt'
    if choice.is_symlink() or choice.is_junction(): raise ValueError('Linked language setting is not allowed')
    selected = choice.read_text(encoding='ascii').strip() if choice.exists() else 'ru'
    if selected not in ('ru', 'en'): raise ValueError('Invalid language preference')
    target = GAME / 'options.txt'
    if not target.is_file() or target.is_symlink() or target.is_junction(): raise ValueError('Game settings are unavailable or linked')
    original = target.read_bytes()
    if len(original) > 1024 * 1024: raise ValueError('Game settings are unexpectedly large')
    data = original.decode('utf-8-sig')
    newline = '\r\n' if '\r\n' in data else '\n'
    settings = {'lang': 'en_us' if selected == 'en' else 'ru_ru',
                'narrator': '0', 'onboardAccessibility': 'false', 'realmsNotifications': 'false'}
    # VOLTAGE's 1.20.1 seed used to omit its data version. Minecraft otherwise
    # runs the pre-LWJGL3 numeric-key migration on our modern JourneyMap bindings.
    if not re.search(r'^version:\d+\r?$', data, re.MULTILINE):
        settings['version'] = '3465'
    updated = data
    for key, value in settings.items():
        pattern = rf'^{key}:[^\r\n]*'
        desired = key + ':' + value
        if re.search(pattern, updated, re.MULTILINE):
            updated = re.sub(pattern, desired, updated, flags=re.MULTILINE)
        else:
            if updated and not updated.endswith(('\n', '\r')): updated += newline
            updated += desired + newline
    result = updated.encode('utf-8')
    if original == result: return
    backups = GAME / 'voltage-config-backups'
    if backups.is_symlink() or backups.is_junction(): raise ValueError('Linked settings backup is not allowed')
    backups.mkdir(exist_ok=True)
    backup = backups / ('options-first-run-' + hashlib.sha256(original).hexdigest() + '.txt')
    if backup.is_symlink() or backup.is_junction(): raise ValueError('Linked settings backup is not allowed')
    if backup.exists() and backup.read_bytes() != original: raise ValueError('Settings backup differs')
    if not backup.exists(): backup.write_bytes(original)
    temporary = target.with_suffix('.language-tmp')
    if temporary.exists() or temporary.is_symlink(): raise ValueError('Temporary language file already exists')
    try:
        temporary.write_bytes(result)
        os.replace(temporary, target)
    finally: temporary.unlink(missing_ok=True)


def apply_client_model_compatibility():
    """Repair known AE Additions and Quantum Generators client models."""
    packs = GAME / 'resourcepacks'
    if packs.is_symlink() or packs.is_junction(): raise ValueError('Linked resource-pack directory is not allowed')
    packs.mkdir(exist_ok=True)
    target = packs / 'voltage-client-compat.zip'
    if target.is_symlink() or target.is_junction(): raise ValueError('Linked resource pack is not allowed')
    if target.exists() and not target.is_file(): raise ValueError('Resource pack path is not a file')

    pack_st = PACK.stat()
    compat_cached = False
    if target.is_file():
        tgt_st = target.stat()
        if verify_cache.get_meta('compat_zip') == [pack_st.st_size, pack_st.st_mtime_ns, tgt_st.st_size, tgt_st.st_mtime_ns]:
            compat_cached = True

    if not compat_cached:
        import io
        pack_bytes = io.BytesIO()
        members = {'pack.mcmeta': json.dumps({'pack': {'pack_format': 15, 'description': 'VOLTAGE: client model compatibility'}})}
        for tier in ('1024k', '4096k', '16384k', '65536k'):
            members[f'assets/ae2additions/models/block/crafting/{tier}_storage_formed.json'] = json.dumps(
                {'parent': f'ae2additions:block/crafting/{tier}_storage'})
        rotations = {'north': {}, 'south': {'y': 180}, 'west': {'y': 270}, 'east': {'y': 90}, 'down': {'x': 90}, 'up': {'x': 270}}
        for generator in ('adsp_gen', 'bsp_gen', 'grasp_gen', 'kvsp_gen', 'nsp_gen', 'phsp_gen'):
            variants = {}
            for state in (generator, generator + '_invalid'):
                for facing, rotation in rotations.items():
                    variants[f'facing={facing},type={state}'] = {'model': 'quantumgenerators:block/' + generator, **rotation}
            members[f'assets/quantumgenerators/blockstates/qg/{generator}.json'] = json.dumps({'variants': variants})
        # RTC by KlimeGM, MIT: include only keys compatible with this modpack.
        with zipfile.ZipFile(PACK) as translations:
            for namespace in ('ftbquests', 'ftbteams', 'openpartiesandclaims', 'sodium', 'embeddium', 'ae2', 'jei'):
                members[f'assets/{namespace}/lang/ru_ru.json'] = translations.read('overrides/voltage-translations/' + namespace + '.json').decode('utf-8')
            members['LICENSE_RTC.txt'] = translations.read('overrides/voltage-translations/LICENSE_RTC.txt').decode('utf-8')
            members['LICENSE_MODSRU.txt'] = translations.read('overrides/voltage-translations/LICENSE_MODSRU.txt').decode('utf-8')
            members['LICENSE_JEI.txt'] = translations.read('overrides/voltage-translations/LICENSE_JEI.txt').decode('utf-8')
            # Filtered RTF Extension translations; source and AGPL notice are shipped in the pack.
            for namespace in ('ae2', 'ae2wtlib', 'curios', 'embeddium', 'ftblibrary', 'ftbquests', 'fusion', 'guideme', 'industrialforegoing', 'journeymap', 'mekanism', 'modernfix', 'quark', 'rechiseled', 'sodium', 'sodiumdynamiclights', 'supermartijn642corelib', 'thermal_dynamics', 'titanium', 'xaeroworldmap'):
                path = f'assets/{namespace}/lang/ru_ru.json'
                prior = json.loads(members.get(path, '{}'))
                extra = json.loads(translations.read('overrides/voltage-rtf/' + namespace + '.json').decode('utf-8'))
                if set(prior) & set(extra): raise ValueError('Conflicting translation keys')
                members[path] = json.dumps({**prior, **extra}, ensure_ascii=False)
            members['LICENSE_RTF.txt'] = translations.read('overrides/voltage-rtf/LICENSE_RTF.txt').decode('utf-8')
            members['NOTICE_RTF.txt'] = translations.read('overrides/voltage-rtf/NOTICE_RTF.txt').decode('utf-8')
            members['README_RTF.txt'] = translations.read('overrides/voltage-rtf/README_RTF.txt').decode('utf-8')
            path = 'assets/rechiseled/lang/ru_ru.json'
            prior = json.loads(members[path])
            derived = json.loads(translations.read('overrides/voltage-rtf-derived/rechiseled.json').decode('utf-8'))
            if set(prior) & set(derived): raise ValueError('Conflicting derived translation keys')
            members[path] = json.dumps({**prior, **derived}, ensure_ascii=False)
            members['NOTICE_RTF_DERIVED.txt'] = translations.read('overrides/voltage-rtf-derived/NOTICE_DERIVED.txt').decode('utf-8')
        with zipfile.ZipFile(pack_bytes, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in sorted(members.items()):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                archive.writestr(info, content.encode('utf-8'))
        payload = pack_bytes.getvalue()
        old = target.read_bytes() if target.exists() else None
        if old != payload:
            if old is not None:
                backup_dir = GAME / 'voltage-config-backups'
                if backup_dir.is_symlink() or backup_dir.is_junction(): raise ValueError('Linked settings backup is not allowed')
                backup_dir.mkdir(exist_ok=True)
                backup = backup_dir / ('resource-pack-' + hashlib.sha256(old).hexdigest() + '.zip')
                if backup.is_symlink() or backup.is_junction(): raise ValueError('Linked backup is not allowed')
                if backup.exists() and backup.read_bytes() != old: raise ValueError('Resource pack backup differs')
                if not backup.exists(): backup.write_bytes(old)
            temp = packs / '.voltage-client-compat.tmp'
            if temp.exists() or temp.is_symlink(): raise ValueError('Temporary resource pack already exists')
            try:
                temp.write_bytes(payload)
                os.replace(temp, target)
            finally: temp.unlink(missing_ok=True)
        tgt_st = target.stat()
        verify_cache.set_meta('compat_zip', [pack_st.st_size, pack_st.st_mtime_ns, tgt_st.st_size, tgt_st.st_mtime_ns])

    options = GAME / 'options.txt'
    if not options.is_file() or options.is_symlink() or options.is_junction(): raise ValueError('Game settings are unavailable or linked')
    original = options.read_bytes()
    if len(original) > 1024 * 1024: raise ValueError('Game settings are unexpectedly large')
    data = original.decode('utf-8')
    matches = list(re.finditer(r'^resourcePacks:([^\r\n]*)', data, flags=re.MULTILINE))
    if len(matches) > 1: raise ValueError('Duplicate resource-pack settings; preserved')
    selection = json.loads(matches[0].group(1)) if matches else []
    if not isinstance(selection, list) or not all(isinstance(x, str) for x in selection):
        raise ValueError('Invalid resource-pack settings; preserved')
    name = 'file/voltage-client-compat.zip'
    if name in selection: return
    selection.append(name)
    line = 'resourcePacks:' + json.dumps(selection, ensure_ascii=False, separators=(',', ':'))
    updated = data[:matches[0].start()] + line + data[matches[0].end():] if matches else data + ('' if not data or data.endswith(('\n', '\r')) else '\n') + line + '\n'
    backup_dir = GAME / 'voltage-config-backups'
    if backup_dir.is_symlink() or backup_dir.is_junction(): raise ValueError('Linked settings backup is not allowed')
    backup_dir.mkdir(exist_ok=True)
    backup = backup_dir / ('options-resource-packs-' + hashlib.sha256(original).hexdigest() + '.txt')
    if backup.is_symlink() or backup.is_junction(): raise ValueError('Linked backup is not allowed')
    if backup.exists() and backup.read_bytes() != original: raise ValueError('Settings backup differs')
    if not backup.exists(): backup.write_bytes(original)
    temporary = GAME / '.voltage-resource-options.tmp'
    if temporary.exists() or temporary.is_symlink(): raise ValueError('Temporary options already exist')
    try:
        temporary.write_bytes(updated.encode('utf-8'))
        os.replace(temporary, options)
    finally: temporary.unlink(missing_ok=True)


JOURNEYMAP_DEFAULTS = {'journeymap.minimap.config': {'gameTimeRealFormat': 'HH:mm:ss', 'systemTimeRealFormat': 'HH:mm:ss', 'enabled': 'false', 'shape': 'Circle', 'showDayNight': 'true', 'info1Label': 'jm.theme.labelsource.blank', 'info2Label': 'jm.theme.labelsource.gametime', 'info3Label': 'jm.theme.labelsource.location', 'info4Label': 'jm.theme.labelsource.biome', 'infoSlotAlpha': '0.7', 'positionX': '0.9', 'positionY': '0.25', 'sizePercent': '30', 'frameAlpha': '100', 'terrainAlpha': '100', 'backgroundAlpha': '0.8', 'orientation': 'North', 'compassFontScale': '1.0', 'showCompass': 'true', 'showReticle': 'true', 'reticleOrientation': 'Compass', 'moveEffectIcons': 'true', 'effectTranslateX': '0', 'effectTranslateY': '0', 'effectVertical': 'false', 'effectReversed': 'false', 'minimapKeyMovementSpeed': '0.001', 'position': 'TopRight', 'active': True, 'playerDisplay': 'LargeDots', 'selfDisplayScale': '1.0', 'playerDisplayScale': '1.0', 'showPlayerHeading': 'true', 'mobDisplay': 'LargeDots', 'mobDisplayScale': '1.0', 'showMobHeading': 'true', 'showMobs': 'false', 'showAnimals': 'false', 'showVillagers': 'false', 'showPets': 'false', 'showPlayers': 'true', 'fontScale': '1.0', 'showWaypointLabels': 'true', 'waypointLabelScale': '1.0', 'waypointIconScale': '1.0', 'locationFormatVerbose': 'true', 'locationFormat': 'xzyv', 'showWaypoints': 'true', 'showSelf': 'true', 'showGrid': 'true', 'showCaves': 'true', 'showEntityNames': 'false', 'preferredMapType': 'day', 'zoomLevel': '0', 'configVersion': '5.10.3'}, 'journeymap.minimap2.config': {'gameTimeRealFormat': 'HH:mm:ss', 'systemTimeRealFormat': 'HH:mm:ss', 'enabled': 'false', 'shape': 'Rectangle', 'showDayNight': 'true', 'info1Label': 'jm.theme.labelsource.blank', 'info2Label': 'jm.theme.labelsource.gametime', 'info3Label': 'jm.theme.labelsource.location', 'info4Label': 'jm.theme.labelsource.biome', 'infoSlotAlpha': '0.7', 'positionX': '0.9', 'positionY': '0.25', 'sizePercent': '30', 'frameAlpha': '100', 'terrainAlpha': '100', 'backgroundAlpha': '0.8', 'orientation': 'North', 'compassFontScale': '1.0', 'showCompass': 'true', 'showReticle': 'true', 'reticleOrientation': 'Compass', 'moveEffectIcons': 'true', 'effectTranslateX': '0', 'effectTranslateY': '0', 'effectVertical': 'false', 'effectReversed': 'false', 'minimapKeyMovementSpeed': '0.001', 'position': 'TopRight', 'active': False, 'playerDisplay': 'LargeDots', 'selfDisplayScale': '1.0', 'playerDisplayScale': '1.0', 'showPlayerHeading': 'true', 'mobDisplay': 'LargeDots', 'mobDisplayScale': '1.0', 'showMobHeading': 'true', 'showMobs': 'false', 'showAnimals': 'false', 'showVillagers': 'false', 'showPets': 'false', 'showPlayers': 'true', 'fontScale': '1.0', 'showWaypointLabels': 'true', 'waypointLabelScale': '1.0', 'waypointIconScale': '1.0', 'locationFormatVerbose': 'true', 'locationFormat': 'xzyv', 'showWaypoints': 'true', 'showSelf': 'true', 'showGrid': 'true', 'showCaves': 'true', 'showEntityNames': 'false', 'preferredMapType': 'day', 'zoomLevel': '0', 'configVersion': '5.10.3'}, 'journeymap.fullmap.config': {'showKeys': 'true', 'showPlayerLoc': 'true', 'showMouseLoc': 'true', 'playerDisplay': 'LargeDots', 'selfDisplayScale': '1.0', 'playerDisplayScale': '1.0', 'showPlayerHeading': 'true', 'mobDisplay': 'LargeDots', 'mobDisplayScale': '1.0', 'showMobHeading': 'true', 'showMobs': 'false', 'showAnimals': 'false', 'showVillagers': 'false', 'showPets': 'false', 'showPlayers': 'true', 'fontScale': '1.0', 'showWaypointLabels': 'true', 'waypointLabelScale': '1.0', 'waypointIconScale': '1.0', 'locationFormatVerbose': 'true', 'locationFormat': 'xzyv', 'showWaypoints': 'true', 'showSelf': 'true', 'showGrid': 'true', 'showCaves': 'true', 'showEntityNames': 'false', 'preferredMapType': 'day', 'zoomLevel': '0', 'configVersion': '5.10.3'}}


def configure_journeymap_defaults():
    """Use one minimap and show players only in new JourneyMap settings."""
    folder = GAME
    for component in ('journeymap', 'config', '5.10'):
        folder = folder / component
        if folder.is_symlink() or folder.is_junction(): raise ValueError('Linked map settings are not allowed')
        folder.mkdir(exist_ok=True)
    for name, value in JOURNEYMAP_DEFAULTS.items():
        path = folder / name
        if path.is_symlink() or path.is_junction(): raise ValueError('Linked map settings are not allowed')
        if not path.exists():
            with path.open('x', encoding='utf-8') as output:
                json.dump(value, output, indent=2)
                output.write('\n')
    options = GAME / 'options.txt'
    if options.is_symlink() or options.is_junction(): raise ValueError('Linked game settings are not allowed')
    original = options.read_bytes()
    text = original.decode('utf-8')
    lines = text.splitlines()
    keys = {line.split(':', 1)[0] for line in lines if ':' in line}
    f8_used = any(':key.keyboard.f8' in line for line in lines if line.startswith('key_'))
    defaults = {
        'key_key.journeymap.map_toggle_alt': 'key.keyboard.unknown' if f8_used else 'key.keyboard.f8',
        'key_key.journeymap.zoom_in': 'key.keyboard.unknown',
        'key_key.journeymap.zoom_out': 'key.keyboard.unknown',
        'key_key.journeymap.minimap_type': 'key.keyboard.unknown',
        'key_key.journeymap.minimap_preset': 'key.keyboard.unknown',
        'key_key.journeymap.create_waypoint': 'key.keyboard.unknown',
        'key_key.journeymap.toggle_waypoints': 'key.keyboard.unknown',
        'key_key.journeymap.fullscreen_waypoints': 'key.keyboard.unknown',
        'key_key.journeymap.minimap_toggle_alt': 'key.keyboard.unknown',
    }
    added = [key + ':' + value for key, value in defaults.items() if key not in keys]
    if added:
        backup_dir = GAME / 'voltage-config-backups'
        if backup_dir.is_symlink() or backup_dir.is_junction(): raise ValueError('Linked settings backup is not allowed')
        backup_dir.mkdir(exist_ok=True)
        backup = backup_dir / ('options-before-journeymap-' + hashlib.sha256(original).hexdigest() + '.txt')
        if backup.exists() and backup.read_bytes() != original: raise ValueError('Settings backup differs')
        if not backup.exists(): backup.write_bytes(original)
        temp = GAME / '.voltage-journeymap-options.tmp'
        if temp.exists() or temp.is_symlink(): raise ValueError('Temporary options already exist')
        try:
            temp.write_text(text.rstrip('\r\n') + '\n' + '\n'.join(added) + '\n', encoding='utf-8')
            os.replace(temp, options)
        finally: temp.unlink(missing_ok=True)


BASE_ID = '1.20.1'
PROFILE_URL = 'https://piston-meta.mojang.com/v1/packages/06646a0a4e6cbc6a15de4a485df9b26d6aaad2b5/1.20.1.json'
PROFILE_HASH = 'e55ca1e21bee48414feb29bb6b908af1226da6f08aa3924c145ca47782decf10'
OLD_PROFILE_HASH = '42216ecdc09082927ca5429820f39ca48141b783aa8cf2c0cb318bc6ef3f5c6a'
FORGE_PROFILE_HASH = 'c8e1b6eb02f0d72e5be8c55ace50bc10aa2c20f082e41b0d32e7d16cc28b7b56'


def install_batch(jobs, workers=6, preserve=False, object_caches=()):
    """Fast stat-cached verification pass, bounded HTTPS connections, atomic verified downloads."""
    pending = []
    total = len(jobs)
    cached = 0
    for entry in jobs.items():
        target, (url, expected, algorithm) = entry
        if not url.startswith('https://'):
            raise ValueError('HTTPS required')
        if verify_cache.matches(target, algorithm, expected):
            cached += 1
        else:
            pending.append(entry)
    if not pending:
        reporter.maximum(total)
        reporter.current(total)
        return

    local = threading.local()
    sessions = []

    def process(entry):
        target, (url, expected, algorithm) = entry
        if target.is_file():
            if digest(target, algorithm).lower() == expected.lower():
                verify_cache.record(target, algorithm, expected)
                return
            if preserve:
                raise ValueError('Changed mod preserved: ' + target.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        # A previous Minecraft install may already have this official sound or texture.
        # Copy just the hash-named public asset; never touch profiles, saves or account files.
        if object_caches and target.name == expected and re.fullmatch('[0-9a-f]{40}', expected):
            for cache in object_caches:
                candidate = cache / expected[:2] / expected
                tmp = None
                try:
                    if not candidate.is_file(): continue
                    with candidate.open('rb') as source, tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as dest:
                        tmp = Path(dest.name)
                        shutil.copyfileobj(source, dest, 256 * 1024)
                    if digest(tmp, 'sha1') == expected:
                        os.replace(tmp, target)
                        verify_cache.record(target, 'sha1', expected)
                        return
                except (FileNotFoundError, PermissionError):
                    pass
                finally:
                    if tmp is not None: tmp.unlink(missing_ok=True)
        if not hasattr(local, 'session'):
            local.session = requests.Session()
            sessions.append(local.session)
        for attempt in range(3):
            tmp = None
            try:
                with local.session.get(url, stream=True, timeout=(10, 35)) as response:
                    response.raise_for_status()
                    h = hashlib.new(algorithm)
                    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
                        tmp = Path(f.name)
                        for block in response.iter_content(256 * 1024):
                            f.write(block)
                            h.update(block)
                    if h.hexdigest().lower() != expected.lower():
                        raise ValueError('Invalid checksum: ' + target.name)
                os.replace(tmp, target)
                verify_cache.record(target, algorithm, expected)
                return
            except (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError):
                if attempt == 2: raise
            finally:
                if tmp is not None: tmp.unlink(missing_ok=True)

    reporter.maximum(total)
    if cached:
        reporter.current(cached)
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            work = [pool.submit(process, entry) for entry in pending]
            try:
                for n, result in enumerate(as_completed(work), cached + 1):
                    result.result()
                    reporter.current(n)
            except BaseException:
                for result in work: result.cancel()
                raise
    finally:
        for session in sessions: session.close()


def add_libraries(jobs, profile):
    for lib in profile['libraries']:
        if 'rules' in lib and not _mcl().install.parse_rule_list(lib['rules'], {}): continue
        artifact = lib['downloads']['artifact']
        jobs[GAME / 'libraries' / artifact['path']] = artifact['url'], artifact['sha1'], 'sha1'


def install_pinned_game():
    if VERSION != '1.20.1-forge-47.4.28': return False
    def version_file(version, ext):
        return GAME / 'versions' / version / (version + ext)
    profile_path = version_file(BASE_ID, '.json')
    if not profile_path.is_file():
        install_batch({profile_path: (PROFILE_URL, PROFILE_HASH, 'sha256')})
    raw = profile_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() not in (OLD_PROFILE_HASH, PROFILE_HASH):
        # Restore only our pinned managed profile before interpreting any paths or URLs.
        install_batch({profile_path: (PROFILE_URL, PROFILE_HASH, 'sha256')})
        raw = profile_path.read_bytes()
    base = json.loads(raw)
    fp = version_file(VERSION, '.json')
    forge_built = GAME / 'libraries/net/minecraftforge/forge' / VERSION.replace('-forge-', '-')
    def forge_complete():
        return fp.is_file() and all((forge_built / ('forge-' + VERSION.replace('-forge-', '-') + '-' + end + '.jar')).is_file() for end in ('client', 'universal'))
    profile_ok = verify_or_check(fp, 'sha256', FORGE_PROFILE_HASH)
    # Forge's installer needs the vanilla client JAR before it runs processors.
    vanilla = version_file(BASE_ID, '.jar')
    client = base['downloads']['client']
    index = base['assetIndex']
    index_file = GAME / 'assets/indexes' / (base['assets'] + '.json')
    logger = base['logging']['client']['file']
    install_batch({vanilla: (client['url'], client['sha1'], 'sha1'),
                   index_file: (index['url'], index['sha1'], 'sha1')})
    if not profile_ok or not forge_complete():
        installer = ROOT / '.downloads' / LOCK['loader_installer']['filename']
        get_verified(LOCK['loader_installer']['url'], installer, LOCK['loader_installer']['sha512'])
        settings = GAME / 'launcher_profiles.json'
        if not settings.exists(): settings.write_text('{"profiles":{}}', encoding='utf-8')
        say('Installing Forge ' + LOCK['forge'])
        reporter.busy()
        with (GAME / 'forge-install.log').open('w', encoding='utf-8') as log:
            subprocess.run([str(JAVA), '-jar', str(installer), '--installClient', str(GAME)],
                           cwd=str(GAME), stdout=log, stderr=subprocess.STDOUT, check=True)
        if not forge_complete() or not verify_or_check(fp, 'sha256', FORGE_PROFILE_HASH):
            raise ValueError('Forge installer did not produce the expected profile')
    # The Forge profile inherits the exact same client JAR. Use the verified local file.
    child_jar = version_file(VERSION, '.jar')
    if not verify_or_check(child_jar, 'sha1', client['sha1']):
        with tempfile.NamedTemporaryFile(dir=fp.parent, delete=False) as f: tmp = Path(f.name)
        try:
            shutil.copyfile(vanilla, tmp)
            if digest(tmp, 'sha1') != client['sha1']: raise ValueError('Incomplete Minecraft client')
            os.replace(tmp, child_jar)
            verify_cache.record(child_jar, 'sha1', client['sha1'])
        finally: tmp.unlink(missing_ok=True)
    jobs = {GAME / 'assets/log_configs' / logger['id']: (logger['url'], logger['sha1'], 'sha1')}
    add_libraries(jobs, base)
    add_libraries(jobs, json.loads(fp.read_bytes()))
    for item in json.loads(index_file.read_bytes())['objects'].values():
        h = item['hash']
        jobs[GAME / 'assets/objects' / h[:2] / h] = ('https://resources.download.minecraft.net/' + h[:2] + '/' + h, h, 'sha1')
    say('Checking Forge libraries and game assets')
    roots = [ROOT / 'client-offline/assets/objects']
    if os.environ.get('APPDATA'):
        roots.append(Path(os.environ['APPDATA']) / '.minecraft/assets/objects')
    install_batch(jobs, workers=8, object_caches=[p for p in roots if p.is_dir()])
    return True


def prepare_base_game(progress):
    say('Checking Forge libraries and game assets')
    if install_pinned_game():
        return
    reporter.busy()
    say('Installing Minecraft ' + LOCK['minecraft'])
    _mcl().install.install_minecraft_version(LOCK['minecraft'], str(GAME), callback=progress)
    neo_json = GAME / 'versions' / VERSION / (VERSION + '.json')
    if not neo_json.is_file():
        installer = ROOT / '.downloads' / LOCK['loader_installer']['filename']
        get_verified(LOCK['loader_installer']['url'], installer, LOCK['loader_installer']['sha512'])
        profiles = GAME / 'launcher_profiles.json'
        if not profiles.exists():
            profiles.write_text('{"profiles":{}}', encoding='utf-8')
        say('Installing Forge ' + LOCK['forge'])
        reporter.busy()
        with (GAME / 'forge-install.log').open('w', encoding='utf-8') as log:
            subprocess.run([str(JAVA), '-jar', str(installer), '--installClient', str(GAME)],
                           cwd=str(GAME), stdout=log, stderr=subprocess.STDOUT, check=True)
    if not neo_json.is_file():
        raise RuntimeError('Forge did not create its client profile')
    say('Checking Forge libraries and game assets')
    reporter.busy()
    _mcl().install.install_minecraft_version(VERSION, str(GAME), callback=progress)


def prepare():
    ensure_java()
    GAME.mkdir(parents=True, exist_ok=True)
    verify_cache.load()
    progress = {'setStatus': status, 'setMax': reporter.maximum, 'setProgress': reporter.current}
    started = time.perf_counter()
    prepare_base_game(progress)
    say(f'VOLTAGE_TIME base_game_seconds={time.perf_counter()-started:.2f}')
    started = time.perf_counter()
    mods = [m for m in LOCK['mods'] if m['side'] != 'server']
    mod_dir = GAME / 'mods'
    mod_dir.mkdir(exist_ok=True)
    for old_name, old_hash in (
        (OLD_LOCAL_MOD, OLD_LOCAL_MOD_HASH),
        (PREVIOUS_LOCAL_MOD, PREVIOUS_LOCAL_MOD_HASH),
        (V2_LOCAL_MOD, V2_LOCAL_MOD_HASH),
        (V4_LOCAL_MOD, V4_LOCAL_MOD_HASH),
        (V5_LOCAL_MOD, V5_LOCAL_MOD_HASH),
        (V6_LOCAL_MOD, V6_LOCAL_MOD_HASH),
        (V7_LOCAL_MOD, V7_LOCAL_MOD_HASH),
        (V8_LOCAL_MOD, V8_LOCAL_MOD_HASH),
    ):
        old_mod = mod_dir / old_name
        if not old_mod.exists(): continue
        if digest(old_mod, 'sha512') != old_hash:
            raise ValueError('Existing VOLTAGE interface mod has changed; preserved')
        backup = GAME / 'previous-voltage-mods'
        if backup.is_symlink() or backup.is_junction(): raise ValueError('Linked VOLTAGE backup directory is not allowed')
        backup.mkdir(exist_ok=True)
        old_backup = backup / old_name
        if old_backup.is_symlink() or old_backup.is_junction(): raise ValueError('Linked VOLTAGE backup file is not allowed')
        if old_backup.exists() and digest(old_backup, 'sha512') != old_hash:
            raise ValueError('Previous VOLTAGE interface backup has changed; preserved')
        if not old_backup.exists(): shutil.copyfile(old_mod, old_backup)
        old_mod.unlink()
    expected = {m['filename']: m['hashes']['sha512'].lower() for m in mods}
    expected[LOCAL_MOD] = LOCAL_MOD_HASH
    migrate_managed_mods(mod_dir, expected)
    extra = [p.name for p in mod_dir.glob('*.jar') if p.name not in expected]
    if extra:
        raise ValueError('Unmanaged mods preserved: ' + ', '.join(extra))
    say('Checking modpack')
    install_batch({mod_dir / m['filename']: (m['url'], m['hashes']['sha512'].lower(), 'sha512')
                   for m in mods}, workers=4, preserve=True)
    source_mod = HERE / LOCAL_MOD
    target_mod = mod_dir / LOCAL_MOD
    if not verify_or_check(source_mod, 'sha512', LOCAL_MOD_HASH):
        raise ValueError('VOLTAGE interface mod is missing or damaged')
    if target_mod.exists():
        if not verify_or_check(target_mod, 'sha512', LOCAL_MOD_HASH):
            raise ValueError('Existing VOLTAGE interface mod has changed; preserved')
    else:
        shutil.copyfile(source_mod, target_mod)
        verify_cache.record(target_mod, 'sha512', LOCAL_MOD_HASH)
    need_override = [n for n in ('options.txt', 'servers.dat', 'voltage-client.json') if not (GAME / n).exists()]
    servers_path = GAME / 'servers.dat'
    check_gz_servers = servers_path.is_file() and servers_path.stat().st_size < 4096 and servers_path.read_bytes().startswith(b'\x1f\x8b')
    if need_override or check_gz_servers:
        with zipfile.ZipFile(PACK) as archive:
            for name in ('options.txt', 'servers.dat', 'voltage-client.json'):
                target = GAME / name
                if not target.exists():
                    data = archive.read('overrides/' + name)
                    target.write_bytes(gzip.decompress(data) if name == 'servers.dat' and data.startswith(b'\x1f\x8b') else data)
                elif name == 'servers.dat' and check_gz_servers:
                    data = archive.read('overrides/' + name)
                    if target.read_bytes() == data and data.startswith(b'\x1f\x8b'):
                        target.write_bytes(gzip.decompress(data))
    apply_language_preference()
    apply_client_model_compatibility()
    configure_journeymap_defaults()
    apply_startup_performance_configs()
    inventory = GAME / 'voltage-managed-mods.json'
    desired_inv = json.dumps(expected, sort_keys=True)
    if not inventory.is_file() or inventory.read_text(encoding='utf-8') != desired_inv:
        draft = GAME / '.voltage-managed-mods.tmp'
        draft.write_text(desired_inv, encoding='utf-8')
        os.replace(draft, inventory)
    configure_player_radar()
    verify_cache.save()
    say(f'VOLTAGE_TIME modpack_seconds={time.perf_counter()-started:.2f}')
    say('Client preparation complete')
    reporter.complete()


def offline_uuid(name):
    raw = hashlib.md5(('OfflinePlayer:' + name).encode('utf-8')).digest()
    return str(uuid.UUID(bytes=raw, version=3))


def auth_server():
    config = json.loads((HERE / 'endpoint.json').read_text(encoding='utf-8'))
    url = config['auth_url'].rstrip('/')
    parsed = urlsplit(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or not parsed.hostname:
        raise ValueError('Invalid account server address')
    if parsed.scheme != 'https' and not (parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1', 'localhost', '::1')):
        raise ValueError('Account server requires HTTPS outside localhost')
    if not parsed.path.endswith('/authlib-injector'):
        raise ValueError('Invalid account server path')
    return url


def server_address():
    config = json.loads((HERE / 'endpoint.json').read_text(encoding='utf-8'))
    address = config['server_address']
    if not isinstance(address, str) or len(address) > 260:
        raise ValueError('Invalid game server address')
    match = re.fullmatch(r'([A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?):([0-9]{1,5})', address)
    if not match or not 1 <= int(match.group(2)) <= 65535:
        raise ValueError('Invalid game server address')
    return address


def auto_join_enabled(cli_flag=False):
    if cli_flag:
        return True
    pref = HERE / 'auto-join.txt'
    if pref.is_symlink() or pref.is_junction() or not pref.is_file():
        return False
    try:
        return pref.read_text(encoding='ascii').strip().lower() in ('1', 'true', 'yes', 'on')
    except (OSError, UnicodeDecodeError):
        return False


class LaunchError(RuntimeError):
    def __init__(self, code, detail=''):
        super().__init__(detail)
        self.code = code


def authenticate(name, password):
    if not re.fullmatch(r'[A-Za-z0-9_]{3,16}', name) or not 12 <= len(password) <= 256:
        raise LaunchError('AUTH_INPUT')
    url = auth_server()
    body = {'agent': {'name': 'Minecraft', 'version': 1}, 'username': name, 'password': password,
            'clientToken': uuid.uuid4().hex, 'requestUser': True}
    with requests.Session() as session:
        try:
            response = session.post(url + '/authserver/authenticate', json=body,
                                    timeout=(10, 30), allow_redirects=False)
        except requests.RequestException as exc:
            raise LaunchError('AUTH_NETWORK', type(exc).__name__) from None
        if response.status_code == 429:
            raise LaunchError('AUTH_RATE_LIMIT')
        try:
            data = response.json()
        except ValueError:
            data = None
        if response.status_code == 403 and isinstance(data, dict):
            message = data.get('errorMessage')
            if (data.get('error') == 'ForbiddenOperationException' and isinstance(message, str)
                    and message.startswith('Invalid credentials.')):
                raise LaunchError('AUTH_CREDENTIALS')
        if response.status_code != 200 or not isinstance(data, dict):
            raise LaunchError('AUTH_SERVICE', f'HTTP {response.status_code}')
        profile = data.get('selectedProfile')
        token = data.get('accessToken')
        try:
            if not isinstance(profile, dict) or not isinstance(token, str) or not token:
                raise ValueError
            canonical_name = profile.get('name')
            if not isinstance(canonical_name, str) or canonical_name.casefold() != name.casefold():
                raise ValueError
            uuid.UUID(profile['id'])
        except (ValueError, KeyError, TypeError, AttributeError):
            raise LaunchError('AUTH_PROFILE') from None
        # Reuse the warm keep-alive TLS connection to prefetch authlib-injector metadata
        # so the JVM does not stall doing a separate synchronous HTTPS request on boot.
        prefetched = None
        try:
            meta_resp = session.get(url, timeout=(3, 5), allow_redirects=False)
            if meta_resp.status_code == 200 and 2 <= len(meta_resp.content) <= 65536:
                json.loads(meta_resp.content.decode('utf-8'))
                prefetched = base64.b64encode(meta_resp.content).decode('ascii')
        except Exception:
            prefetched = None
    return url, profile, token, prefetched


def build_cached_command(options):
    """Cache the Forge classpath & argument template to skip mcl.command resolution on warm launches."""
    cache_path = GAME / '.voltage-cmd-cache.json'
    ver_json = GAME / 'versions' / VERSION / (VERSION + '.json')
    base_json = GAME / 'versions' / BASE_ID / (BASE_ID + '.json')
    sig = None
    try:
        st_v = os.lstat(ver_json)
        st_b = os.lstat(base_json)
        sig = [VERSION, str(JAVA), str(GAME), st_v.st_size, st_v.st_mtime_ns, st_b.st_size, st_b.st_mtime_ns]
    except OSError:
        sig = None

    sentinel_jvm = ['-Dvoltage.sentinel=1']
    template = None
    if sig is not None and cache_path.is_file() and not cache_path.is_symlink() and not cache_path.is_junction():
        try:
            cached = json.loads(cache_path.read_text(encoding='utf-8'))
            if cached.get('sig') == sig and isinstance(cached.get('cmd'), list) and '-Dvoltage.sentinel=1' in cached['cmd']:
                template = cached['cmd']
        except (OSError, ValueError, UnicodeDecodeError):
            template = None

    if template is None:
        tpl_opts = dict(options)
        tpl_opts['username'] = '__VOLT_USER__'
        tpl_opts['uuid'] = '__VOLT_UUID__'
        tpl_opts['token'] = '__VOLT_TOKEN__'
        tpl_opts['jvmArguments'] = sentinel_jvm
        template = _mcl().command.get_minecraft_command(VERSION, str(GAME), tpl_opts)
        if sig is not None and '-Dvoltage.sentinel=1' in template:
            tmp = cache_path.with_suffix('.tmp')
            try:
                tmp.write_text(json.dumps({'sig': sig, 'cmd': template}, separators=(',', ':')), encoding='utf-8')
                os.replace(tmp, cache_path)
            except OSError:
                tmp.unlink(missing_ok=True)

    out = []
    for arg in template:
        if arg == '-Dvoltage.sentinel=1':
            out.extend(options['jvmArguments'])
        elif arg == '__VOLT_USER__':
            out.append(options['username'])
        elif arg == '__VOLT_UUID__':
            out.append(options['uuid'])
        elif arg == '__VOLT_TOKEN__':
            out.append(options['token'])
        else:
            out.append(arg)
    return out


def launch_authenticated(name, password, auto_join=False):
    global _say_buffer
    agent = HERE / 'authlib-injector.jar'
    if not agent.is_file() or digest(agent, 'sha256') != AGENT_HASH:
        raise LaunchError('PREPARE', 'Account component is missing or damaged')
    reporter.busy()
    say('Authenticating account')
    overlap = (GAME / 'voltage-managed-mods.json').is_file() and JAVA.is_file()
    prep_future = None
    prep_pool = None
    buffered = []
    if overlap:
        with _say_lock:
            _say_buffer = buffered
        prep_pool = ThreadPoolExecutor(max_workers=1)
        prep_future = prep_pool.submit(prepare)
    try:
        try:
            url, profile, token, prefetched = authenticate(name, password)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise LaunchError('AUTH_SERVICE', type(exc).__name__) from None
        finally:
            password = None
        say('Account authenticated')
        if prep_future is not None:
            try:
                prep_future.result()
            except Exception as exc:
                raise LaunchError('PREPARE', str(exc)) from None
            finally:
                with _say_lock:
                    _say_buffer = None
                flush_say_buffer(buffered)
        else:
            try:
                prepare()
            except Exception as exc:
                raise LaunchError('PREPARE', str(exc)) from None
    finally:
        with _say_lock:
            _say_buffer = None
        if prep_pool is not None:
            prep_pool.shutdown(wait=True)

    addr = server_address()
    jvm_args = build_jvm_tuning() + [
        '-Dvoltage.address=' + addr,
        '-javaagent:' + str(agent) + '=' + url,
    ]
    if prefetched:
        jvm_args.append('-Dauthlibinjector.yggdrasil.prefetched=' + prefetched)
    options = {'username': profile['name'], 'uuid': profile['id'], 'token': token,
        'executablePath': str(JAVA), 'launcherName': 'VOLTAGE', 'launcherVersion': '0.27-hub',
        'gameDirectory': str(GAME), 'jvmArguments': jvm_args}
    try:
        command = build_cached_command(options)
    except Exception as exc:
        raise LaunchError('GAME', type(exc).__name__) from None
    if auto_join_enabled(auto_join):
        command = list(command) + ['--quickPlayMultiplayer', addr]
    reporter.complete()
    say('Starting VOLTAGE as ' + profile['name'])
    try:
        result = subprocess.run(command, cwd=str(GAME))
    except OSError as exc:
        raise LaunchError('GAME', type(exc).__name__) from None
    if result.returncode:
        raise LaunchError('GAME', f'Minecraft exited with code {result.returncode}')


def launch(name, auto_join=False):
    if not re.fullmatch(r'[A-Za-z0-9_]{3,16}', name):
        raise ValueError('Nickname must contain 3–16 Latin letters, numbers or underscores')
    prepare()
    addr = server_address()
    options = {
        'username': name, 'uuid': offline_uuid(name), 'token': '0',
        'executablePath': str(JAVA), 'launcherName': 'VOLTAGE',
        'launcherVersion': '0.27-local', 'gameDirectory': str(GAME),
        'jvmArguments': build_jvm_tuning() + ['-Dvoltage.address=' + addr],
    }
    command = build_cached_command(options)
    if auto_join_enabled(auto_join):
        command = list(command) + ['--quickPlayMultiplayer', addr]
    say('Starting VOLTAGE as ' + name)
    result = subprocess.run(command, cwd=str(GAME))
    if result.returncode:
        raise RuntimeError(f'Minecraft exited with code {result.returncode}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'launch', 'launch-auth', 'uuid'])
    parser.add_argument('--name', default='Manyun')
    parser.add_argument('--auto-join', action='store_true')
    args = parser.parse_args()
    if args.action == 'uuid':
        print(offline_uuid(args.name))
        return
    lock = (ROOT / '.game.lock').open('a+b')
    try:
        if lock.tell() == 0: lock.write(b'0'); lock.flush()
        lock.seek(0)
        try: msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc: raise LaunchError('BUSY') from exc
        try:
            if args.action == 'prepare': prepare()
            elif args.action == 'launch': launch(args.name, auto_join=args.auto_join)
            else:
                try:
                    password = sys.stdin.buffer.readline(4097).decode('utf-8').rstrip('\r\n')
                except UnicodeDecodeError:
                    raise LaunchError('AUTH_INPUT') from None
                launch_authenticated(args.name, password, auto_join=args.auto_join)
        finally:
            lock.seek(0); msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    finally:
        lock.close()


if __name__ == '__main__':
    try:
        main()
    except LaunchError as exc:
        print('VOLTAGE_FAILURE:' + exc.code, flush=True)
        if str(exc):
            print('VOLTAGE ERROR: ' + str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
    except Exception as exc:
        print('VOLTAGE_FAILURE:UNEXPECTED', flush=True)
        print('VOLTAGE ERROR: ' + str(exc), file=sys.stderr, flush=True)
        sys.exit(1)
