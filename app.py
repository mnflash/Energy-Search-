
"""
Energy Infrastructure Target Finder - Python Prototype

Purpose:
- Limited-filter target discovery for energy / infrastructure verticals.
- Returns company/project targets and suggested people-search queries.
- Supports optional live web search through SerpAPI or Brave Search API.
- Does NOT scrape LinkedIn directly. It uses public search queries to discover public LinkedIn profile URLs.

Run:
    pip install -r requirements.txt
    streamlit run app.py

API keys:
    Option A: Set SERPAPI_KEY in your environment.
    Option B: Set BRAVE_API_KEY in your environment.
    Option C: Run without keys; the app generates search links/queries and lets you paste findings manually.
"""

from __future__ import annotations

import os
import re
import json
import urllib.parse
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests
import streamlit as st


# ----------------------------
# Configuration
# ----------------------------

VERTICALS = [
    "Renewables / Solar / Wind",
    "Battery Storage",
    "Grid / Transmission",
    "Utility Services",
    "Water / Environmental Infrastructure",
    "Oil & Gas / Pipeline Services",
    "Industrial Infrastructure",
]

GEOGRAPHY_DEFAULT = "Minnesota Iowa Wisconsin North Dakota South Dakota"

ANGLES = [
    "Find hidden developers / project sponsors",
    "Find capital raise candidates",
    "Find M&A / consolidation targets",
    "Find contractors with backlog",
    "Find refinancing / special situations",
]

PUBLIC_SOURCES = [
    ("FERC eLibrary", "https://elibrary.ferc.gov/"),
    ("MISO Generator Interconnection Queue", "https://www.misoenergy.org/planning/resource-utilization/GI_Queue/"),
    ("MISO Active Project Map", "https://giqueue.misoenergy.org/PublicGiQueueMap/index.html"),
    ("Interconnection.fyi", "https://www.interconnection.fyi/"),
    ("Berkeley Lab Queue Maps", "https://emp.lbl.gov/maps-projects-region-state-and-county"),
    ("EIA Electricity Data", "https://www.eia.gov/electricity/data.php"),
    ("EPA ECHO", "https://echo.epa.gov/"),
    ("SAM.gov", "https://sam.gov/"),
    ("OpenCorporates", "https://opencorporates.com/"),
]


@dataclass
class SearchResult:
    title: str
    url: str
    snippet: str
    query: str


@dataclass
class Target:
    company: str
    evidence: str
    likely_angle: str
    priority_score: int
    confidence: str
    source_url: str
    source_snippet: str
    best_roles: str
    linkedin_queries: str
    thesis: str


# ----------------------------
# Query generation
# ----------------------------

def terms_for(vertical: str) -> Dict[str, str]:
    mapping = {
        "Renewables / Solar / Wind": {
            "company": "renewable energy developer",
            "project": "solar OR wind project",
            "asset": "solar wind renewable energy project",
        },
        "Battery Storage": {
            "company": "battery storage developer",
            "project": "battery energy storage project",
            "asset": "BESS battery storage project",
        },
        "Grid / Transmission": {
            "company": "transmission grid services",
            "project": "transmission line OR substation project",
            "asset": "transmission substation grid project",
        },
        "Utility Services": {
            "company": "utility services contractor",
            "project": "utility construction project",
            "asset": "utility infrastructure contract",
        },
        "Water / Environmental Infrastructure": {
            "company": "water environmental infrastructure",
            "project": "water wastewater infrastructure project",
            "asset": "wastewater water infrastructure project",
        },
        "Oil & Gas / Pipeline Services": {
            "company": "pipeline oil gas services",
            "project": "pipeline project",
            "asset": "pipeline oil gas infrastructure project",
        },
        "Industrial Infrastructure": {
            "company": "industrial infrastructure services",
            "project": "industrial facility expansion",
            "asset": "industrial infrastructure facility expansion",
        },
    }
    return mapping.get(vertical, {"company": vertical, "project": vertical, "asset": vertical})


