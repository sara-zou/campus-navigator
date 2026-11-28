# The frontend's main flows in a real browser, on the demo-university campus (see conftest.py).
# Assertions use expect(...), which retries until the page catches up: no sleeps, no waiting on requests.

import re

from playwright.sync_api import Page, expect

CAMPUS = "demo-university"


def pick(page: Page, box: str, text: str, expected: str | None = None):
    """Type into a search box (e.g. "#from-input") and press Enter, which picks the first result."""
    page.fill(box, text)
    page.press(box, "Enter")
    expect(page.locator(box)).to_have_value(expected or text)


def route_title(page: Page):
    return page.locator("#route-info strong")


def library_to_hall_room(page: Page, room: str):
    pick(page, "#from-input", "Library")
    pick(page, "#to-input", "Main Hall")
    pick(page, "#to-room-input", room)


def test_page_loads_default_campus(app: Page):
    expect(app.locator("#campus-select")).to_be_visible()  # the repo's data has several campuses
    expect(app.locator("#campus-select")).to_have_value(CAMPUS)
    expect(app.locator("#route-info")).to_be_hidden()


def test_search_both_ends_shows_route(app: Page):
    pick(app, "#from-input", "Library")
    pick(app, "#to-input", "Main Hall")
    expect(route_title(app)).to_have_text("Main Hall")
    expect(app.locator("#route-info")).to_contain_text(re.compile(r"\d+ min"))
    expect(app.locator("#swap-button")).to_be_enabled()


def test_walk_takes_stairs_wheelchair_takes_elevator(app: Page):
    library_to_hall_room(app, "Room B101")
    expect(app.locator("#route-info")).to_contain_text("Stairs down to floor B1")
    app.check('#mode-toggle input[value="wheelchair"]')
    expect(app.locator("#route-info")).to_contain_text("Elevator down to floor B1")
    # the mode is remembered across a reload
    app.reload()
    expect(app.locator('#mode-toggle input[value="wheelchair"]')).to_be_checked()


def test_floor_buttons_switch_floor(app: Page):
    library_to_hall_room(app, "Room B101")
    floors = app.locator(".floor-switcher .floor-list button")
    expect(floors).to_have_text(["2", "1", "G", "B1"])  # Main Hall's floors, top first
    expect(floors.filter(has_text="B1")).to_have_attribute("aria-pressed", "true")  # where the route ends
    floors.filter(has_text="G").click()
    expect(floors.filter(has_text="G")).to_have_attribute("aria-pressed", "true")
    expect(floors.filter(has_text="B1")).to_have_attribute("aria-pressed", "false")
    expect(route_title(app)).to_have_text("Room B101")  # a floor button never moves the start


def test_swap(app: Page):
    pick(app, "#from-input", "Library")
    pick(app, "#to-input", "Main Hall")
    expect(route_title(app)).to_have_text("Main Hall")
    app.click("#swap-button")
    expect(app.locator("#from-input")).to_have_value("Main Hall")
    expect(app.locator("#to-input")).to_have_value("Library")
    expect(route_title(app)).to_have_text("Library")


def test_door_popup_route_here_and_start_here(app: Page):
    popup = app.locator(".leaflet-popup .entrance-popup")
    app.locator("path.door").nth(0).click()
    dest = popup.locator("strong").inner_text()
    popup.get_by_role("button", name="Route here").click()
    expect(app.locator("#to-input")).to_have_value(dest)
    expect(popup).to_have_count(0)  # Leaflet fades a closed popup out; wait so only the next one is found

    app.locator("path.door").nth(1).click()
    start = popup.locator("strong").inner_text()
    popup.get_by_role("button", name="Start here").click()
    expect(app.locator("#from-input")).to_have_value(start)
    expect(route_title(app)).to_have_text(dest)


def test_room_dot_start_here(app: Page):
    pick(app, "#to-input", "Main Hall")  # opens Main Hall's floor plan, ground floor
    popup = app.locator(".leaflet-popup .entrance-popup")
    app.locator("path.room-dot").first.click()
    room = popup.locator("strong").inner_text()
    expect(popup).to_contain_text("Main Hall · Floor G")
    popup.get_by_role("button", name="Start here").click()
    expect(app.locator("#from-input")).to_have_value("Main Hall")  # building + room, two lines
    expect(app.locator("#from-room-input")).to_have_value(room)
    expect(route_title(app)).to_have_text("Main Hall")


def test_inside_prompt_from_gps(app: Page, server_url):
    buildings = app.request.get(f"{server_url}/campuses/{CAMPUS}/buildings").json()
    hall = next(b for b in buildings if b["id"] == "hall")
    ring = hall["geometry"]["coordinates"][0][:-1]  # [lon, lat]; the last point repeats the first
    lat = sum(p[1] for p in ring) / len(ring)
    lon = sum(p[0] for p in ring) / len(ring)
    app.context.grant_permissions(["geolocation"])
    app.context.set_geolocation({"latitude": lat, "longitude": lon})

    app.get_by_role("button", name="Use my location").click()
    expect(app.locator("#from-input")).to_have_value("My location")
    expect(app.locator("#inside-prompt")).to_contain_text("You're inside Main Hall. Start from a room?")
    app.get_by_role("button", name="Pick a room").click()
    expect(app.locator("#inside-prompt")).to_be_hidden()
    expect(app.locator("#from-room-box")).to_be_visible()
    expect(app.locator("#from-input")).to_have_value("My location")  # the point stays the start


def test_switch_campus_clears_everything(app: Page):
    pick(app, "#from-input", "Library")
    pick(app, "#to-input", "Main Hall")
    expect(route_title(app)).to_have_text("Main Hall")
    app.select_option("#campus-select", "northeastern-boston")
    expect(app).to_have_url(re.compile(r"\?campus=northeastern-boston$"))
    expect(app.locator("#from-input")).to_have_value("")
    expect(app.locator("#to-input")).to_have_value("")
    expect(app.locator("#route-info")).to_be_hidden()
    expect(app.locator(".floor-switcher")).to_be_hidden()
    pick(app, "#to-input", "Snell Library")  # the new campus searches


def test_wheelchair_no_path_to_stairs_only_floor(app: Page):
    app.check('#mode-toggle input[value="wheelchair"]')
    pick(app, "#from-input", "Library")
    pick(app, "#to-input", "Old Annex")
    pick(app, "#to-room-input", "Room 101")
    expect(route_title(app)).to_have_text("No route")
    expect(app.locator("#route-info")).to_contain_text("No accessible path connects Library to Room 101.")
