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
2. **EU only**: imports by CN8 by origin (Eurostat)
3. **US only**: year-to-date imports (Census)
4. **Brazil → country**: what Brazil already exports there (Comex Stat)
5. **Tariff**: MFN vs. Brazil vs. China (WITS)

## Keys

Optional. Put them in the environment or in a `.env` file in the current folder (or point `RAIO_X_ENV` at one):

```env
COMTRADE_KEY=...   # https://comtradedeveloper.un.org/ (free tier)
CENSUS_KEY=...     # https://api.census.gov/data/key_signup.html
```

## Notes

- WITS tariffs by partner lag a year or more (the year is shown). Confirm the current rate with the destination's customs or Access2Markets (EU).
- Countries that don't report to Comtrade show "sem dado"; use mirror data in that case.
- A country takes a few minutes: the public APIs are rate-limited and WITS is queried year by year until it finds data.
- `paises_comexstat.json` maps ISO-3 codes to Comex Stat country codes.

## License

[MIT](LICENSE)