def generate_queries(vertical: str, geography: str, angle: str) -> List[str]:
    t = terms_for(vertical)

    if "hidden developers" in angle:
        return [
            f'"{t["project"]}" "{geography}" "interconnection queue" developer',
            f'"{t["project"]}" "{geography}" "conditional use permit" applicant',
            f'"{t["project"]}" "{geography}" "planning commission" "public hearing"',
            f'"{t["project"]}" "{geography}" "project LLC" OR "Holdings LLC"',
            f'"{t["project"]}" "{geography}" "registered agent" developer',
            f'"{t["asset"]}" "{geography}" "site permit" "developer"',
        ]

    if "capital raise" in angle:
        return [
            f'"{t["company"]}" "{geography}" "expansion" OR "new facility"',
            f'"{t["company"]}" "{geography}" "contract awarded" OR backlog',
            f'"{t["company"]}" "{geography}" "project finance" OR "construction financing"',
            f'"{t["company"]}" "{geography}" "fleet expansion" OR "equipment financing"',
            f'"{t["company"]}" "{geography}" "CFO" "appointed" OR "joins as CFO"',
            f'"{t["company"]}" "{geography}" "growth capital"',
        ]

    if "M&A" in angle:
        return [
            f'"{t["company"]}" "{geography}" acquired OR acquisition OR recapitalization',
            f'"{t["company"]}" "{geography}" "private equity" "portfolio company"',
            f'"{t["company"]}" "{geography}" "family owned" OR "founder owned"',
            f'"{t["company"]}" "{geography}" "platform investment"',
            f'"{t["company"]}" "{geography}" "strategic investment"',
            f'"{t["company"]}" "{geography}" "recapitalized by"',
        ]

    if "contractors" in angle:
        return [
            f'"{t["company"]}" "{geography}" "awarded contract"',
            f'"{t["company"]}" "{geography}" "bid tabulation"',
            f'"{t["company"]}" "{geography}" "municipal contract"',
            f'"{t["company"]}" "{geography}" "request for proposals"',
            f'"{t["company"]}" "{geography}" "notice to proceed"',
            f'"{t["company"]}" "{geography}" "contract award"',
        ]

    # refinancing / special situations
    return [
        f'"{t["company"]}" "{geography}" "credit facility" OR refinancing',
        f'"{t["company"]}" "{geography}" "UCC filing" lender',
        f'"{t["company"]}" "{geography}" "mechanic\'s lien" OR lawsuit',
        f'"{t["company"]}" "{geography}" "debt maturity" OR "covenant"',
        f'"{t["company"]}" "{geography}" "restructuring" OR "special situations"',
        f'"{t["company"]}" "{geography}" "amended credit agreement"',
    ]


# ----------------------------
# Search API wrappers
# ----------------------------

def google_search_url(query: str) -> str:
    return "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)


def serpapi_search(query: str, api_key: str, num: int = 5) -> List[SearchResult]:
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google",
        "q": query,
        "num": num,
        "api_key": api_key,
    }
    r = requests.get(url, params=params, timeout=25)
    r.raise_for_status()
    data = r.json()
    results = []
    for item in data.get("organic_results", [])[:num]:
        results.append(SearchResult(
            title=item.get("title", ""),
            url=item.get("link", ""),
            snippet=item.get("snippet", ""),
            query=query,
        ))
    return results


def brave_search(query: str, api_key: str, num: int = 5) -> List[SearchResult]:
    url = "https://api.search.brave.com/res/v1/web/search"
    headers = {
        "Accept": "application/json",
        "X-Subscription-Token": api_key,
    }
    params = {"q": query, "count": num}
    r = requests.get(url, headers=headers, params=params, timeout=25)
    r.raise_for_status()
    data = r.json()
    results = []
    for item in data.get("web", {}).get("results", [])[:num]:
        results.append(SearchResult(
            title=item.get("title", ""),
            url=item.get("url", ""),
            snippet=item.get("description", ""),
            query=query,
        ))
    return results


