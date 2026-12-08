from PIL import Image

from haq.read import is_landscape


def test_landscape_detection(tmp_path):
    Image.new("RGB", (1500, 2000), "white").save(tmp_path / "p.jpg")
    Image.new("RGB", (2000, 1500), "white").save(tmp_path / "l.jpg")
    Image.new("RGB", (1000, 1050), "white").save(tmp_path / "sq.jpg")
    assert not is_landscape(tmp_path / "p.jpg") and is_landscape(tmp_path / "l.jpg") and not is_landscape(tmp_path / "sq.jpg")
