"""Optional headless-browser smoke check against the expanded frozen dashboard."""

import argparse
import csv
from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
AUDIT_ID = "59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f"


def check_print_layout(page, output, filename, expected_rows):
    page.emulate_media(media="print")
    layout = page.evaluate("""() => {
      const chart = document.querySelector('.chart-scroll');
      const table = document.querySelector('.table-scroll');
      const matrix = document.querySelector('.matrix-scroll');
      return {
        chartWidth: chart.clientWidth,
        chartScrollWidth: chart.scrollWidth,
        tableHeight: table.clientHeight,
        tableScrollHeight: table.scrollHeight,
        matrixWidth: matrix.clientWidth,
        matrixScrollWidth: matrix.scrollWidth,
        matrixRows: document.querySelectorAll('#matrixBody tr').length,
        rows: document.querySelectorAll('#tableBody tr').length,
        lastTick: [...document.querySelectorAll('#chart text.axis-text')].at(-1).textContent,
      };
    }""")
    assert layout["chartScrollWidth"] <= layout["chartWidth"] + 1, layout
    assert layout["tableScrollHeight"] <= layout["tableHeight"] + 1, layout
    assert layout["matrixScrollWidth"] <= layout["matrixWidth"] + 1, layout
    assert layout["matrixRows"] == 24, layout
    assert layout["rows"] == expected_rows, layout
    assert layout["lastTick"] == "Q3 '26", layout
    pdf = page.pdf(path=str(output / filename), print_background=True, prefer_css_page_size=True)
    assert pdf.startswith(b"%PDF-") and len(pdf) > 10_000
    page.emulate_media(media="screen")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000/")
    args = parser.parse_args()
    output = ROOT / "data" / "verification"
    output.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url, wait_until="networkidle")
        page.wait_for_function("document.querySelector('#selectionCount').textContent === '45'")
        assert page.locator("#snapshotId").inner_text() == AUDIT_ID
        assert page.locator("#chart path.series-line").count() == 3
        assert page.locator("#chart circle.point").count() == 45
        assert page.locator("#tableBody tr").count() == 45
        assert page.locator("#measureSelect option").count() == 4
        assert page.locator("#measureSelect").input_value() == "1000"
        assert page.locator("#matrixBody tr").count() == 24
        assert "309 expected fiscal cells, 309 numeric present, 0 missing" in page.locator("#matrixIntro").inner_text()
        assert "Earlier source records may exist" in page.locator(".matrix-note").inner_text()
        net_cet1 = page.locator("#matrixBody tr").filter(has_text="Net CET1 capital (DPA 1551)").first
        assert net_cet1.locator("td").nth(2).inner_text() == "2026-Q1 to 2026-Q3"
        assert net_cet1.locator("td").nth(4).inner_text() == "3"
        assert "309 present, 0 missing" in page.locator("#globalQuality").inner_text()
        assert "Expanded eight-measure analysis" in page.locator("#globalQuality").inner_text()
        assert "2026-11-23" in page.locator("#globalQuality").inner_text()
        assert "major_capital_v2" not in page.locator("#globalQuality").inner_text()
        page.screenshot(path=str(output / "dashboard-desktop.png"), full_page=True)
        check_print_layout(page, output, "dashboard-ratio-print.pdf", 45)

        page.locator("#amountView").click()
        page.wait_for_function("document.querySelector('#selectionCount').textContent === '42'")
        check_print_layout(page, output, "dashboard-cad-print.pdf", 42)
        page.locator("#ratioView").click()
        page.locator("#startPeriod").select_option("2023-Q1")
        page.wait_for_function("document.querySelector('#selectionCount').textContent === '45'")

        page.locator("#measureSelect").select_option("1008")
        page.wait_for_function("document.querySelector('#chartTitle').textContent === 'Before-floor Tier 1 ratio'")
        page.locator('input[name="bank"][value="27999"]').uncheck()
        page.locator('input[name="bank"][value="28002"]').uncheck()
        page.wait_for_function("document.querySelector('#selectionCount').textContent === '15'")
        page.locator("#endPeriod").select_option("2023-Q4")
        page.wait_for_function("document.querySelector('#selectionCount').textContent === '4'")
        assert page.locator("#tableBody tr").count() == 4
        assert page.locator("#chart circle.point").count() == 4

        with page.expect_download() as download_info:
            page.locator("#exportButton").click()
        download = download_info.value
        export = output / download.suggested_filename
        download.save_as(export)
        with export.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 4
        assert rows[0]["institution_id"] == "27997"
        assert rows[0]["dpa"] == "1008"
        assert rows[0]["fiscal_quarter"] == "Q1 - 2023"
        assert rows[0]["snapshot_id"] == AUDIT_ID
        assert rows[0]["source_url"].endswith("resource_id=fe7617f7-a676-4966-aae3-c4cfbab4b935")

        page.locator("#amountView").click()
        page.wait_for_function("document.querySelector('#chartTitle').textContent === 'Adjusted net Tier 1 capital'")
        assert page.locator("#measureSelect option").count() == 4
        assert page.locator("#measureSelect").input_value() == "1606"
        assert "CAD billions" in page.locator("#unitLabel").inner_text()
        assert "CAD thousands" in page.locator("#sourceUnit").inner_text()
        page.wait_for_function("document.querySelector('#selectionCount').textContent === '3'")
        assert page.locator("#tableBody td:nth-child(3)").first.inner_text() == "88399801.00"
        assert page.locator("#chart circle.point").count() == 3
        assert any("bn" in label for label in page.locator("#chart text.axis-text").all_text_contents())
        page.screenshot(path=str(output / "dashboard-amount.png"), full_page=True)
        page.locator("#measureSelect").select_option("1551")
        page.wait_for_function("document.querySelector('#chartTitle').textContent === 'Net CET1 capital'")
        assert page.locator("#startPeriod").input_value() == "2026-Q1"
        assert page.locator("#selectionCount").inner_text() == "1"
        page.locator("#ratioView").click()
        page.wait_for_function("document.querySelector('#chartTitle').textContent === 'Before-floor Tier 1 ratio'")
        assert page.locator("#measureSelect").input_value() == "1008"

        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_function("document.querySelector('#chart').getAttribute('viewBox') === '0 0 480 340'")
        assert page.locator("#tableBody td:nth-child(3)").first.is_visible()
        last_point = page.locator("#chart circle.point").last.bounding_box()
        assert last_point["x"] + last_point["width"] <= 390
        page.screenshot(path=str(output / "dashboard-mobile.png"), full_page=True)
        page.emulate_media(media="print")
        assert page.locator(".table-section th:nth-child(4)").evaluate("element => getComputedStyle(element).display") == "table-cell"
        page.emulate_media(media="screen")
        assert not errors, errors
        browser.close()
    print(f"Browser verified: chart, table, filters, source metadata, and {len(rows)}-row CSV export")
    print("Printed full-range ratio and CAD views to landscape PDFs")
    print(f"Screenshots and export: {output}")


if __name__ == "__main__":
    main()
