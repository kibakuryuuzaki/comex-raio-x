# comex-raio-x

**Market X-ray for Brazilian exporters.** Give it a country and your product codes (NCM), and it pulls official trade data from five public sources into a single Markdown report: how big the market is, who supplies it, how much Brazil already sells there, and what tariff you'll pay compared with China.

A single Python file using only the standard library. No API key is required to start (keys unlock more data).

> 🇧🇷 *Raio-X de mercado para exportadores: tamanho do mercado, países concorrentes, quanto o Brasil já vende, tarifa Brasil × China, a partir de fontes oficiais e gratuitas. O relatório sai em português.*

## Sources

| Source | What it gives | Key |
|---|---|---|
| [UN Comtrade](https://comtradeplus.un.org/) | Country imports by HS6 and origin; local industry (the country's own exports) | optional `COMTRADE_KEY` (without one: public preview) |
| [Comex Stat](https://comexstat.mdic.gov.br/) (MDIC) | Brazil's exports to the country by 8-digit NCM, last year + year to date | none |
| [Eurostat Comext](https://ec.europa.eu/eurostat/comext/) | For EU countries: imports by CN8 from World / extra-EU / China / Vietnam / India / Turkey / Brazil | none |
| [WITS / TRAINS](https://wits.worldbank.org/) (World Bank) | MFN tariff and the rate actually paid by Brazil and by China | none |
| [US Census](https://www.census.gov/foreign-trade/) | For the US: year-to-date imports by HS6 and origin | `CENSUS_KEY` (free) |

## Usage

```bash
python raio_x.py <ISO2 countries...> --ncm <NCM,NCM,...> [--extra <HS6>] [--saida report.md]
```

```bash
# Roasted coffee into Chile and Germany, comparing with the wider "coffee extracts" family
python raio_x.py CL DE --ncm 09012100 --extra 210111 --saida coffee.md
```

| Option | Meaning |
|---|---|
| countries | One or more ISO-2 codes (`US`, `DE`, `MX`…) |
| `--ncm` | Your 8-digit NCM codes (required). HS6 = first 6 digits |
| `--extra` | A broader HS6 to compare the market size against (optional) |
| `--saida` | Write to a file instead of stdout |

## Report sections

1. **Market size**: total imports of your products (Comtrade)
   - 1a. product mix, i.e. what is imported most
   - 1b. top 10 supplier countries, with Brazil's position
   - 1c. top 5 origins per product
   - 1d. local industry: the country's own exports relative to its imports
2. **EU only**: imports by origin (Eurostat), by HS6 and by your NCM read as a CN8 code
3. **US only**: year-to-date imports (Census)
4. **Brazil → country**: what Brazil already exports there (Comex Stat)
5. **Tariff**: MFN vs. Brazil vs. China (WITS)

## Keys

Optional. Put them in the environment or in a `.env` file in the current folder (or point `RAIO_X_ENV` at one):

```env
COMTRADE_KEY=...   # https://comtradedeveloper.un.org/ (free tier)
CENSUS_KEY=...     # https://api.census.gov/data/key_signup.html
```

## Reading the numbers

- **Units:** Comtrade imports are **US$ CIF**; Comex Stat (Brazil's exports) is **US$ FOB**; Eurostat is **€**. Values only, no quantities.
- **Year:** Comtrade uses the most recent of the last 4 years in which the country reported **all** your HS6 codes (or the one with the most, flagged). If the country didn't publish a World total, the total is the sum of origins, and the report says so.
- **No key:** the Comtrade preview returns at most 500 rows; if a product hits that, the report warns that the origin list may be cut.
- **EU:** NCM and the EU's CN8 match only up to 6 digits. The HS6 rows are the reliable ones; the 8-digit rows read your NCM as a CN8 code, which may be a different product or not exist.
- **Tariffs:** WITS by partner lags a year or more (the year is shown), and preferences recorded for a group (Mercosur, ALADI) may not show up when asking by country, so "sem preferência" means *check it*, not *none*. Specific or mixed duties are shown as they come. Confirm the current rate with the destination's customs or Access2Markets (EU).
- **A source that fails** (down, rate-limited, bad key) is named at the end of that country's section, so a gap is never shown as zero.

## Notes

- Countries that don't report to Comtrade show "sem dado"; use mirror data in that case.
- A country takes a few minutes: the public APIs are rate-limited and WITS is queried year by year until it finds data.
- `paises_comexstat.json` maps ISO-3 codes to Comex Stat country codes.
- Inputs are checked up front: NCMs must have 8 digits, `--extra` 6 digits, countries 2 letters.

Thanks to Grok (xAI) for the review behind the 2026-12-06 fixes.

## License

[MIT](LICENSE)
