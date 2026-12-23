# Checking AI-written work

This project was built with Claude. AI output can look right and be wrong, so nothing counts until it passes a check that does not depend on the code being checked.

| Risk | Check |
|---|---|
| A join silently multiplies or drops rows | Unique-key and relationship tests on every table |
| A filter changes the totals | Bread sales are rebuilt from the raw file and compared to the cent |
| A dashboard shows a different number from SQL | Exported files, and the Tableau workbook's own formulas, are recalculated and compared |
| A visual points at a field that does not exist | Every Power BI field reference is checked against the model |
| DAX behaves differently from SQL | The report's **Data checks** page recalculates each SQL row in DAX and shows the largest gap |
| Results change without anyone noticing | GitHub Actions rebuilds from source and fails if committed numbers differ |
| Chance is reported as a finding | Every headline result has a 95% bootstrap interval |

## Mistakes these checks caught

- **Results changed between machines.** The first GitHub Actions run failed because one query had no `ORDER BY`, so the random resampling started from a different row order. The fix is one line in [`analyze.py`](../analysis/analyze.py).
- **The Power BI generator stopped running.** A quoting error broke the script, and the test suite failed before the report was used.
- **The Tableau file passed its schema but would not open.** Opening it in Tableau Public showed three problems the schema check had missed. A valid file is not the same as a working one.

## Choices that needed judgment

- **Stores without promotion records are left out of the promotion analysis.** 345 of 457 stores have none. Treating "no record" as "no promotion" would have biased the comparison.
- **Weeks with no sales are kept.** Looking only at weeks when a product sold would overstate its normal sales rate and hide weak promotions.
