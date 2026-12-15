"""Style contract: the token migration may only get better.

The budgets are deliberate. If a change reduces the raw-color or raw-px count,
lower the budget in the same commit. New UI should use the semantic tokens in
``:root`` and the spacing/type scales, not add another hex value or pixel.
"""

import re
from collections import Counter
from pathlib import Path

CSS_PATH = Path(__file__).resolve().parents[1] / "app" / "static" / "css" / "style.css"
TEMPLATE_DIR = Path(__file__).resolve().parents[1] / "app" / "templates"

# Current debt after the first token sweep. These may go down, never up.
MAX_UNIQUE_HEX = 13
MAX_HEX_DECLARATIONS = 18
MAX_RAW_PX = 474
MAX_RAW_RGB = 19
MAX_NAMED_WHITE = 37


def _split_root():
    css = CSS_PATH.read_text()
    end = css.index("}", css.index(":root"))
    return css[: end + 1], css[end + 1 :]


def _outside_root():
    return _split_root()[1]


def test_raw_colors_do_not_grow():
    outside = _outside_root()
    hexes = re.findall(r"#[0-9a-fA-F]{3,8}\b", outside)

    assert len({h.lower() for h in hexes}) <= MAX_UNIQUE_HEX
    assert len(hexes) <= MAX_HEX_DECLARATIONS
    assert len(re.findall(r"rgba?\(", outside)) <= MAX_RAW_RGB
    assert len(re.findall(r"\bwhite\b", outside)) <= MAX_NAMED_WHITE


def test_token_values_are_not_truncated():
    """Catch a broad replace that leaves ``var(--surface)7ed`` behind."""
    outside = _outside_root()

    assert re.search(r"var\(--[\w-]+\)[0-9a-fA-F]{2,}", outside) is None


def test_raw_pixels_do_not_grow():
    outside = _outside_root()

    assert len(re.findall(r"(?<![\w-])\d+px", outside)) <= MAX_RAW_PX


def test_style_contract_nav_is_one_vertical_rail():
    """The sidebar is a single column of links.

    The old header used a flex row of dropdowns; a stray ``display: flex`` on
    the list or a horizontal grid would squash the labels and bring back the
    wrapping this rewrite removed.
    """
    css = CSS_PATH.read_text()

    shell = re.search(r"\.app-body\s*\{([^}]*)\}", css)
    assert shell is not None
    assert "grid-template-columns" in shell.group(1)

    rail = re.search(r"#primary-nav ul\s*\{([^}]*)\}", css)
    assert rail is not None
    assert "flex-direction: column" in rail.group(1)

    drawer = re.search(
        r"@media \(max-width: 59\.9375rem\)\s*\{(.*?)\n\}", css, re.DOTALL
    )
    assert drawer is not None
    assert ".app-sidebar.is-open" in drawer.group(1)


def test_no_js_hides_controls_that_need_scripts():
    css = CSS_PATH.read_text()

    assert re.search(r"html\.no-js \.nav-toggle\s*\{\s*display: none", css)
    assert re.search(r"html\.no-js \.command-trigger\s*\{\s*display: none", css)


def test_removed_header_nav_selectors_are_gone():
    """The old top-bar dropdown nav was replaced by the sidebar shell."""
    css = CSS_PATH.read_text()
    for dead in (".site-nav", ".nav-group", ".nav-submenu", ".nav-container"):
        assert dead not in css, f"dead selector {dead} left in style.css"


def test_no_hardcoded_asset_versions():
    for template in TEMPLATE_DIR.glob("*.html"):
        stripped = template.read_text().replace("?v={{ asset_version }}", "")
        assert "?v=" not in stripped, f"{template.name} hardcodes an asset version"


def test_no_duplicate_top_level_selectors():
    _, css = _split_root()
    selectors = Counter(
        match.strip()
        for match in re.findall(r"(?m)^([^\s@/{}][^{}]*)\{", css)
    )
    duplicates = [
        selector
        for selector, count in selectors.items()
        if count > 1 and len(selector) < 100
    ]

    assert duplicates == []
