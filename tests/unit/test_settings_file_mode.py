# Shelfcloud project - https://shelfcloud.cc - bart@schelstraete.org
"""settings.json holds the token, so no other plugin may ever read it."""

import json
import os
import stat

from test_badge_settings import main


def test_the_temporary_file_is_private_from_the_start(tmp_path, monkeypatch):
    path = str(tmp_path / "settings.json")
    modes = []
    real = json.dump

    def dump(data, handle, **kwargs):
        modes.append(stat.S_IMODE(os.fstat(handle.fileno()).st_mode))
        real(data, handle, **kwargs)

    # a leftover of a crash, readable for everybody
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        handle.write("old and much longer than the new one")
    os.chmod(path + ".tmp", 0o644)
    monkeypatch.setattr(main.json, "dump", dump)

    main.Plugin._write_json(path, {"a": 1})

    assert modes == [0o600]
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600
    with open(path, encoding="utf-8") as handle:
        assert json.load(handle) == {"a": 1}
