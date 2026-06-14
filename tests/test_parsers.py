from inquest.parsers import (
    PARSERS,
    TOOL_SPECS,
    parse_amcache,
    parse_evtx,
    parse_malfind,
    parse_mft,
    parse_netscan,
)


def test_tool_specs_and_parsers_aligned():
    assert set(TOOL_SPECS) == set(PARSERS)


def test_parse_mft_normalises_timestamps():
    text = (
        "FullPath,FileName,ParentPath,IsDirectory,Extension,"
        "Created0x10,Created0x30,LastModified0x10,FileSize\n"
        r"C:\x.exe,x.exe,C:\,False,.exe,2020-01-05 02:11:09,2026-06-01 09:15:28,"
        "2026-06-01 09:15:28,100\n"
    )
    recs = parse_mft(text)
    assert recs[0]["si_created"] == "2020-01-05T02:11:09Z"
    assert recs[0]["fn_created"] == "2026-06-01T09:15:28Z"
    assert recs[0]["is_directory"] is False


def test_parse_amcache_lowercases_sha1():
    text = "FullPath,Name,SHA1,FileKeyLastWriteTimestamp\nC:\\a.exe,a.exe,ABCDEF,2026-06-01 09:00:00\n"
    recs = parse_amcache(text)
    assert recs[0]["sha1"] == "abcdef"


def test_parse_netscan_has_no_volume_fields():
    text = "Proto,LocalAddr,LocalPort,ForeignAddr,ForeignPort,State,PID,Owner\n"
    text += "TCPv4,10.0.0.1,49788,1.2.3.4,8443,ESTABLISHED,5012,svch0st.exe\n"
    recs = parse_netscan(text)
    assert recs[0]["state"] == "ESTABLISHED"
    assert "bytes" not in recs[0] and "volume" not in recs[0]


def test_parse_malfind_protection():
    text = "PID,Process,Protection,Notes\n6120,rundll32.exe,PAGE_EXECUTE_READWRITE,injected\n"
    recs = parse_malfind(text)
    assert "EXECUTE_READWRITE" in recs[0]["protection"]


def test_parse_evtx_fields():
    text = (
        "TimeCreated,EventId,Channel,Computer,MapDescription,NewProcessName,"
        "ParentProcessName,CommandLine,LogonType,IpAddress,TargetUserName\n"
        "2026-06-01 09:12:55,4688,Security,HRWS09,A new process,powershell.exe,"
        "WINWORD.EXE,enc,2,10.0.0.37,jdoe\n"
    )
    recs = parse_evtx(text)
    assert recs[0]["parent_process"] == "WINWORD.EXE"
    assert recs[0]["new_process"] == "powershell.exe"
