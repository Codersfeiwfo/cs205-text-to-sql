"""ETL: CSV с объявлениями house.kg -> очистка -> MySQL (схема из schema.sql).

Запуск:  python etl.py                      (берёт bishkek_apartments.csv рядом со скриптом)
         python etl.py "C:\\путь\\к\\файлу.csv"  (или укажите свой путь)
"""
import os
import re
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# CSV по умолчанию лежит рядом с etl.py (в корне проекта)
DEFAULT_CSV = Path(__file__).resolve().parent / "bishkek_apartments.csv"

# Любая цепочка из 9+ цифр с разделителями: телефоны пишут в самых разных форматах
PHONE_RE = re.compile(r"\+?\d(?:[ \t\-()./]*\d){8,}")


def clean_str(s: pd.Series) -> pd.Series:
    """Убирает лишние пробелы; пустые строки превращает в NULL."""
    return s.astype("string").str.replace(r"\s+", " ", regex=True).str.strip().replace("", pd.NA)


def to_int(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").round().astype("Int64")


def explode_list(df: pd.DataFrame, column: str, new_name: str) -> pd.DataFrame:
    """'домофон, кодовый замок' -> по строке на каждое значение (1NF)."""
    out = df[["listing_id", column]].dropna()
    out = out.assign(**{new_name: out[column].astype(str).str.lower().str.split(",")}).explode(new_name)
    out[new_name] = clean_str(out[new_name])
    return out[["listing_id", new_name]].dropna().drop_duplicates()


def transform(df: pd.DataFrame) -> dict:
    df = df.copy()
    print(f"Исходных строк: {len(df)}")

    # Один и тот же listing_id встречается с хвостом '?cadastre-details-block' -> это дубли
    df["listing_code"] = df["listing_id"].astype(str).str.split("?").str[0].str.strip()
    df["filled"] = df.notna().sum(axis=1)
    df = df.sort_values("filled", ascending=False).drop_duplicates("listing_code").sort_values("id")
    print(f"После удаления дублей объявлений: {len(df)}")

    # Посуточная/почасовая аренда и явный мусор в цене
    if "raw_период_аренды" in df.columns:
        df = df[df["raw_период_аренды"].isna()]
    df = df[df["price_usd"] >= 5000]
    print(f"После удаления аренды и цен < $5000: {len(df)}")

    df = df.drop(columns=["listing_id"]).rename(columns={"id": "listing_id", "condition": "condition_state"})
    df.loc[~df["area"].between(10, 1000), "area"] = None
    df.loc[~df["year_built"].between(1900, 2032), "year_built"] = None
    df.loc[~df["ceiling_height"].between(2, 7), "ceiling_height"] = None

    for col in ["address", "district", "house_type", "building_series", "condition_state",
                "heating", "offer_type", "mortgage", "installment"]:
        df[col] = clean_str(df[col])

    # --- locations: одна строка на адрес ---
    locations = (
        df.dropna(subset=["address"])
        .groupby("address", as_index=False)
        .agg(district=("district", "first"), latitude=("latitude", "median"), longitude=("longitude", "median"))
    )
    locations.insert(0, "location_id", range(1, len(locations) + 1))
    df = df.merge(locations[["address", "location_id"]], on="address", how="left")

    # --- residential_complexes ---
    df["complex_id"] = to_int(df["residential_complex_id"])
    for col in ["residential_complex_name", "jk_class", "jk_status"]:
        df[col] = clean_str(df[col])
    complexes = (
        df.dropna(subset=["complex_id"])
        .groupby("complex_id", as_index=False)
        .agg(name=("residential_complex_name", "first"),
             complex_class=("jk_class", "first"),
             build_status=("jk_status", "first"))
    )

    # --- listings ---
    for col in ["rooms", "floor", "total_floors", "year_built", "price_usd", "photo_count", "location_id"]:
        df[col] = to_int(df[col])
    df["parsed_at"] = pd.to_datetime(df["parsed_at"], errors="coerce")
    listings = df[["listing_id", "listing_code", "location_id", "complex_id", "rooms", "area", "floor",
                   "total_floors", "price_usd", "house_type", "year_built", "building_series",
                   "ceiling_height", "condition_state", "heating", "offer_type", "mortgage",
                   "installment", "photo_count", "parsed_at"]]

    # --- описания без телефонов ---
    descriptions = df[["listing_id", "description"]].dropna().copy()
    descriptions["description"] = descriptions["description"].astype(str).str.replace(
        PHONE_RE, "[телефон скрыт]", regex=True)

    # Порядок важен: сначала родительские таблицы
    return {
        "locations": locations,
        "residential_complexes": complexes,
        "listings": listings,
        "listing_descriptions": descriptions,
        "listing_amenities": explode_list(df, "amenities", "amenity"),
        "listing_security": explode_list(df, "security", "security_feature"),
        "listing_documents": explode_list(df, "documents", "document_type"),
    }


def load(tables: dict, engine) -> None:
    """Полная перезагрузка в одной транзакции."""
    with engine.begin() as conn:
        for name in reversed(list(tables)):
            conn.execute(text(f"DELETE FROM {name}"))
        for name, frame in tables.items():
            frame.to_sql(name, conn, if_exists="append", index=False, chunksize=1000)
    with engine.connect() as conn:
        print("\nСтрок в таблицах:")
        for name in tables:
            n = conn.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar()
            print(f"  {name:24s}{n:>7}  {'OK' if n >= 1000 else '< 1000'}")


def main() -> None:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    if not csv_path.exists():
        sys.exit(f'Не найден файл {csv_path}\nПоложите bishkek_apartments.csv в корень проекта '
                 'или запустите: python etl.py "путь\\к\\файлу.csv"')
    load_dotenv()
    url = URL.create(
        "mysql+pymysql",
        username=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        database="cs205_realestate",
        query={"charset": "utf8mb4"},
    )
    raw = pd.read_csv(csv_path, low_memory=False)
    load(transform(raw), create_engine(url))


if __name__ == "__main__":
    main()