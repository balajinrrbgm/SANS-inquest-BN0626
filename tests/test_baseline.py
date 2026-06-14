from inquest.baseline import Baseline


def test_known_good_by_sha1():
    v = Baseline().classify(name="svchost.exe", path=r"C:\Windows\System32\svchost.exe",
                            sha1="3F3B1A2C4D5E6F70819A2B3C4D5E6F7081920304")
    assert v.verdict == "known_good"


def test_known_good_by_path():
    v = Baseline().classify(name="svchost.exe", path=r"C:\Windows\System32\svchost.exe")
    assert v.verdict == "known_good"


def test_known_bad_name_takes_priority():
    v = Baseline().classify(name="m.exe", path=r"C:\ProgramData\m.exe")
    assert v.verdict == "known_bad"


def test_unknown():
    v = Baseline().classify(name="svch0st.exe", path=r"C:\ProgramData\svch0st.exe",
                            sha1="9e1f4c7a2b8d3e6f0a1c5b9d2e4f6a8c0b1d3e5f")
    assert v.verdict == "unknown"
