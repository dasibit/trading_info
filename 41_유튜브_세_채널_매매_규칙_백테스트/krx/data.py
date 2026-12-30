"""자료 내려받기 → 수정주가 패널 만들기

자료: FinanceData/marcap (한국거래소 전 종목 일별 시세, 나중에 상장폐지된 종목도 그대로 남아 있음)
수정주가: 거래소가 매일 정하는 기준가(= 종가 - 전일대비)로 하루 수익률을 만들어 이어 붙인다.
          액면분할·무상증자·유상증자 권리락이 자동으로 반영되고, 현금배당은 포함되지 않는다.
"""
from __future__ import annotations

import gc
import shutil
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

URL = "https://raw.githubusercontent.com/FinanceData/marcap/master/data/marcap-{year}.parquet"
MARKETS = ["KOSPI", "KOSDAQ", "KOSDAQ GLOBAL"]
FIELDS = ["Close", "Changes", "ChangesRatio", "Open", "High", "Low", "Volume", "Amount", "Marcap"]


class DataError(RuntimeError):
    """자료가 없거나 깨졌을 때"""


def _is_parquet(path: Path) -> bool:
    """앞뒤 4바이트로 내려받기가 끝까지 됐는지 확인"""
    if not path.exists() or path.stat().st_size < 1_000_000:
        return False
    with path.open("rb") as f:
        head = f.read(4)
        f.seek(-4, 2)
        return head == b"PAR1" and f.read(4) == b"PAR1"


def download(data_dir: Path, first: int = 2014, last: int | None = None, refresh: bool = True, retries: int = 4) -> list[Path]:
    """연도별 parquet을 받는다. 올해 파일은 매일 바뀌므로 refresh=True면 다시 받는다."""
    data_dir.mkdir(parents=True, exist_ok=True)
    this_year = date.today().year
    last = last or this_year
    done = []
    for year in range(first, last + 1):
        dst = data_dir / f"marcap-{year}.parquet"
        if _is_parquet(dst) and not (refresh and year == this_year):
            done.append(dst)
            continue
        tmp = dst.with_suffix(".part")
        for k in range(retries):
            try:
                with urllib.request.urlopen(URL.format(year=year), timeout=120) as r, tmp.open("wb") as f:
                    shutil.copyfileobj(r, f, 1 << 20)
                if not _is_parquet(tmp):
                    raise DataError("파일이 끝까지 받아지지 않았습니다")
                tmp.replace(dst)
                print(f"  받음 {dst.name} ({dst.stat().st_size / 1e6:.0f}MB)")
                done.append(dst)
                break
            except urllib.error.HTTPError as e:
                tmp.unlink(missing_ok=True)
                if e.code == 404 and year == this_year:      # 새해 첫 거래일 전에는 파일이 없을 수 있음
                    print(f"  {year}년 파일은 아직 없습니다. 건너뜁니다.")
                    break
                if k == retries - 1:
                    raise DataError(f"{year}년 자료를 받지 못했습니다 (HTTP {e.code})") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError, DataError) as e:
                tmp.unlink(missing_ok=True)
                if k == retries - 1:
                    raise DataError(f"{year}년 자료를 받지 못했습니다: {e}") from e
            time.sleep(2 ** (k + 1))
    if not done:
        raise DataError("받은 파일이 없습니다")
    return done


def _read(path: Path, cols: list[str], end: np.datetime64 | None) -> pd.DataFrame:
    """코스피·코스닥에서 우선주(코드 끝자리가 0이 아님)와 스팩을 뺀다. 리츠는 남는다."""
    d = pd.read_parquet(path, columns=cols + ["Code", "Name", "Market", "Date"])
    d = d[d["Market"].isin(MARKETS)]
    code = d["Code"].astype(str)
    d = d[(code.str.len() == 6) & (code.str[-1] == "0") & ~d["Name"].fillna("").str.contains("스팩|기업인수목적")]
    if end is not None:
        d = d[d["Date"].values.astype("datetime64[D]") <= end]
    return d.drop_duplicates(["Date", "Code"])


