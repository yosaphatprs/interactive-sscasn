"""Load the formation JSON and the BKN applicant figures into DataFrames."""

import json

import pandas as pd

from .config import BKN_DATA, BKN_NAME_FIXES


def load_data(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data["data"])


def load_bkn():
    bkn = pd.DataFrame(BKN_DATA, columns=["instansi", "applicants", "submitted"])
    bkn["instansi"] = bkn["instansi"].replace(BKN_NAME_FIXES)
    return bkn
