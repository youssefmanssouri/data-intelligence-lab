# Insights: how "What this data says" works

Since version 1.1.0 the dashboard opens with a panel of short findings in plain language, for example *"'order_date' has a gap of 22 days with no rows"* or *"Typical 'revenue' is 2.8x higher for 'Casablanca' than for 'Rabat'"*.

The findings are **rule-based and deterministic**:
- Every finding comes from a fixed rule with a fixed threshold, listed below.
- There is no AI model, no randomness and no network access.
- The same file always gives the same findings, on any PC.
- The rule set has a version, currently `1.4` (1.3.0 added `NUMBERS_AS_TEXT`; 1.5.0 tightened three rules after testing on public datasets; 1.6.0 added `PLACEHOLDER_VALUE` and `CAPPED_VALUE` after testing on business datasets; 1.7.0 tightened three rules after testing on randomly chosen files), shown under the panel. Any change to a rule or threshold changes that version.

The code is in [`core/insights.py`](../core/insights.py), and every rule has a unit test in [`tests/unit/test_insights.py`](../tests/unit/test_insights.py).

## Where the findings come from

The backend computes the findings on request (`GET /api/v1/datasets/{id}/insights`), from the dataset's stored Parquet file and profile.

**Nothing is written to disk.** `metadata.json` keeps its rule of never containing cell values. The panel itself may quote a category label (up to 60 characters) or a number from your data, but only to you, in your own browser, on `127.0.0.1`.

Results are cached in memory for the 16 most recently viewed datasets and dropped when a dataset is deleted. Datasets saved by version 1.0 get findings too.

## Seeing why (1.2.0)

Every finding has a **Show the numbers** button. It lists the evidence the rule returned and the rule's code from the table below, so each finding can be checked against this page. Examples:
- for `OUTLIERS`: the two limits, how many values fall outside each, and the most extreme value;
- for `GROUP_DIFFERENCE`: both groups' medians and row counts.

Values are formatted for reading: counts with thousands separators, shares as percentages, and other numbers to 4 significant digits (so a wine density of 1.00369 reads 1.004, not 1). In the findings' text, a value in a column named like a year (`year`, `dob_year`) is written as a year: 1993, not 1,993.

## Exporting (1.4.0)

**Export as Markdown** saves every finding, with its numbers and rule code, as a `.md` file named after the source file (for example `insights-sales.md`). The file is generated in the browser from the findings already on screen: nothing is sent anywhere and nothing extra is stored. It opens in any text editor and renders in Markdown viewers such as GitHub or VS Code.

- **Layout:** findings are grouped by severity (Important, Worth checking, Good to know) and numbered through the file. Each finding's numbers form a small table.
- **Deterministic:** the same findings always give the same file. There is no timestamp in it.
- **Safe text:** column names and values from your data are escaped, so a Markdown viewer shows them literally. A value like `[click](http://…)` or `<img …>` never becomes a link or HTML.

## Severity

| Label in the app | Value | Meaning |
|---|---|---|
| Important | `high` | Likely to distort any analysis: a completely empty column, at least half of a column missing, at least 10% duplicate rows. |
| Worth checking | `medium` | Should be looked at before relying on totals or averages. |
| Good to know | `info` | Describes the data: its shape, period, identifiers and relationships. |

Findings are listed by severity, then by strength. At most 25 are returned; the panel shows 8 and expands to all.

## Rules