def build(data_dir: Path, panel_dir: Path, first: int = 2014, end: str | None = None) -> None:
    """날짜×종목 행렬(npy)을 만든다. 메모리를 아끼려고 한 해씩 채운다."""
    files = sorted(f for f in data_dir.glob("marcap-*.parquet") if int(f.stem[-4:]) >= first)
    if not files:
        raise DataError(f"{data_dir}에 marcap-YYYY.parquet이 없습니다. 먼저 download를 실행하세요.")
    stop = np.datetime64(end) if end else None

    days: set = set()
    names: dict[str, str] = {}
    for f in files:
        d = _read(f, [], stop)
        days |= set(d["Date"].unique())
        x = d.sort_values("Date").drop_duplicates("Code", keep="last")
        names.update(zip(x["Code"], x["Name"].astype(str)))
        del d, x
        gc.collect()
    dates = np.array(sorted(days), dtype="datetime64[D]")
    codes = np.array(sorted(names))
    di = {x: i for i, x in enumerate(dates)}
    ci = {x: i for i, x in enumerate(codes)}
    T, N = len(dates), len(codes)
    if T < 300:
        raise DataError(f"거래일이 {T}일뿐입니다. 적어도 2년 치가 필요합니다.")
    print(f"  {dates[0]} ~ {dates[-1]}, 거래일 {T:,}일, 종목 {N:,}개")

    P = {k: np.full((T, N), np.nan, "float64" if k in ("Close", "Changes") else "float32") for k in FIELDS}
    mk = np.zeros((T, N), "int8")
    for f in files:
        d = _read(f, FIELDS, stop)
        r = np.array([di[x] for x in d["Date"].values.astype("datetime64[D]")])
        c = np.array([ci[x] for x in d["Code"].values])
        for k in FIELDS:
            P[k][r, c] = d[k].values.astype(P[k].dtype)
        mk[r, c] = np.where(d["Market"].values == "KOSPI", 1, 2)
        del d
        gc.collect()

    close = P["Close"]
    has = np.isfinite(close)
    base = close - P["Changes"]                                   # 거래소 기준가
    with np.errstate(all="ignore"):
        ret = np.where((base > 0) & np.isfinite(base), close / base - 1, np.nan)
        gap = np.abs(ret - P["ChangesRatio"] / 100)
    bad = int((gap[has & np.isfinite(gap)] > 0.002).sum())
    if bad > has.sum() * 0.001:
        raise DataError(f"전일대비와 등락률이 맞지 않는 행이 {bad:,}개입니다. 자료 형식이 바뀌었는지 확인하세요.")

    first_i = has.argmax(0)
    last_i = T - 1 - has[::-1].argmax(0)
    col = np.arange(N)
    ret[first_i, col] = 0
    cum = np.cumprod(np.where(np.isfinite(ret), 1 + ret, 1.0), axis=0)
    cum[~has] = np.nan
    adj = cum * (close[last_i, col] / cum[last_i, col])           # 마지막 날 종가에 맞춘 수정주가
    factor = adj / close
    halt = has & ((np.nan_to_num(P["Volume"]) <= 0) | (np.nan_to_num(P["Open"]) <= 0))   # 거래정지

    tmp = panel_dir.with_name(panel_dir.name + "_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for key, name in (("O", "Open"), ("H", "High"), ("L", "Low")):
        np.save(tmp / f"{key}.npy", np.where(halt, adj, P[name] * factor).astype("float32"))
    np.save(tmp / "C.npy", adj.astype("float32"))
    np.save(tmp / "rawC.npy", close.astype("float32"))
    np.save(tmp / "V.npy", np.where(has, np.nan_to_num(P["Volume"]) / factor, np.nan).astype("float32"))
    np.save(tmp / "A.npy", P["Amount"])
    np.save(tmp / "M.npy", P["Marcap"])
    np.save(tmp / "mk.npy", mk)
    np.save(tmp / "trad.npy", has & ~halt)
    np.save(tmp / "ret.npy", ret.astype("float32"))
    np.savez(tmp / "meta.npz", dates=dates, codes=codes, names=np.array([names[c] for c in codes]), last=last_i)
    shutil.rmtree(panel_dir, ignore_errors=True)
    tmp.rename(panel_dir)
    print(f"  패널 저장: {panel_dir} (중간에 사라진 종목 {(last_i < T - 1).sum():,}개 포함)")
