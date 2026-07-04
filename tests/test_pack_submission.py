from pathlib import Path

from tools import pack_submission

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_pack_and_self_check(tmp_path: Path):
    tarball = pack_submission.pack(
        main_py_src=REPO_ROOT / "submission" / "main.py",
        deck_csv_src=REPO_ROOT / "submission" / "deck.csv",
        build_dir=tmp_path / "build",
        tarball_path=tmp_path / "submission.tar.gz",
    )
    assert tarball.exists()

    import tarfile

    with tarfile.open(tarball, "r:gz") as tar:
        names = tar.getnames()
    assert "main.py" in names
    assert "deck.csv" in names
    assert any(n.startswith("cg") for n in names)
    assert any(n.startswith("ptcg_agent") for n in names)