| Code | Fires when | Severity |
|---|---|---|
| `EMPTY_COLUMN` | Every value in a column is missing. | high |
| `MISSING_VALUES` | At least 5% of a column is missing. | info from 5%, medium from 20%, high from 50% |
| `DUPLICATE_ROWS` | Some rows are exact copies of others. | medium; high from 10% |
| `CONSTANT_COLUMN` | Every filled row has the same value. | medium |
| `IDENTIFIER_COLUMN` | A text column, or an integer column that is near-sequential (at least half of the range between its minimum and maximum is used) or named like an id (`id`, `code`, `no`, `number`, `key`...), is unique in every row, in a dataset of at least 10 rows. A unique measurement such as daily trading volume is not an identifier, and neither is free text (values averaging 40+ characters, mostly 4+ words, such as descriptions). | info |
| `PLACEHOLDER_VALUE` | A numeric column uses a code such as 999, 9999, -1 or -999 as its minimum or maximum for at least 1% of rows (and 5 rows), clearly apart from the other values. The column is then left out of outliers, skew, correlations and group differences, which the code would distort. | medium |
| `CAPPED_VALUE` | In a numeric column with at least 20 distinct values, the maximum holds at least 2% of the values (and 10 rows), and at least 5 × as many as the values just below it: the data looks cut off at that limit. | medium |
| `OUTLIERS` | Values fall outside Tukey's fences (more than 1.5 × the interquartile range beyond the middle half), with at least 8 values. Below 30 values the fences are 3 × the interquartile range (Tukey's "far out"), because in 20 values one just past 1.5 × is ordinary noise. In a column with fewer than 10 distinct values, only a value that occurs once can be an outlier: a party of 6 that occurs 4 times is ordinary, a single 999 among three price levels is not. | info; medium when at least 1% of values |
| `SEPARATE_VALUE_GROUP` | More than 10% of values are beyond the fences. That many usually means a long tail or two kinds of rows (two price levels, for example), not errors. | info |
| `SKEWED_DISTRIBUTION` | Sample skewness \|g1\| ≥ 1, with at least 20 values and 10 distinct values. Coarse data such as 1–5 ratings is skipped, and so is a skew that barely moves the average (mean within 5% of the median, unless the median is 0). | info |
| `DATE_RANGE` | A date or timestamp column has values; states its first and last date. | info |
| `DATE_GAP` | The largest gap between consecutive dates is at least 7 days and more than 5 × the typical step, with at least 7 distinct dates. | medium |
| `DOMINANT_CATEGORY` | One value makes up at least 80% of a text column with 2–50 distinct values and at least 10 filled rows. | info |
| `NUMBERS_AS_TEXT` | A text column has at least 10 filled values, at least 80% of them parse as finite numbers, and at least 1 does not (for example `1,200`, `12 kg` or `TBD`). Up to 3 blocking values are quoted; `nan` and `inf` do not count as numbers. Codes such as postal codes are often correctly text, and the finding says so. | medium |
| `CORRELATION` | Two numeric columns have Pearson \|r\| ≥ 0.70 over at least 10 rows. At most 25 columns are compared (300 pairs), and the strongest 5 are reported. | info |
| `GROUP_DIFFERENCE` | For a category column (2–20 groups with at least 5 rows each) and a numeric column with no negative values (a ratio needs a true zero, so temperatures are skipped), the highest group's **median and mean** are both at least 2 × the lowest group's, and a Mann-Whitney rank test says those two groups differ at the 1% level after a Bonferroni correction for every pair of groups (with 20 groups, 190 pairs). Class codes and ratings (whole numbers in a run of at most 10, such as 1–3) are skipped. One finding per numeric column; the best 3 are reported. | info |

### Why some rules are stricter than they first look

These checks were added after testing on realistic data, where the simpler versions produced false findings:
- **Group differences need both the median and the mean.** With medians alone, a discount column that only takes 0, 5, 10 and 15 showed a "2x" difference by chance. With means alone, a single extreme row could make one region look higher.
- **Skewness is computed from the values, not from mean minus median.** For 3–5 ratings the median is always a whole number, which made left-skewed ratings look right-skewed.
- **A large share beyond the fences is not called "outliers".** A price column with two regional price levels had 21% of its values "outside the range". It is reported as a separate group instead.

### Tested on public datasets (1.5.0)

Rule set 1.2 was checked against 10 well-known public datasets, reading every finding: cars, diamonds (53,940 rows, sampled), movies, mpg, penguins, Seattle weather, stocks, NYC taxis, tips and Titanic. Most findings were correct and useful, for example Titanic's 77% missing `deck` and 107 duplicated rows, or taxi distance by borough. Three kinds were misleading and are fixed:

