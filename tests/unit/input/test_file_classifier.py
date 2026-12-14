from pathlib import Path

import pytest

from accessi_code.input.file_classifier import (
    could_be_screenshot,
    is_html_file,
    is_image_file,
    pick_main_html,
)


@pytest.mark.parametrize(
    "filename",
    [
        "index.html",
        "page.htm",
        "INDEX.HTML",
        "PAGE.HTM",
    ],
)
def test_html_files_are_detected(filename: str):
    """Verify that HTML files are detected.

    Args:
        filename: Scenario value for filename.
    """
    assert is_html_file(Path(filename))


@pytest.mark.parametrize(
    "filename",
    [
        "style.css",
        "script.js",
        "logo.png",
        "document.txt",
    ],
)
def test_non_html_files_are_not_detected_as_html(filename: str):
    """Verify that non HTML files are not detected as HTML.

    Args:
        filename: Scenario value for filename.
    """
    assert not is_html_file(Path(filename))


@pytest.mark.parametrize(
    "filename",
    [
        "image.png",
        "photo.jpg",
        "photo.jpeg",
        "banner.webp",
        "animation.gif",
        "logo.svg",
        "IMAGE.PNG",
        "PHOTO.JPG",
    ],
)
def test_image_files_are_detected(filename: str):
    """Verify that image files are detected.

    Args:
        filename: Scenario value for filename.
    """
    assert is_image_file(Path(filename))


@pytest.mark.parametrize(
    "filename",
    [
        "index.html",
        "style.css",
        "script.js",
        "document.txt",
    ],
)
def test_non_image_files_are_not_detected_as_images(filename: str):
    """Verify that non image files are not detected as images.

    Args:
        filename: Scenario value for filename.
    """
    assert not is_image_file(Path(filename))


@pytest.mark.parametrize(
    "filename",
    [
        "screenshot.png",
        "capture.jpg",
        "page.jpeg",
        "website.webp",
        "SCREENSHOT.PNG",
    ],
)
def test_screenshot_compatible_files_are_detected(filename: str):
    """Verify that screenshot compatible files are detected.

    Args:
        filename: Scenario value for filename.
    """
    assert could_be_screenshot(Path(filename))


@pytest.mark.parametrize(
    "filename",
    [
        "logo.svg",
        "animation.gif",
        "index.html",
        "style.css",
    ],
)
def test_non_screenshot_compatible_files_are_rejected(filename: str):
    """Verify that non screenshot compatible files are rejected.

    Args:
        filename: Scenario value for filename.
    """
    assert not could_be_screenshot(Path(filename))


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["description.html", "index.html", "logo.png"], 1),
        (["style.css", "contact.HTM", "accueil.html"], 1),
        (["blog/index.html", "index.html"], 1),
        (["INDEX.HTML", "a.html"], 0),
        (["logo.png", "style.css"], None),
    ],
)
def test_pick_main_html_prefers_homepage(names, expected):
    """Verify the pick main HTML prefers homepage scenario.

    Args:
        names: Scenario value for names.
        expected: Expected output or verdict for this scenario.
    """
    assert pick_main_html([Path(name) for name in names]) == expected
