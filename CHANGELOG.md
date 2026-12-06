# Release notes

## 1.7.0 — 6 December 2026

### Insights tested on randomly chosen files
The insight rules were run on 11 CSV files drawn at random from a public collection of about 1,000, and every finding was read. Five kinds of finding were wrong or misleading and are fixed:

- Free text (for example a horoscope's description) is no longer called an identifier.
- A group difference now also needs a rank test (Mann-Whitney, 1% level, corrected for the number of group pairs). This removes chance differences between many tiny groups, such as "lucky_number is 5.6x higher for '12am' than '9am'".
- Columns with fewer than 30 values only report far-out values (3 × the interquartile range). A 20-row file of word vectors went from 14 "outlier" findings to 2.
- Years are written as years in findings (1993, not 1,993).
- Numbers keep 4 significant digits (a density of 1.00369 reads 1.004, not 1), as the evidence table already did.

Rule set version 1.4. The 19 datasets checked for 1.5.0 and 1.6.0 were re-run: only number formatting changed, plus one thin group difference in the German credit file (12 vs 9 rows) that no longer passes the rank test. Details are in [docs/INSIGHTS.md](docs/INSIGHTS.md).

Also included: dependency updates since 1.6.0: Next.js 16.5.0, lossless-json 4.3.4, and annotated-doc 0.0.7, anyio 4.16.0, typing-inspection 0.4.5 and click 8.5.1 in the bundled runtime.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.7.0.exe` (106,656,295 bytes) | `8e8528ba178081da9f7537133f9c04d6591682890b42a47a25990faf8b24befb` |

Built from `main` `cdfa25e` by release run 47658385498, which re-tested this exact installer: on Windows Server 2022, the bundle smoke test, full install/reinstall/uninstall lifecycle and the upgrade from the published 1.6.0 (76 checks); on Windows Server 2025, the lifecycle and the upgrade again (57 checks). No check failed.

## 1.6.0 — 6 December 2026

### Insights catch placeholder codes and capped values
The insight rules were run on 9 business-style public datasets (telecom churn, bank marketing, California housing, supermarket sales, insurance, credit, cars, stock prices, Gapminder) and every finding was read. Two new checks catch real data-quality problems that were being missed:

- **Placeholder codes:** "'pdays' uses 999 in 96% of filled rows; it looks like a code for 'not applicable' or 'unknown', not a real value." Such a column is left out of averages-based checks, which the code would distort.
- **Capped values:** "'median_house_value' has 936 rows at exactly its maximum, 500,001; the values look capped at that limit."

Two kinds of finding were misleading and are fixed:
- A unique measurement, such as daily trading volume, is no longer called an identifier. Integer identifiers must be near-sequential or named like an id.
- There is now one group difference per numeric column (no more three findings saying the same thing), and no ratios between class codes or ratings such as 1–3.

Rule set version 1.3, with 16 rules. The 10 datasets checked for 1.5.0 were re-run: they lost only repeated or code-based findings. Details are in [docs/INSIGHTS.md](docs/INSIGHTS.md).

### Verification
The release build installs the published 1.5.0, upgrades it to 1.6.0 in place, and checks that the dataset is still served, gets insights and is unchanged on disk. Since this release, the exact built installer is also re-tested on Windows Server 2025, and the release draft requires that test to pass.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.6.0.exe` (102,359,815 bytes) | `48a78bbd3fe30171cf453c77973017fe50d8dfe2e6075099fc8d3fafb70f6230` |

Built from `main` `eb1975c` by release run 47601510446, which re-tested this exact installer: on Windows Server 2022, the bundle smoke test, full install/reinstall/uninstall lifecycle and the upgrade from the published 1.5.0 (76 checks); on Windows Server 2025, the lifecycle and the upgrade again (57 checks). No check failed.

## 1.5.0 — 30 November 2026

### More accurate insights, tested on real data
The insight rules were run on 10 public datasets (cars, diamonds, movies, mpg, penguins, Seattle weather, stocks, NYC taxis, tips, Titanic) and every finding was read. Three kinds of misleading finding are fixed:

- **No ratios for temperatures or other values that can go negative.** "temp_min is 17.7x higher for sun than snow" is meaningless in Celsius, so group differences now need a column with a true zero.
- **No "outliers" in small counts.** A party of 6 or 6 taxi passengers is not unusual. In a column with fewer than 10 distinct values, only a value that occurs once can be an outlier, so a single typo such as 999 among a few prices is still reported.
- **No skew claim when the average barely moves.** "mean 3, median 2.9" is no longer reported; the gap must be at least 5%.

Across the 10 files, 8 misleading findings disappeared and every finding judged correct was kept. Rule set version 1.2. Details and the dataset list are in [docs/INSIGHTS.md](docs/INSIGHTS.md).

### Verification
The release build installs the published 1.4.0, creates a dataset with it, upgrades to 1.5.0 in place, and checks that the dataset is still served, gets insights and is unchanged on disk.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.5.0.exe` (102,346,443 bytes) | `2e5a903614508c202a9d7cd13095f4a1dcd0d19c8fe58c1d1389914c24f3d1bb` |

Built from `main` `6cb2e2b` by release run 46345556972, which re-tested this exact installer (76 checks): bundle smoke test, full install/reinstall/uninstall lifecycle, and the upgrade from the published 1.4.0 (`UPGRADE_TEST: PASS`).

## 1.4.0 — 30 November 2026

### New: export the findings
**Export as Markdown** in "What this data says" saves all findings, their numbers and rule codes as a Markdown file (for example `insights-sales.md`), ready to paste into a report or attach to an email.

- The file is generated in your browser from the findings on screen. Nothing is sent anywhere or stored by the app.
- The same findings always give the same file; there is no timestamp.
- Text from your data is escaped, so links, images or HTML in a cell are shown as plain text in a Markdown viewer.
- The rules are unchanged (rule set 1.1).

### Verification
The release build installs the published 1.3.0, creates a dataset with it, upgrades to 1.4.0 in place, and checks that the dataset is still served, gets insights and is unchanged on disk.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.4.0.exe` (102,363,955 bytes) | `00b354880a8c721fc9b742e2a94e1ceec269c9a72560d00a13f7201cdb9dd90d` |

Built from `main` `d8a1ae8` by release run 46341828973, which re-tested this exact installer (76 checks): bundle smoke test, full install/reinstall/uninstall lifecycle, and the upgrade from the published 1.3.0 (`UPGRADE_TEST: PASS`).

## 1.3.0 — 30 November 2026

### New rule: numbers stored as text
"What this data says" now reports text columns that are almost entirely numbers, for example:

> 'price' is stored as text, but 95% of its values are numbers; 3 values such as '1,200', '12 kg' and 'TBD' stop it from being treated as numeric.

A single value like `1,200` or `12 kg` makes the whole column text, so it gets no averages, outliers or correlations. The finding names the values to clean. It also notes that codes, such as postal codes, are often correctly stored as text.

- The rule fires when a text column has at least 10 filled values, at least 80% of them are finite numbers, and at least one is not. `nan` and `inf` are not counted as numbers.
- The rule set version is now 1.1 (14 rules). The other rules are unchanged. "Show the numbers" lists the share of numeric values, the counts and the examples.

### Verification
The release build installs the published 1.2.0, creates a dataset with it, upgrades to 1.3.0 in place, and checks that the dataset is still served, gets insights and is unchanged on disk.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.3.0.exe` (102,357,008 bytes) | `b00921225a6f7a1767a8aa0708f9de52f0a7d713b8e9b449494abe8f6624b568` |

Built from `main` `5ac2ad0` by release run 46337453734, which re-tested this exact installer (76 checks): bundle smoke test, full install/reinstall/uninstall lifecycle, and the upgrade from the published 1.2.0 (`UPGRADE_TEST: PASS`).

## 1.2.0 — 30 November 2026

### New: see the numbers behind each finding
Every finding in "What this data says" now has a **Show the numbers** button. It lists the evidence the rule used, for example the gap in days and the dates around it, the outlier limits and how many values fall outside them, the medians and row counts behind a group difference, or the correlation coefficient. The finding also shows its rule's name, which is documented in [docs/INSIGHTS.md](docs/INSIGHTS.md).

- The rules and their results are unchanged (rule set 1.0): 1.2.0 shows the evidence 1.1.0 already computed.
- The numbers are computed on your PC and shown as plain text.

### Verification
The release build installs the published 1.1.0, creates a dataset with it, upgrades to 1.2.0 in place, and checks that the dataset is still served, gets insights and is unchanged on disk.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.2.0.exe` (102,363,727 bytes) | `6c312efb708e93edce06a41d82cea0a5a3ecda3f522e33da4889e97fae26aa1a` |

Built from `main` `e8e62a9` by release run 46333558494, which re-tested this exact installer: bundle smoke test, full install/reinstall/uninstall lifecycle, and the upgrade from the published 1.1.0 (`UPGRADE_TEST: PASS`). Rules and platform are unchanged from 1.1.0; see [the 1.1 verification report](docs/VERIFICATION-REPORT-1.1.md) for those.

## 1.1.0 — 27 November 2026

### New: "What this data says"
The dashboard now opens with plain-language findings about the uploaded CSV, for example:
- "'order_date' has a gap of 22 days with no rows, between 2025-08-03 and 2025-08-25."
- "'discount_pct' is missing 27% of its values (806 rows)."
- "Typical 'revenue' is 2.8x higher for 'Casablanca' (median 901.08) than for 'Rabat' (median 321.75) in 'region'."

How the findings work:
- **Rule-based and deterministic.** 13 fixed rules cover missing values, duplicates, constant and identifier columns, outliers, skew, date ranges and gaps, dominant categories, correlations and group differences. There is no AI model and no randomness: the same file always gives the same findings.
- **Local.** Findings are computed on your PC from the stored dataset and are not written to disk. Datasets saved by 1.0.0 get findings too.
- **Careful wording.** Relationship findings state that they are not proof of a cause. Each finding includes the numbers it is based on.
- **Bounded.** Large files are read from an evenly spaced sample of 20,000 rows, with a 10-second limit, and the panel says when either applies.

The rules, thresholds and limits are documented in [docs/INSIGHTS.md](docs/INSIGHTS.md).

### Other changes
- New API route: `GET /api/v1/datasets/{id}/insights`.
- Tests added: 31 unit and API tests for the rules, 4 mocked UI tests and 1 end-to-end test against the real backend.

### Unchanged
Platform, requirements, security controls and known limitations are the same as in 1.0.0 (below). Close the app and run the 1.1.0 installer over 1.0.0. Datasets are stored outside the application folder, so setup does not touch them. The release build tests that upgrade with the real installers: it installs the published 1.0.0, creates a dataset with it, upgrades to 1.1.0, and checks that the dataset is still served, gets insights and is unchanged on disk.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.1.0.exe` (102,351,042 bytes) | `aa575b6810664c9d3b25e906ebd42562d64b981fa02b7aa214e6e0a3d5ad81b5` |

Built from `main` `03b1263` (now `7b0becf` after the history rewrite; identical files) by release run 46088895257, which re-tested this exact installer: bundle smoke test, full install/reinstall/uninstall lifecycle, and the upgrade from the published 1.0.0. See [the 1.1 verification report](docs/VERIFICATION-REPORT-1.1.md).

## 1.0.0 — 27 November 2026

The first release of Data Intelligence Lab: a local-first Windows application that turns CSV files into profiled, quality-scored datasets without sending anything off your PC.

### What it does
- **CSV import** with strict parsing: encoding and delimiter detection, header validation, and explicit type inference.
- **Data Health Dashboard:** dataset totals, missing values by column, and a health score split by its 60/30/10 weights, with quality notes.
- **Column profiles** with type-specific statistics.
- **Local storage:** each dataset is saved as Parquet with its metadata, written atomically and durably, in `%USERPROFILE%\.data-intelligence-lab\storage`.

### Platform and requirements
- Windows 11, 64-bit. Windows 10 is not supported.
- Microsoft Visual C++ 2015-2022 Redistributable (x64) 14.44 or later, installed by the user. Setup and the app check for it and never download it.
- Per-user install, no administrator rights. Bundled runtimes: CPython 3.14.10 and Node.js 22.23.5.

### Security and privacy
- No telemetry. Both services listen only on `127.0.0.1`, on random ports.
- The backend refuses DNS-rebinding, cross-site and foreign-origin requests. Uploads are bounded: 200 MB, 1,000,000 rows, 1,000 columns, 32 KB per cell, 30 s of processing.
- Every installed file is listed with its SHA-256 in `manifest.json`.
- No Microsoft C runtime files are redistributed. PyArrow 26.0.1 is a source build that bundles none.
- Dependency audit: no known vulnerabilities in the Python closure (PyPI advisory database) and 0 production npm advisories.

### Known limitations
- **The installer is not code-signed.** SmartScreen warns on first run; verify the SHA-256 below before running it.
- **Closing the console window stops the app abruptly.** Saved datasets are safe because writes are atomic, but use Ctrl+C for an orderly stop.
- **Datasets are not encrypted at rest.** They are protected by your Windows account's file permissions.
- **Not tested on Windows 11 itself:** verified on Windows Server 2022 and 2025 only (see Verification).
- **Upgrade from an earlier version is untested:** 1.0.0 is the first release, so only reinstalling over 1.0.0 has been tested.

The full list is in [SECURITY.md](SECURITY.md), section 5.

### Verification
Tested in Windows CI on Server 2022 and 2025, as administrator and as a standard user: install, reinstall, uninstall, a missing VC++ runtime, Ctrl+C shutdown and restart. **Not tested on a Windows 11 client machine**: Windows 11 is the supported platform, but this release was verified on Windows Server 2022 and 2025 only. SmartScreen, Defender and a manual Start menu launch on Windows 11 have not been exercised. Please report any problem.

### Release files
| File | SHA-256 |
|---|---|
| `DataIntelligenceLab-Setup-1.0.0.exe` (102,329,462 bytes) | `4d1b26af4cc61532a2b008c4dcd9b381f8d0c3aa6e4b05291cd85e68208e1e35` |

See [Installation](docs/INSTALL.md) and [Troubleshooting](docs/TROUBLESHOOTING.md).