- **Ratios of temperatures:** "temp_min is 17.7x higher for sun than snow". Celsius has no true zero, so a group difference now needs a column that never goes negative.
- **Outliers in small counts:** a party of 6 (tips), 6 taxi passengers or 8 siblings (Titanic) were called "unusually high". In a column with fewer than 10 distinct values, only a value that occurs once can now be an outlier, so a single typo among a few price levels is still caught.
- **Skew with no visible effect:** "tip is skewed (mean 3, median 2.9)". The mean must now differ from the median by at least 5%.

Across the 10 files this removed 8 findings (111 to 105 total, with one correct finding that had been cut by the 25-finding cap now shown). Each case has a regression test.

### Tested on business datasets (1.6.0)

Rule set 1.3 was also checked against 9 business-style public datasets: telecom customer churn, bank marketing (semicolon-delimited, 41,188 rows), California housing, supermarket sales, insurance charges, German credit, Cars93, Apple stock prices and Gapminder. Two real data-quality problems were being missed and are now reported, and two kinds of finding were misleading:

- **Placeholder codes:** bank marketing's `pdays` uses 999 for "never contacted" in 96% of rows. The app now says so instead of reporting "pdays is 199.8x higher for 'nonexistent'".
- **Capped values:** California housing's `median_house_value` stops at 500,001 (936 rows) and `housing_median_age` at 52 (1,229 rows).
- **Unique measurements:** Apple's daily trading volume was called an identifier. Integer identifiers now have to be near-sequential or named like an id.
- **Repeats and codes:** three telecom findings said the same thing through three columns, so there is now one group difference per numeric column. A ratio between Titanic's class codes (1–3) is no longer reported.

Both sets were re-run after the change: the 10 earlier datasets lost only repeated or code-based findings, and every intended fix on the 9 business datasets holds. Each case has a regression test.

### Tested on randomly chosen files (1.7.0)

Rule set 1.3 was then run on 11 CSV files drawn at random from a public collection of about 1,000 (seed 20261206, one file per dataset family): NYC transit ridership, Austin animal shelter outcomes, a credit-scoring file (150,000 rows), earthquakes, red wine quality, US city populations, car sharing, monthly milk production, horoscopes, a t-SNE embedding and 20-row word vectors. Most findings were correct, for example the wine file's 15% duplicate rows or the credit file's 20% missing `monthlyincome`. Five kinds were wrong or misleading and are fixed:

- **Free text as an identifier:** every horoscope `description` is a different sentence. Text is not a key.
- **Chance differences between tiny groups:** "lucky_number is 5.6x higher for '12am' than '9am'" compared the extremes of 18 groups of about 5 random numbers each. A rank test, corrected for the number of group pairs, now has to agree.
- **Noise in very small columns:** 14 "outlier" findings on 20-row embedding dimensions. Below 30 values only far-out values count; 2 remain.
- **Years with separators:** "the most extreme is 1,993" now reads 1993.
- **Rounding near 1:** a wine density of 1.00369 was shown as "1"; it is now 1.004.

The 19 earlier datasets were re-run: their findings are unchanged except for number formatting and one group difference in the German credit file (a 7.5x difference between purposes with 12 and 9 rows), which no longer passes the rank test; a better supported one (2.3x, by property) takes its place. Each case has a regression test.

Not fixed, because dates are read when a file is imported and changing that is a larger change: month strings such as `1962-01` and US-style dates such as `01/02/1965` are kept as text, so they get no date range and a unique month column is reported as an identifier.

## Wording

- Relationships are described as columns that "rise together" or groups that "differ". Every relationship finding states that it is **not proof of a cause**.
- Findings state the evidence behind them, such as counts, percentages, medians or the date range, so they can be checked.
- An empty panel says that no notable pattern was found. It does not say that the data is correct.

## Limits

- **Sampling:** value-based rules read at most 20,000 rows, evenly spaced through the file, always the same rows for the same file. The panel says when a sample was used. Rules based on the profile (missing values, duplicates, identifiers, date range) always use every row.
- **Columns:** value-based rules look at the first 100 columns.
- **Time:** the rules stop after a 10-second budget, and the panel then says that some checks were skipped. A dataset of 100 columns takes about 4.5 s on a typical PC.
- **Failures:** a failure to compute insights never affects the upload or the rest of the dashboard.
