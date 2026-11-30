"""Tests for the terminal look (banner, colours)."""

from medu import __version__, ui
from medu.errors import MeduError

ESC = "\033["


def test_banner_shows_name_version_and_language():
    ui.setup(color=False)
    text = ui.banner("medumba")
    assert f"v{__version__}" in text
    assert "Mə̀dʉ̂mbɑ̀ → English" in text
    assert ESC not in text


def test_colours_only_when_enabled():
    ui.setup(color=False)
    assert ui.result("Emperor") == "Emperor"
    ui.setup(color=True)
    assert ESC in ui.result("Emperor")
    ui.setup(color=False)


def test_coloured_error_keeps_same_text():
    err = MeduError("E101", "unknown word 'zii'", 1, 4, hint="did you mean 'zi'?")
    plain = err.format("s.mdt", "mə zii.")
    coloured = err.format("s.mdt", "mə zii.", color=True)
    assert ESC not in plain and ESC in coloured
    import re
    assert re.sub(r"\033\[[0-9;]*m", "", coloured) == plain


def test_header_one_line():
    ui.setup(color=False)
    assert ui.header("medumba", "run") == f"Medu v{__version__} · run · Mə̀dʉ̂mbɑ̀"


def test_version_and_help_text():
    ui.setup(color=False)
    assert __version__ in ui.version_text()
    assert "CharlseEmpire Tech" in ui.version_text()
    text = ui.help_text(prompt_mode=True)
    for word in ("cls", "medu --version".split()[0], "issues", "mə kə̀ jʉ"):
        assert word in text


def test_command_line_flags(capsys):
    from medu import mode2
    assert mode2.main(["-v"]) == 0
    assert __version__ in capsys.readouterr().out
    assert mode2.main(["--help"]) == 0
    assert "Help and contact" in capsys.readouterr().out
    assert mode2.main(["-q", "translate", "samples/sentences.mdt"]) == 0
    assert "I am sleeping." in capsys.readouterr().out
    assert mode2.main(["no_such_file.mdt"]) == 1


def test_welcome_name_from_installer(tmp_path, monkeypatch):
    ui.setup(color=False)
    monkeypatch.setenv("MEDU_CONFIG_DIR", str(tmp_path))
    assert "Welcome" not in ui.banner()
    (tmp_path / "config.json").write_text('\ufeff{"name": "Joy"}', encoding="utf-8")
    assert "Welcome, Joy!" in ui.banner()
    assert "Welcome" not in ui.banner(hint=False)      # files: no greeting


def test_version_comparison():
    from medu import updater
    assert updater.is_newer("1.1.0", "1.0.0")
    assert updater.is_newer("v2.0.0", "1.9.9")
    assert not updater.is_newer("1.0.0", "1.0.0")
    assert not updater.is_newer("0.9.0", "1.0.0")


def test_release_assets_prefer_installer():
    from medu import updater
    r = updater._from_api({"tag_name": "v1.1.0", "body": "notes", "html_url": "u", "assets": [
        {"name": "medu.exe", "browser_download_url": "https://x/medu.exe"},
        {"name": "Medu-Setup-1.1.0.exe", "browser_download_url": "https://x/setup.exe"}]})
    assert r.version == "1.1.0" and r.setup_url.endswith("setup.exe") and r.exe_url


def test_upgrade_from_source_says_git_pull(capsys):
    from medu import updater
    assert updater.install() == 1
    assert "git pull" in capsys.readouterr().out


def test_card_lines_up_with_and_without_mark_cells(tmp_path, monkeypatch):
    from medu import textwidth
    ui.setup(color=False)
    monkeypatch.setenv("MEDU_CONFIG_DIR", str(tmp_path))
    for user in ("", "Joy", "A very long name that does not fit here"):
        (tmp_path / "config.json").write_text('{"name": "%s"}' % user, encoding="utf-8")
        for cells in (0, 1):                  # modern terminal / classic console
            textwidth.set_mark_cells(cells)
            for cols in (54, 60, 80, 200):
                for big in (False, True):
                    card = ui.welcome("medumba", 10, 0.1, big, cols).split("\n")
                    framed = [x for x in card if x and x[0] in "╭│╰"]
                    assert len({textwidth.width(x) for x in framed}) == 1
                    assert textwidth.width(framed[0]) < cols
    textwidth.set_mark_cells(0)
    assert "│" not in ui.welcome(cols=40)     # too narrow: no borders


def test_compact_card_is_short_and_logo_shows_once(tmp_path, monkeypatch):
    ui.setup(color=False)
    monkeypatch.setenv("MEDU_CONFIG_DIR", str(tmp_path))
    assert len(ui.welcome(cols=80).strip().split("\n")) <= 7
    assert ui.first_launch() and not ui.first_launch()


def test_caret_is_under_the_word_when_marks_take_a_cell():
    from medu import textwidth
    line = "mə kə̀ zii"
    assert textwidth.caret_offset(line, 7) == 6
    textwidth.set_mark_cells(1)
    assert textwidth.caret_offset(line, 7) == 7
    textwidth.set_mark_cells(0)


def test_portable_exe_is_found_under_both_names():
    from medu import updater
    for name in ("medu.exe", "Medu-1.0.1-portable.exe"):
        r = updater._from_api({"tag_name": "v1.0.1", "assets": [
            {"name": name, "browser_download_url": "https://x/p.exe"}]})
        assert r.exe_url and not r.setup_url
