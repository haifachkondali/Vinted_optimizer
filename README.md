# Vinted Optimizer

Python CLI that analyses second-hand clothing listings on Vinted and suggests how to improve them: a score per listing, a price recommendation, three alternative titles and a rewritten description. Built for my own resale activity.

## What it does

- **Loads listings** from a seller profile or a catalog search (Vinted scraping), a JSON file, or a Vinted GDPR data export (folder or ZIP)
- **Scores each listing** from 0 to 10 using brand demand, price, condition, description length and photos
- **Recommends a price** based on the brand's demand level
- **Generates 3 titles and a description** with Gemini, falling back automatically across models when one is rate-limited, or with rule-based templates when run with `--no-ai`
- **Writes reports**: one Markdown report per item plus a consolidated JSON file

## Quick start

```bash
pip install -r requirements.txt
cp .env.example .env        # add your GEMINI_API_KEY (free key from Google AI Studio)
python main.py --user YOUR_VINTED_USERNAME --max 20
```

Other input sources:

```bash
python main.py --catalog "nike air max 42"     # analyse competing listings
python main.py --file items.json
python main.py --export-zip vinted_export.zip
python main.py --user YOUR_VINTED_USERNAME --no-ai
```

Reports are written to `output_vinted/` (change it with `--output`).

## Project layout

```
core/
  scraper_api.py    seller and catalog scraping
  html_parser.py    GDPR export parsing
  analyser.py       scoring, pricing, titles, description
  gemini_client.py  Gemini calls with model fallback
  reporter.py       Markdown and JSON reports
  models.py, utils.py, constants.py
tests/
main.py             Typer CLI entry point
```

More detail in [ARCHITECTURE.md](ARCHITECTURE.md).
