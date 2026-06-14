"""Read-only forensic output parsers: raw tool text/CSV -> typed records.

Parsing happens here, before any agent sees the data, so each investigator
reasons over compact structured fields instead of megabytes of raw text — the
mechanism that prevents context-window degradation on large cases. Every parser
is a pure ``str -> list[dict]`` function and is unit-tested against fixtures.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any


def _rows(text: str) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(text))
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]


def _ts(value: str) -> str:
    value = (value or "").strip().replace("Z", "").replace("T", " ")
    if not value:
        return ""
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(value.split("+")[0].strip(), fmt)
            return dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue
    return value


def parse_mft(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "mft",
                "path": r.get("FullPath", ""),
                "name": r.get("FileName", ""),
                "is_directory": r.get("IsDirectory", "").lower() in ("true", "1", "yes"),
                "extension": r.get("Extension", ""),
                "si_created": _ts(r.get("Created0x10", "")),
                "fn_created": _ts(r.get("Created0x30", "")),
                "si_modified": _ts(r.get("LastModified0x10", "")),
                "size": r.get("FileSize", ""),
            }
        )
    return out


def parse_amcache(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "amcache",
                "path": r.get("FullPath", ""),
                "name": r.get("Name", ""),
                "sha1": (r.get("SHA1", "") or "").lower(),
                "last_write": _ts(r.get("FileKeyLastWriteTimestamp", "")),
            }
        )
    return out


def parse_prefetch(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "prefetch",
                "executable": r.get("ExecutableName", ""),
                "source": r.get("SourceFilename", ""),
                "run_count": r.get("RunCount", ""),
                "last_run": _ts(r.get("LastRun", "")),
            }
        )
    return out


def parse_evtx(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "evtx",
                "time": _ts(r.get("TimeCreated", "")),
                "event_id": r.get("EventId", ""),
                "channel": r.get("Channel", "Security"),
                "computer": r.get("Computer", ""),
                "description": r.get("MapDescription", ""),
                "new_process": r.get("NewProcessName", ""),
                "parent_process": r.get("ParentProcessName", ""),
                "command_line": r.get("CommandLine", ""),
                "logon_type": r.get("LogonType", ""),
                "ip_address": r.get("IpAddress", ""),
                "target_user": r.get("TargetUserName", ""),
            }
        )
    return out


def parse_pslist(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "memory_pslist",
                "pid": r.get("PID", ""),
                "ppid": r.get("PPID", ""),
                "name": r.get("ImageFileName", ""),
                "path": r.get("Path", ""),
                "create_time": _ts(r.get("CreateTime", "")),
                "exit_time": _ts(r.get("ExitTime", "")),
            }
        )
    return out


def parse_netscan(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "memory_netscan",
                "proto": r.get("Proto", ""),
                "local_addr": r.get("LocalAddr", ""),
                "local_port": r.get("LocalPort", ""),
                "foreign_addr": r.get("ForeignAddr", ""),
                "foreign_port": r.get("ForeignPort", ""),
                "state": r.get("State", ""),
                "pid": r.get("PID", ""),
                "owner": r.get("Owner", ""),
            }
        )
    return out


def parse_malfind(text: str) -> list[dict[str, Any]]:
    out = []
    for r in _rows(text):
        out.append(
            {
                "artifact": "memory_malfind",
                "pid": r.get("PID", ""),
                "process": r.get("Process", ""),
                "protection": r.get("Protection", ""),
                "notes": r.get("Notes", ""),
            }
        )
    return out


PARSERS = {
    "mft": parse_mft,
    "amcache": parse_amcache,
    "prefetch": parse_prefetch,
    "evtx": parse_evtx,
    "pslist": parse_pslist,
    "netscan": parse_netscan,
    "malfind": parse_malfind,
}

#: tool_key -> (logical evidence name, simulated binary, fixture file)
TOOL_SPECS = {
    "mft": ("mft", "MFTECmd.exe", "mft.csv"),
    "amcache": ("amcache", "AmcacheParser.exe", "amcache.csv"),
    "prefetch": ("prefetch", "PECmd.exe", "prefetch.csv"),
    "evtx": ("evtx", "EvtxECmd.exe", "evtx_security.csv"),
    "pslist": ("pslist", "vol.py windows.pslist", "vol_pslist.txt"),
    "netscan": ("netscan", "vol.py windows.netscan", "vol_netscan.txt"),
    "malfind": ("malfind", "vol.py windows.malfind", "vol_malfind.txt"),
}
