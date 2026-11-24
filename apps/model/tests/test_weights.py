import hashlib

from app.weights import resolve_checkpoint


def test_existing_checkpoint_is_used_as_is(tmp_path):
    f = tmp_path / "w.pth"
    f.write_bytes(b"x")
    assert resolve_checkpoint(str(f), "http://invalid.example/w.pth", None, str(tmp_path)) == str(f)


def test_missing_checkpoint_without_url_gives_none(tmp_path):
    assert resolve_checkpoint(str(tmp_path / "none.pth"), None, None, str(tmp_path)) is None


def test_download_checks_the_hash_and_reuses_the_file(tmp_path):
    src = tmp_path / "src" / "weights.pth"
    src.parent.mkdir()
    src.write_bytes(b"model bytes")
    digest = hashlib.sha256(b"model bytes").hexdigest()
    cache = tmp_path / "cache"
    got = resolve_checkpoint(str(tmp_path / "missing.pth"), src.as_uri(), digest, str(cache))
    assert got == str(cache / "weights.pth")
    src.unlink()  # a second start must not need the network
    assert (
        resolve_checkpoint(str(tmp_path / "missing.pth"), src.as_uri(), digest, str(cache)) == got
    )


def test_wrong_hash_leaves_no_file_and_no_model(tmp_path):
    src = tmp_path / "weights.pth"
    src.write_bytes(b"model bytes")
    cache = tmp_path / "cache"
    got = resolve_checkpoint(str(tmp_path / "missing.pth"), src.as_uri(), "0" * 64, str(cache))
    assert got is None
    assert list(cache.glob("*")) == []


def test_unreachable_url_gives_none(tmp_path):
    bad = (tmp_path / "nope.pth").as_uri()
    assert resolve_checkpoint(str(tmp_path / "m.pth"), bad, None, str(tmp_path / "c")) is None
