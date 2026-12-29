"""Download UCI Online Retail II and stream it into SQLite.

python -m scripts.load
"""

import sqlite3
import zipfile
from urllib.request import urlretrieve

from openpyxl import load_workbook

from stockrisk import ROOT

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "sales.db"


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    book_path = RAW / "online_retail_II.xlsx"
    if not book_path.exists():
        archive, _ = urlretrieve(URL, RAW / "retail.zip")
        zipfile.ZipFile(archive).extractall(RAW)
    DB.unlink(missing_ok=True)
    db = sqlite3.connect(DB)
    db.execute(
        "create table lines "
        "(invoice text, sku text, name text, qty integer, day text, price real, customer text)"
    )
    book = load_workbook(book_path, read_only=True)
    for sheet in book:
        rows = sheet.iter_rows(min_row=2, values_only=True)
        db.executemany(
            "insert into lines values (?, ?, ?, ?, ?, ?, ?)",
            (
                (str(inv), str(sku).upper(), name, qty, str(when)[:10], price, str(customer))
                for inv, sku, name, qty, when, price, customer, _country in rows
                # Both sheets cover early December 2010, so take that stretch from the later one only.
                if not (sheet.title.startswith("Year 2009") and str(when)[:10] >= "2010-12-01")
            ),
        )
        db.commit()
        print(sheet.title, "loaded", flush=True)
    print(db.execute("select count(*), min(day), max(day) from lines").fetchone())


if __name__ == "__main__":
    main()
