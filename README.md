# Energy Infrastructure Target Finder - Python Prototype

## What it does

This is a limited-filter Python app for energy/infrastructure origination.

Inputs:
- Vertical
- Geography
- Target angle

Outputs:
- Company / project sponsor targets
- Evidence type
- Likely banking angle
- Priority score
- Best contact roles
- Public LinkedIn profile search queries
- Banker thesis
- CSV export

## Important

This app does **not** scrape LinkedIn. It generates public search queries like:

```text
site:linkedin.com/in "Company Name" "CFO"
site:linkedin.com/in "Company Name" "Head of Development"
```

That is safer and more practical.

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
streamlit run app.py
```

## Optional live search APIs

Set one of these environment variables:

```bash
export SERPAPI_KEY="your_key_here"
```

or

```bash
export BRAVE_API_KEY="your_key_here"
```

Without an API key, the app still works as a query/link generator.

## Recommended workflow

1. Select vertical, geography, and target angle.
2. Click Run.
3. Review returned companies/project sponsors.
4. Open LinkedIn profile search queries.
5. Download CSV.
6. Validate evidence before outreach.

## Best next upgrade

Add:
- Apollo import/API for contact details
- PitchBook/Preqin CSV import
- State Secretary of State entity tracing
- EIA/EPA/FERC direct data connectors