def run_searches(queries: List[str], max_per_query: int = 4) -> Tuple[List[SearchResult], str]:
    serp_key = os.getenv("SERPAPI_KEY", "").strip()
    brave_key = os.getenv("BRAVE_API_KEY", "").strip()

    all_results: List[SearchResult] = []
    mode = "links_only"

    for q in queries:
        try:
            if serp_key:
                all_results.extend(serpapi_search(q, serp_key, max_per_query))
                mode = "serpapi"
            elif brave_key:
                all_results.extend(brave_search(q, brave_key, max_per_query))
                mode = "brave"
            else:
                all_results.append(SearchResult(
                    title="Open search manually",
                    url=google_search_url(q),
                    snippet="No API key found. This is a manual search link.",
                    query=q,
                ))
        except Exception as exc:
            all_results.append(SearchResult(
                title="Search error - open manually",
                url=google_search_url(q),
                snippet=f"Error using API: {exc}",
                query=q,
            ))

    return dedupe_results(all_results), mode


def dedupe_results(results: List[SearchResult]) -> List[SearchResult]:
    seen = set()
    clean = []
    for r in results:
        key = normalize_url(r.url)
        if key and key not in seen:
            seen.add(key)
            clean.append(r)
    return clean


def normalize_url(url: str) -> str:
    if not url:
        return ""
    return url.split("?")[0].rstrip("/").lower()


# ----------------------------
# Target extraction / scoring
# ----------------------------

COMPANY_SUFFIX_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&.,'\- ]{2,80}\s(?:LLC|Inc\.?|Corporation|Corp\.?|Company|Co\.?|Holdings|Partners|Energy|Solar|Wind|Storage|Power|Utilities|Infrastructure|Services|Constructors|Contractors|Development|Renewables))\b"
)

PROJECT_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&.,'\- ]{2,80}\s(?:Solar|Wind|Storage|Battery|Transmission|Pipeline|Water|Energy)\s(?:Project|LLC|Facility|Farm|Center|Station|Line))\b"
)


def extract_candidate_name(result: SearchResult) -> str:
    text = f"{result.title} {result.snippet}"
    for regex in [PROJECT_RE, COMPANY_SUFFIX_RE]:
        m = regex.search(text)
        if m:
            return clean_name(m.group(1))
    # Fallback: use title before separators
    fallback = re.split(r"[-|:–—]", result.title)[0].strip()
    return clean_name(fallback[:90]) or "Unknown Target"


def clean_name(name: str) -> str:
    name = re.sub(r"\s+", " ", name or "").strip(" .,-|:")
    # Remove common junk phrases
    junk = ["Public Notice", "Planning Commission", "County Board", "Agenda", "Meeting Minutes"]
    for j in junk:
        name = name.replace(j, "").strip()
    return name


def evidence_type_from_text(result: SearchResult) -> str:
    txt = f"{result.title} {result.snippet} {result.url}".lower()
    if any(k in txt for k in ["interconnection", "queue", "ppa", "site permit", "docket", "ferc", "puc"]):
        return "Permit / docket / queue"
    if any(k in txt for k in ["awarded contract", "bid tabulation", "request for proposals", "notice to proceed", "procurement"]):
        return "Contract / procurement award"
    if any(k in txt for k in ["registered agent", "secretary of state", "business entity", "opencorporates"]):
        return "Entity record / registered agent"
    if any(k in txt for k in ["credit facility", "refinancing", "lien", "covenant", "restructuring", "bankruptcy"]):
        return "Debt / distress clue"
    return "Company website / article"


