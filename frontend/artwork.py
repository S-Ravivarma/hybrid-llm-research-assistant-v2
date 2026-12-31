"""Chat background: our own research doodles + the Q&A logo, drawn as SVG."""
import base64

# Every icon is drawn inside a 48 x 48 box with lines only.
ICONS = {
    "magnifier": '<circle cx="20" cy="20" r="13"/><path d="M30 30l13 13"/>',
    "paper": '<path d="M10 4h20l9 9v31H10z M30 4v9h9 M16 20h17 M16 27h17 M16 34h11"/>',
    "book": '<path d="M24 12C18 7 10 7 4 9v30c6-2 14-2 20 3 6-5 14-5 20-3V9c-6-2-14-2-20 3v30"/>',
    "bulb": '<path d="M17 32c-4-3-7-7-7-13a14 14 0 0 1 28 0c0 6-3 10-7 13v5H17z M18 42h12"/>',
    "gear": '<circle cx="24" cy="24" r="7"/><circle cx="24" cy="24" r="14"/>'
            '<path d="M24 3v7 M24 38v7 M3 24h7 M38 24h7 M9 9l5 5 M34 34l5 5 M39 9l-5 5 M14 34l-5 5"/>',
    "question": '<path d="M6 8h36v26H22l-10 9v-9H6z M19 17c1-6 11-6 11 0 0 4-6 4-6 8 M24 29v1"/>',
    "chart": '<path d="M5 5v38h38 M13 36V25 M23 36V14 M33 36V20"/>',
    "laptop": '<path d="M10 10h28v23H10z M3 40h42l-4-7H7z"/>',
    "globe": '<circle cx="24" cy="24" r="19"/><path d="M5 24h38 M24 5c-11 10-11 28 0 38 11-10 11-28 0-38"/>',
    "flask": '<path d="M18 5h12 M20 5v13L8 40c-1 2 0 4 3 4h26c3 0 4-2 3-4L28 18V5 M13 32h22"/>',
    "atom": '<ellipse cx="24" cy="24" rx="21" ry="8"/><ellipse cx="24" cy="24" rx="21" ry="8" transform="rotate(60 24 24)"/>'
            '<ellipse cx="24" cy="24" rx="21" ry="8" transform="rotate(120 24 24)"/><circle cx="24" cy="24" r="3"/>',
    "pencil": '<path d="M7 41l3-11L32 8l8 8-22 22z M28 12l8 8"/>',
    "cap": '<path d="M3 18l21-10 21 10-21 10z M12 23v12c7 7 17 7 24 0V23 M45 18v14"/>',
    "database": '<ellipse cx="24" cy="10" rx="16" ry="6"/><path d="M8 10v28c0 8 32 8 32 0V10 M8 24c0 8 32 8 32 0"/>',
    "mic": '<rect x="17" y="4" width="14" height="25" rx="7"/><path d="M10 22c0 19 28 19 28 0 M24 36v8 M16 44h16"/>',
    "target": '<circle cx="22" cy="26" r="18"/><circle cx="22" cy="26" r="9"/><path d="M22 26L43 5 M35 5h8v8"/>',
}

TILE = 480  # the pattern repeats every 480 px


def _uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def doodle_pattern(color: str = "#5A3E22", opacity: float = 0.15) -> str:
    names = list(ICONS)
    cell = TILE // 4
    parts = []
    for i, name in enumerate(names):
        row, col = divmod(i, 4)
        # Shift every second row and tilt each icon so it does not look like a grid.
        x = col * cell + (38 if row % 2 else 10) + (i % 3) * 6
        y = row * cell + 18 + (i * 7) % 24
        angle = (i * 47) % 40 - 20
        parts.append(f'<g transform="translate({x} {y}) rotate({angle} 24 24)">{ICONS[name]}</g>')
        # A small dot or ring fills the gap between icons.
        parts.append(f'<circle cx="{x + 74}" cy="{y + 62}" r="{2 + i % 3}"/>')
    return _uri(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{TILE}" height="{TILE}" fill="none" '
        f'stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" '
        f'opacity="{opacity}">{"".join(parts)}</svg>'
    )


def qa_logo() -> str:
    """Faint maroon watermark in the centre of the chat."""
    return _uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="360" viewBox="0 0 420 360">'
        '<g opacity="0.13">'
        '<path d="M50 40h190a30 30 0 0 1 30 30v90a30 30 0 0 1-30 30H130l-55 45 10-47'
        'a30 30 0 0 1-65-28V70a30 30 0 0 1 30-30z" fill="#7B1E2B"/>'
        '<path d="M190 130h180a30 30 0 0 1 30 30v80a30 30 0 0 1-25 30l10 48-55-48H190'
        'a30 30 0 0 1-30-30v-80a30 30 0 0 1 30-30z" fill="#7B1E2B" stroke="#F5EFE0" stroke-width="8"/>'
        '<text x="145" y="155" font-family="Arial,sans-serif" font-size="115" font-weight="bold" '
        'text-anchor="middle" fill="#F5EFE0">Q</text>'
        '<text x="280" y="245" font-family="Arial,sans-serif" font-size="115" font-weight="bold" '
        'text-anchor="middle" fill="#F5EFE0">A</text></g></svg>'
    )
