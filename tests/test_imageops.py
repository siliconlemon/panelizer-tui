from pathlib import Path

import pytest
from PIL import Image

from panelizer.toolkit import Toolkit

SHORT_SIDE = 750
RED = (255, 0, 0)


def run(tmp_path: Path, size: tuple[int, int], count: int = 1, exif: Image.Exif | None = None, **padding):
    """Processes solid red images and returns the resulting panels in order."""
    ratio = padding.pop("canvas_ratio", None)
    settings = {
        "layout": "framing" if ratio else "uniform",
        "canvas_ratio": ratio,
        "short_side": SHORT_SIDE,
        "background_color": "white",
        "split_wide_images": True,
        "stack_landscape_images": count > 1,
        "output_dir_name": "out",
        "padding": {"uniform": 2, "orientation": "inward", "enforcement": "3:4", **padding},
    }
    files = []
    for i in range(count):
        path = tmp_path / f"img{i}.png"
        Image.new("RGB", size, RED).save(path, **({"exif": exif} if exif else {}))
        files.append(str(path))
    for payload in Toolkit.prepare_queue(files, settings):
        assert Toolkit.process_image(payload) is True
    return [Image.open(p).convert("RGB") for p in sorted((tmp_path / "out").iterdir())]


def is_red(panel: Image.Image, x: int, y: int) -> bool:
    r, g, b = panel.getpixel((x, y))
    return r > 200 and g < 60 and b < 60


