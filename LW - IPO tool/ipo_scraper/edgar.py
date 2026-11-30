"""Access to SEC EDGAR: submissions, filing lists, filing documents, company facts."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from .http_client import SECClient, SECNotFound
from .textutil import Document

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik10}.json"
SUBMISSIONS_FILE_URL = "https://data.sec.gov/submissions/{name}"
COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"
ARCHIVE_BASE = "https://www.sec.gov/Archives/edgar/data"


def normalize_cik(cik) -> str:
    """Return a 10-digit, zero-padded CIK string."""
    if cik is None:
        raise ValueError("CIK is missing")
    if isinstance(cik, float):
        cik = int(cik)
    digits = re.sub(r"\D", "", str(cik))
    if not digits or int(digits) == 0:
        raise ValueError(f"Invalid CIK: {cik!r}")
    return digits.zfill(10)


def _to_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


@dataclass
class Filing:
    cik: str
    accession: str
    form: str
    filing_date: date
    report_date: date | None
    file_number: str
    primary_document: str
    description: str = ""

    @property
    def accession_nodash(self) -> str:
        return self.accession.replace("-", "")

    @property
    def folder_url(self) -> str:
        return f"{ARCHIVE_BASE}/{int(self.cik)}/{self.accession_nodash}/"

    @property
    def index_url(self) -> str:
        return f"{self.folder_url}{self.accession}-index.htm"

    @property
    def full_text_url(self) -> str:
        return f"{ARCHIVE_BASE}/{int(self.cik)}/{self.accession}.txt"

    @property
    def primary_url(self) -> str:
        doc = self.primary_document or ""
        if doc and re.search(r"\.(htm|html|txt)$", doc, re.I):
            return self.folder_url + doc
        return self.full_text_url

    @property
    def base_form(self) -> str:
        return self.form.replace("/A", "").strip()

    def has_file_number(self, file_number: str) -> bool:
        if not file_number:
            return False
        parts = {p.strip() for p in re.split(r"[,;\s]+", self.file_number or "") if p.strip()}
        return file_number in parts


def get_submissions(client: SECClient, cik: str) -> dict:
    return client.get_json(SUBMISSIONS_URL.format(cik10=normalize_cik(cik)))


def _rows_from_block(cik: str, block: dict) -> list[Filing]:
    out: list[Filing] = []
    n = len(block.get("accessionNumber", []))
    for i in range(n):
        fdate = _to_date(block["filingDate"][i])
        if fdate is None:
            continue
        out.append(
            Filing(
                cik=cik,
                accession=block["accessionNumber"][i],
                form=block["form"][i],
                filing_date=fdate,
                report_date=_to_date((block.get("reportDate") or [""] * n)[i]),
                file_number=(block.get("fileNumber") or [""] * n)[i] or "",
                primary_document=(block.get("primaryDocument") or [""] * n)[i] or "",
                description=(block.get("primaryDocDescription") or [""] * n)[i] or "",
            )
        )
    return out


def get_all_filings(client: SECClient, cik: str, submissions: dict) -> list[Filing]:
    """All filings (recent + paginated history), sorted by filing date."""
    cik10 = normalize_cik(cik)
    filings = _rows_from_block(cik10, submissions.get("filings", {}).get("recent", {}))
    for extra in submissions.get("filings", {}).get("files", []):
        try:
            block = client.get_json(SUBMISSIONS_FILE_URL.format(name=extra["name"]))
        except SECNotFound:
            continue
        filings.extend(_rows_from_block(cik10, block))
    uniq = {f.accession: f for f in filings}
    return sorted(uniq.values(), key=lambda f: (f.filing_date, f.accession))


def company_metadata(submissions: dict) -> dict:
    return {
        "company_name": submissions.get("name"),
        "sic_code": submissions.get("sic") or None,
        "sic_description": submissions.get("sicDescription") or None,
        "tickers": ", ".join(submissions.get("tickers") or []) or None,
        "exchanges": ", ".join(e for e in (submissions.get("exchanges") or []) if e) or None,
        "fiscal_year_end_mmdd": submissions.get("fiscalYearEnd") or None,
        "state_of_incorporation": submissions.get("stateOfIncorporation") or None,
    }


def get_companyfacts(client: SECClient, cik: str) -> dict | None:
    try:
        return client.get_json(COMPANYFACTS_URL.format(cik10=normalize_cik(cik)))
    except SECNotFound:
        return None


def fetch_document(client: SECClient, filing: Filing) -> Document:
    url = filing.primary_url
    try:
        raw = client.get_text(url)
    except SECNotFound:
        url = filing.full_text_url
        raw = client.get_text(url)
    if url.endswith(".txt") and "<DOCUMENT>" in raw:
        # complete submission file: keep only the first document's text
        m = re.search(r"<TEXT>(.*?)</TEXT>", raw, re.S | re.I)
        if m:
            raw = m.group(1)
    return Document.from_raw(url, raw)


def list_filing_documents(client: SECClient, filing: Filing) -> list[dict]:
    data = client.get_json(filing.folder_url + "index.json")
    return data.get("directory", {}).get("item", [])