def classify_angle(vertical: str, angle: str, evidence_type: str, text: str) -> str:
    txt = text.lower()
    if evidence_type == "Permit / docket / queue":
        if "renewables" in vertical.lower() or "battery" in vertical.lower():
            return "Project finance / JV / asset sale"
        return "Project capital / strategic partner"
    if evidence_type == "Contract / procurement award":
        return "Working capital / equipment finance / acquisition financing"
    if evidence_type == "Entity record / registered agent":
        return "Hidden sponsor / developer tracing"
    if evidence_type == "Debt / distress clue":
        return "Refinancing / special situations"
    if "acquired" in txt or "acquisition" in txt or "recapital" in txt:
        return "M&A / consolidation"
    if "cfo" in txt or "growth capital" in txt or "expansion" in txt:
        return "Growth capital"
    return "Research lead"


def best_roles_for(likely_angle: str) -> List[str]:
    if "Project finance" in likely_angle or "Project capital" in likely_angle:
        return ["Head of Development", "Project Finance", "CFO"]
    if "Refinancing" in likely_angle:
        return ["CFO", "VP Finance", "CEO"]
    if "Working capital" in likely_angle or "equipment" in likely_angle:
        return ["CFO", "CEO", "Founder / Owner"]
    if "M&A" in likely_angle:
        return ["Founder / Owner", "CEO", "Corp Dev / Strategy", "PE Sponsor"]
    if "Hidden sponsor" in likely_angle:
        return ["Registered Agent", "Founder / Owner", "Head of Development"]
    return ["CEO", "Founder / Owner", "CFO"]


def linkedin_queries(company: str, roles: List[str]) -> List[str]:
    queries = []
    for role in roles[:4]:
        queries.append(f'site:linkedin.com/in "{company}" "{role}"')
    return queries


def score_target(evidence_type: str, likely_angle: str, source_snippet: str, url: str) -> Tuple[int, str]:
    score = {
        "Permit / docket / queue": 82,
        "Contract / procurement award": 76,
        "Entity record / registered agent": 70,
        "Debt / distress clue": 78,
        "Company website / article": 58,
    }.get(evidence_type, 50)

    if "Project finance" in likely_angle or "Refinancing" in likely_angle:
        score += 6
    if len(source_snippet or "") > 80:
        score += 5
    if any(domain in url.lower() for domain in ["ferc.gov", "eia.gov", "epa.gov", "sam.gov", ".gov", "misoenergy.org"]):
        score += 5

    score = min(100, score)
    confidence = "High" if score >= 85 else "Medium-High" if score >= 75 else "Medium" if score >= 60 else "Low"
    return score, confidence


def build_thesis(company: str, vertical: str, evidence_type: str, likely_angle: str, snippet: str) -> str:
    return (
        f"{company} appears relevant because the source evidence is a {evidence_type.lower()} signal. "
        f"For {vertical}, the likely banking angle is {likely_angle.lower()}. "
        f"Validate the true sponsor/parent, then find the decision-maker tied to the event. "
        f"Evidence note: {snippet[:300]}"
    )


def build_targets_from_results(results: List[SearchResult], vertical: str, angle: str) -> List[Target]:
    targets = []
    for r in results:
        company = extract_candidate_name(r)
        if company.lower() in {"open search manually", "unknown target", "search error"}:
            continue
        evidence = evidence_type_from_text(r)
        likely = classify_angle(vertical, angle, evidence, f"{r.title} {r.snippet}")
        roles = best_roles_for(likely)
        score, conf = score_target(evidence, likely, r.snippet, r.url)
        lq = linkedin_queries(company, roles)
        thesis = build_thesis(company, vertical, evidence, likely, r.snippet)

        targets.append(Target(
            company=company,
            evidence=evidence,
            likely_angle=likely,
            priority_score=score,
            confidence=conf,
            source_url=r.url,
            source_snippet=r.snippet,
            best_roles=", ".join(roles),
            linkedin_queries="\n".join(lq),
            thesis=thesis,
        ))

    # Dedupe by company name
    seen = set()
    unique = []
    for t in sorted(targets, key=lambda x: x.priority_score, reverse=True):
        k = t.company.lower()
        if k not in seen and len(k) > 3:
            seen.add(k)
            unique.append(t)
    return unique