@pytest.mark.parametrize("size, enforcement, expected", [
    ((2250, 1000), "3:4", 3),  # 9:4
    ((2247, 1000), "3:4", 3),  # a hair under 9:4
    ((2262, 1000), "3:4", 3),  # a hair over 9:4
    ((1500, 1000), "3:4", 2),  # 3:2
    ((1366, 911), "3:4", 2),   # 3:2 after a lossy resize
    ((6016, 4016), "3:4", 2),  # 3:2 from a sensor that is a bit off
    ((1920, 1080), "3:4", 2),  # 16:9
    ((3000, 1000), "3:4", 4),  # 3:1
    ((2400, 1000), "4:5", 3),
    ((1600, 1000), "4:5", 2),
    ((2250, 1000), "4:5", 3),
])
@pytest.mark.parametrize("orientation", ["inward", "outward"])
def test_uniform_split_makes_equal_seamless_panels(tmp_path, size, enforcement, expected, orientation):
    panels = run(tmp_path, size, enforcement=enforcement, orientation=orientation)
    assert len(panels) == expected
    assert len({p.size for p in panels}) == 1

    w, h = panels[0].size
    ratio_w, ratio_h = map(int, enforcement.split(":"))
    assert w == pytest.approx(h * ratio_w / ratio_h, abs=1)

    for i, panel in enumerate(panels):
        is_first, is_last = i == 0, i == len(panels) - 1
        assert is_red(panel, 1, h // 2) is not is_first
        assert is_red(panel, w - 2, h // 2) is not is_last
        assert is_red(panel, w // 2, h // 2)
        for y in (5, h - 6):
            assert not is_red(panel, w // 2, y)
        assert is_red(panel, w // 2, 30) and is_red(panel, w // 2, h - 31)


@pytest.mark.parametrize("size", [(2250, 1000), (1500, 1000), (2000, 1000), (3170, 1000)])
@pytest.mark.parametrize("orientation", ["inward", "outward"])
def test_uniform_split_without_enforcement_has_no_remainder(tmp_path, size, orientation):
    panels = run(tmp_path, size, enforcement="none", orientation=orientation)
    assert len(panels) > 1
    assert len({p.size for p in panels}) == 1


@pytest.mark.parametrize("ratio, expected_h", [("3:4", 1000), ("4:5", 938)])
def test_framing_split_makes_equal_seamless_panels(tmp_path, ratio, expected_h):
    panels = run(tmp_path, (2250, 1000), canvas_ratio=ratio, left=4, right=4, top=3, bottom=3)
    assert len(panels) == 3
    assert {p.size for p in panels} == {(SHORT_SIDE, expected_h)}
    for i, panel in enumerate(panels):
        assert is_red(panel, 1, expected_h // 2) is (i > 0)
        assert is_red(panel, SHORT_SIDE - 2, expected_h // 2) is (i < 2)


@pytest.mark.parametrize("ratio, expected_size", [("3:2", (1125, 750)), ("16:9", (1333, 750))])
@pytest.mark.parametrize("size", [(1500, 1000), (1920, 1080), (1000, 1500)])
@pytest.mark.parametrize("layout", ["framing", "inward", "outward"])
def test_landscape_panels_hold_one_image(tmp_path, ratio, expected_size, size, layout):
    if layout == "framing":
        panels = run(tmp_path, size, canvas_ratio=ratio, left=4, right=4, top=3, bottom=3)
    else:
        panels = run(tmp_path, size, enforcement=ratio, orientation=layout)
    assert [p.size for p in panels] == [expected_size]


def test_landscape_panels_do_not_stack(tmp_path):
    assert len(run(tmp_path, (1920, 1080), count=3, enforcement="16:9")) == 3


@pytest.mark.parametrize("enforcement", ["none", "3:4", "4:5", "3:2", "16:9"])
@pytest.mark.parametrize("orientation", ["inward", "outward"])
@pytest.mark.parametrize("size, count", [
    ((800, 1000), 1), ((1200, 1000), 1), ((1500, 1000), 1), ((2250, 1000), 1), ((1920, 1080), 2), ((1920, 1080), 3),
])
def test_size_is_always_the_shorter_side(tmp_path, enforcement, orientation, size, count):
    panels = run(tmp_path, size, count=count, enforcement=enforcement, orientation=orientation)
    assert {min(p.size) for p in panels} == {SHORT_SIDE}


@pytest.mark.parametrize("orientation", ["inward", "outward"])
@pytest.mark.parametrize("enforcement", ["none", "3:4"])
def test_zero_border_means_no_border(tmp_path, orientation, enforcement):
    panels = run(tmp_path, (1500, 1000), uniform=0, enforcement=enforcement, orientation=orientation)
    for panel in panels:
        assert is_red(panel, 1, 1) and is_red(panel, panel.width - 2, panel.height - 2)


@pytest.mark.parametrize("size", [(800, 1000), (1200, 1000)])
@pytest.mark.parametrize("orientation", ["inward", "outward"])
def test_uniform_border_is_even_on_all_sides(tmp_path, size, orientation):
    panel, = run(tmp_path, size, enforcement="none", orientation=orientation)
    w, h = panel.size
    border = int(h * 0.02)
    for x, y in [(border - 3, h // 2), (w - border + 2, h // 2), (w // 2, border - 3), (w // 2, h - border + 2)]:
        assert not is_red(panel, x, y)
    for x, y in [(border + 3, h // 2), (w - border - 4, h // 2), (w // 2, border + 3), (w // 2, h - border - 4)]:
        assert is_red(panel, x, y)


def test_framing_keeps_a_3_2_image_whole(tmp_path):
    panels = run(tmp_path, (1500, 1000), canvas_ratio="3:4", left=4, right=4, top=3, bottom=3)
    assert len(panels) == 1


@pytest.mark.parametrize("enforcement, ratio", [("3:4", 3 / 4), ("4:5", 4 / 5)])
@pytest.mark.parametrize("orientation", ["inward", "outward"])
@pytest.mark.parametrize("count", [2, 3])
def test_uniform_stack_keeps_the_enforced_ratio(tmp_path, enforcement, ratio, orientation, count):
    panels = run(tmp_path, (1920, 1080), count=count, enforcement=enforcement, orientation=orientation)
    assert len(panels) == 1
    w, h = panels[0].size
    assert w / h == pytest.approx(ratio, abs=0.002)


def test_rotated_portrait_photo_is_not_split(tmp_path):
    exif = Image.Exif()
    exif[0x0112] = 6  # stored as landscape, displayed as portrait
    panels = run(tmp_path, (1500, 1000), exif=exif)
    assert len(panels) == 1
