from klikangin.__main__ import main


def test_main_returns_success():
    assert main() == 0


def test_main_prints_startup_message(capsys):
    main()

    captured = capsys.readouterr()

    assert "KlikAngin" in captured.out
    assert "Development environment initialized." in captured.out
    assert captured.err == ""
