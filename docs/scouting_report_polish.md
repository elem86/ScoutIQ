# v4.4.2 reporting polish

- Written assessment UI: percentile ranks on a 0–100 scale, one decimal, numeric sorting retained via Pandas Styler; unavailable counts are styled as a dash. This does not alter the stored evidence or the rank calculation. Higher is not always better.
- Comparison and individual PDF radars display actual player names. Comparison table columns are grouped by name; same-name profiles include season/league/role identifiers.
- Watchlist PDF: compact snapshot mode remains available. By default, include each available exact profile's attacking output, role radar, metric table, position minutes, saved notes, optional written assessment, and optional similar players. The comparison option compares each other available saved profile to the first available saved profile within each role (not every possible pair). Cross-position overlays are deliberately excluded. Missing profiles retain their saved entries and notes, with an availability notice. No changes to PostgreSQL or generated catalogue.
- Detailed exports may be many pages, depending on list size and selected options. Prepare again after changing inputs. Source rights unresolved; local research only.

Run `python -m unittest discover -s tests -p "test_scoutiq*.py" -v`. Expected reconstructed suite: 183 tests, one opt-in PostgreSQL test skipped. Actual Streamlit rendering and live database interaction require local acceptance testing.
