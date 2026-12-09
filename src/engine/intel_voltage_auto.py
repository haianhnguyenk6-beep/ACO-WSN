"""Nonblocking first-use loader for the **real** Intel Berkeley voltage readings.

This module deliberately never synthesizes a sensor reading. A bundled
user-provided measured log is used immediately when present (without Internet).
If missing, the Intel Lab page attempts a verified download and caches it locally.
If both upstreams fail, the existing manual import is retained. This does not modify the historical frozen research benchmark.
"""
from __future__ import annotations
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile, BadZipFile
from threading import Lock, Thread
import gzip
import hashlib
import json
import os
import shutil
import tempfile
DATA = Path(__file__).resolve().parent / 'data' / 'intel_lab'
TARGET = DATA / 'data.txt.gz'
PROVENANCE = DATA / 'VOLTAGE_SOURCE.json'
MAX_COMPRESSED = 55000000
MAX_RAW = 235000000
SOURCES = (('Intel Berkeley Lab (MIT)', 'https://db.csail.mit.edu/labdata/data.txt.gz', 'gzip'), ('Intel Berkeley Lab (MIT alternate host)', 'https://db.lcs.mit.edu/labdata/data.txt.gz', 'gzip'), ('Intel_Lab_Data GitHub mirror (linsea423)', 'https://raw.githubusercontent.com/linsea423/Intel_Lab_Data/master/data.zip', 'zip'))
_LOCK = Lock()
_STATE = {'state': 'idle', 'source': None, 'error': None, 'bytes_downloaded': 0}
_ATTEMPTED = False

def state():
    with _LOCK:
        result = dict(_STATE)
    if TARGET.is_file() and TARGET.stat().st_size > 100:
        result['state'] = 'ready'
        result['size_bytes'] = TARGET.stat().st_size
    return result

def _update(**kw):
    with _LOCK:
        _STATE.update(kw)

def _transfer(url: str, output: Path):
    req = Request(url, headers={'User-Agent': 'ACO-WSN-Bai-Tap-Lon/1.0', 'Accept': 'application/octet-stream'})
    total = 0
    with urlopen(req, timeout=25) as response, output.open('wb') as dst:
        while True:
            chunk = response.read(262144)
            if not chunk:
                break
            total += len(chunk)
            if total > MAX_COMPRESSED:
                raise ValueError('File tải về vượt quá giới hạn 55 MB')
            dst.write(chunk)
            _update(bytes_downloaded=total)
    if total < 800:
        raise ValueError('File tải về không đầy đủ')
    return total

def _zip_to_gzip(zipped: Path, dst: Path):
    """Convert mirrored data.zip (which contains raw data.txt) to data.txt.gz.

    Only reads the named log file, never extracts arbitrary archive paths.
    """
    with ZipFile(zipped) as archive:
        candidates = [x for x in archive.infolist() if not x.is_dir() and Path(x.filename).name.lower() == 'data.txt']
        if len(candidates) != 1:
            raise ValueError('Bản sao ZIP không chứa đúng một data.txt')
        entry = candidates[0]
        if entry.file_size > MAX_RAW:
            raise ValueError('ZIP vượt dung lượng giải nén cho phép')
        with archive.open(entry) as src, gzip.open(dst, 'wb', compresslevel=6) as out:
            total = 0
            while chunk := src.read(262144):
                total += len(chunk)
                if total > MAX_RAW:
                    raise ValueError('ZIP exceeds decompressed size limit')
                out.write(chunk)

def _validate(gz: Path):
    if gz.stat().st_size > MAX_COMPRESSED:
        raise ValueError('data.txt.gz quá lớn')
    raw_bytes = 0
    valid = 0
    dates = set()
    from intel_lab import voltage_lines
    for line in voltage_lines(gz, MAX_RAW):
        raw_bytes += len(line.encode('utf-8', 'replace'))
        if raw_bytes > MAX_RAW:
            raise ValueError('Log giải nén vượt giới hạn')
        parts = line.split()
        if len(parts) != 8 or len(parts[0]) != 10 or parts[0][4] != '-':
            continue
        try:
            mote = int(parts[3])
            voltage = float(parts[7])
            if 1 <= mote <= 54 and 1.5 <= voltage <= 3.5:
                valid += 1
                dates.add(parts[0])
        except (ValueError, OverflowError):
            continue
    if valid < 20 or len(dates) < 1:
        raise ValueError('Log không có đủ số đo điện áp Intel Lab')
    return {'valid_voltage_records': valid, 'dates': len(dates), 'raw_bytes': raw_bytes}

def _worker():
    DATA.mkdir(parents=True, exist_ok=True)
    errors = []
    for label, url, format_ in SOURCES:
        if TARGET.exists() and TARGET.stat().st_size > 100:
            _update(state='ready', error=None)
            return
        _update(source=label, bytes_downloaded=0)
        work = Path(tempfile.mkdtemp(prefix='.intel_voltage_', dir=DATA))
        try:
            raw = work / 'download.bin'
            _transfer(url, raw)
            if format_ == 'zip':
                candidate = work / 'data.txt.gz'
                _zip_to_gzip(raw, candidate)
            else:
                candidate = raw
            validation = _validate(candidate)
            if TARGET.exists() and TARGET.stat().st_size > 100:
                _update(state='ready', error=None)
                return
            digest = hashlib.sha256(candidate.read_bytes()).hexdigest()
            metadata = {'filename': 'data.txt.gz', 'source_name': label, 'source_url': url, 'sha256': digest, 'size_bytes': candidate.stat().st_size, 'dataset': 'Intel Berkeley Research Lab 2004', 'measured_voltage_not_energy': True, **validation}
            os.replace(candidate, TARGET)
            PROVENANCE.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            from intel_lab import day_voltage
            day_voltage.cache_clear()
            _update(state='ready', error=None, source=label, bytes_downloaded=TARGET.stat().st_size)
            return
        except Exception as e:
            errors.append(label + ': ' + type(e).__name__ + ' ' + str(e)[:140])
        finally:
            shutil.rmtree(work, ignore_errors=True)
    _update(state='failed', error=' | '.join(errors))

def begin():
    """Start *once per server process*, after explicit Intel Lab page open.

    A user retry can be implemented by passing force=True but is unnecessary
    for the initial automatic on-page loading flow.
    """
    global _ATTEMPTED
    if TARGET.is_file() and TARGET.stat().st_size > 100:
        return state()
    with _LOCK:
        if _ATTEMPTED:
            return dict(_STATE)
        _ATTEMPTED = True
        _STATE.update(state='downloading', error=None, source=None, bytes_downloaded=0)
    Thread(target=_worker, name='intel-voltage-download', daemon=True).start()
    return state()