# ----------------------------
# Streamlit UI
# ----------------------------

def main() -> None:
    st.set_page_config(page_title="Energy Infrastructure Target Finder", layout="wide")

    st.title("Energy Infrastructure Target Finder")
    st.caption("Limited filters → Run → companies/project sponsors + best contact roles + LinkedIn search queries.")

    with st.sidebar:
        st.header("Filters")
        vertical = st.selectbox("Vertical", VERTICALS)
        geography = st.text_input("Geography", GEOGRAPHY_DEFAULT)
        angle = st.selectbox("Target Angle", ANGLES)
        max_per_query = st.slider("Results per query", 2, 10, 4)

        st.divider()
        st.subheader("API mode")
        serp = bool(os.getenv("SERPAPI_KEY", "").strip())
        brave = bool(os.getenv("BRAVE_API_KEY", "").strip())
        if serp:
            st.success("SERPAPI_KEY detected")
        elif brave:
            st.success("BRAVE_API_KEY detected")
        else:
            st.warning("No search API key detected. App will generate manual search links.")

        run = st.button("Run", type="primary", use_container_width=True)

    queries = generate_queries(vertical, geography, angle)

    if run:
        with st.spinner("Running target discovery..."):
            results, mode = run_searches(queries, max_per_query=max_per_query)
            targets = build_targets_from_results(results, vertical, angle)

        st.session_state["results"] = [asdict(r) for r in results]
        st.session_state["targets"] = [asdict(t) for t in targets]
        st.session_state["mode"] = mode

    st.subheader("Search Queries")
    st.write("These are the queries the app uses.")
    st.dataframe(pd.DataFrame({"query": queries, "manual_search_url": [google_search_url(q) for q in queries]}), use_container_width=True)

    st.subheader("Public Sources")
    st.write("Use these for manual validation and sponsor tracing.")
    st.dataframe(pd.DataFrame(PUBLIC_SOURCES, columns=["source", "url"]), use_container_width=True)

    targets_data = st.session_state.get("targets", [])
    results_data = st.session_state.get("results", [])

    if targets_data:
        st.subheader("Targets Returned")
        df = pd.DataFrame(targets_data)
        display_cols = [
            "priority_score",
            "confidence",
            "company",
            "evidence",
            "likely_angle",
            "best_roles",
            "source_url",
            "linkedin_queries",
            "thesis",
        ]
        st.dataframe(df[display_cols], use_container_width=True, height=500)

        st.download_button(
            "Download targets CSV",
            data=df.to_csv(index=False),
            file_name="energy_infrastructure_targets.csv",
            mime="text/csv",
            use_container_width=True,
        )

        st.subheader("Target Detail")
        selected = st.selectbox("Select target", df["company"].tolist())
        row = df[df["company"] == selected].iloc[0]
        st.markdown(f"### {row['company']}")
        st.write(f"**Priority:** {row['priority_score']} | **Confidence:** {row['confidence']}")
        st.write(f"**Likely angle:** {row['likely_angle']}")
        st.write(f"**Best roles:** {row['best_roles']}")
        st.write(f"**Source:** {row['source_url']}")
        st.write(row["thesis"])
        st.markdown("#### LinkedIn profile search queries")
        for q in row["linkedin_queries"].split("\n"):
            st.markdown(f"- [{q}]({google_search_url(q)})")

    elif results_data:
        st.info("Search ran, but no structured company targets were extracted. Review raw results below.")
        st.dataframe(pd.DataFrame(results_data), use_container_width=True, height=400)
    else:
        st.info("Click Run to search. Without an API key, the app returns manual search links.")


if __name__ == "__main__":
    main()
