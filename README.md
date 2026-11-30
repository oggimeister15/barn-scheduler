# Barn Scheduler Pro — responsive UI and PDF update

## Included files

- `app.py` — updated application interface and printable schedule workflow.
- `database.py`, `models.py`, `scheduler.py` — unchanged supporting application modules from the supplied project.
- `requirements.txt` — ReportLab dependency used to create print-ready PDFs.

## Install / update

1. Make a backup copy of your existing Barn Scheduler project folder.
2. Keep your existing `barn_schedule.db` file. It contains your staff, availability, and saved schedules; it is intentionally not included in this source package.
3. Replace the project's four `.py` files with the files in this package, or if you prefer the smallest change, replace only `app.py`.
4. From the project folder, install the PDF dependency:

   ```bash
   python -m pip install -r requirements.txt
   ```

5. Launch the app as usual:

   ```bash
   python app.py
   ```

## Changes

- Window starts at a size designed to fit common laptop displays and remains resizable/maximizable.
- Manual Schedule uses seven responsive day columns and vertical scrolling instead of a fixed 260-pixel-wide day cell and horizontal scrolling.
- AM and PM dropdowns are stacked within each day so each selector can use the full day-column width.
- Third-person morning and afternoon toggles remain independent.
- Manual Schedule controls are arranged in two rows to avoid running off narrower displays.
- Printable Schedule can export a one-page US Letter PDF in either landscape or portrait orientation.
- The print action creates a PDF and opens it in the computer's default PDF viewer; printing is then handled by that viewer/printer dialog.
- CSV export remains available.

## Notes

The PDF generator reads the existing saved monthly schedule and does not change the scheduler or database logic. The application source was syntax-compiled, and both PDF page sizes were generated and checked. A live Tkinter display test on the target Windows laptop is still recommended because screen scaling, Windows themes, and installed fonts can affect widget appearance.
