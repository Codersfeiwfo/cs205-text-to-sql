"""Аудит справедливости цены: сравнение запрашиваемой цены с аналогами из базы."""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sqlalchemy import text

MIN_COMPS = 15            # меньше аналогов - расширяем критерии
PPM2_RANGE = (200, 10000)  # отсекаем явные ошибки в данных

# Критерии от самых точных к самым широким
LEVEL_KEYS = [
    ["district", "rooms", "condition", "house_type"],
    ["district", "rooms", "condition"],
    ["district", "rooms"],
    ["rooms", "condition"],
    ["rooms"],
]
NAMES = {"district": "район", "rooms": "комнаты", "condition": "ремонт", "house_type": "материал дома"}


def effective_levels(params_all):
    """Критерии, которые реально применяются (без «не важно»), без повторов."""
    seen, out = [], []
    for keys in LEVEL_KEYS:
        eff = [k for k in keys if params_all[k] is not None]
        if eff and eff not in seen:
            seen.append(eff)
            label = ", ".join(NAMES[k] for k in eff) + ("" if "district" in eff else " (весь Бишкек)")
            out.append((label, eff))
    return out


SQL = """
SELECT l.listing_code, loc.district, loc.address, loc.latitude, loc.longitude,
       l.rooms, l.area, l.floor, l.total_floors, l.price_usd,
       l.condition_state, l.house_type,
       ROUND(l.price_usd / l.area) AS price_per_m2
FROM listings l
JOIN locations loc ON loc.location_id = l.location_id
WHERE loc.address LIKE 'Бишкек%'
  AND l.area > 0
  AND l.price_usd / l.area BETWEEN :lo AND :hi
  AND (:district IS NULL OR loc.district = :district)
  AND (:rooms IS NULL OR l.rooms = :rooms)
  AND (:condition IS NULL OR l.condition_state = :condition)
  AND (:house_type IS NULL OR l.house_type = :house_type)
"""


@dataclass
class AuditResult:
    asking_usd: float
    area: float
    asking_per_m2: float
    level: str
    n_comps: int
    median_per_m2: float
    p25_per_m2: float
    p75_per_m2: float
    p90_per_m2: float
    fair_usd: float
    fair_low_usd: float
    fair_high_usd: float
    deviation_pct: float      # + дороже медианы, - дешевле
    percentile: float         # доля аналогов дешевле объекта, %
    verdict: str
    tone: str                 # good / ok / warn / bad
    comps: pd.DataFrame = field(repr=False, default=None)
    notes: list = field(default_factory=list)


def verdict_for(asking_m2, p25, p75, p90):
    if asking_m2 < p25:
        return "Ниже рынка", "good"
    if asking_m2 <= p75:
        return "В пределах рынка", "ok"
    if asking_m2 <= p90:
        return "Выше рынка", "warn"
    return "Сильно завышена", "bad"


def audit_price(engine, *, district, rooms, area, condition, house_type, asking_usd) -> AuditResult:
    """Ищет аналоги, расширяя критерии, пока не наберётся MIN_COMPS объявлений."""
    if area <= 0 or asking_usd <= 0:
        raise ValueError("Площадь и цена должны быть больше нуля")
    params_all = {"district": district, "rooms": rooms, "condition": condition, "house_type": house_type}

    comps, level, level_idx = None, None, 0
    for level_idx, (level, keys) in enumerate(effective_levels(params_all)):
        params = {k: (params_all[k] if k in keys else None) for k in params_all}
        with engine.connect() as conn:
            df = pd.read_sql(text(SQL), conn, params={**params, "lo": PPM2_RANGE[0], "hi": PPM2_RANGE[1]})
        if len(df) >= MIN_COMPS:
            comps = df
            break
    if comps is None:  # даже самый широкий критерий не дал достаточно данных
        comps = df
    if len(comps) < 5:
        raise ValueError("Слишком мало похожих объявлений для оценки. Попробуйте другие параметры.")

    ppm2 = comps["price_per_m2"].astype(float)
    p25, med, p75, p90 = (float(np.percentile(ppm2, q)) for q in (25, 50, 75, 90))
    asking_m2 = asking_usd / area
    verdict, tone = verdict_for(asking_m2, p25, p75, p90)

    notes = []
    if level_idx > 0:
        notes.append(f"Точных аналогов мало, сравнение по критериям: {level}.")
    if len(comps) < MIN_COMPS:
        notes.append(f"Выборка маленькая ({len(comps)}), оценка приблизительная.")
    if asking_m2 < float(np.percentile(ppm2, 5)):
        notes.append("Цена в нижних 5% рынка: проверьте, нет ли подвоха (долевое участие, недострой, ошибка в объявлении).")
    if area < 20 or area > 300:
        notes.append("Необычная площадь, сравнение с типичными квартирами менее надёжно.")

    return AuditResult(
        asking_usd=asking_usd, area=area, asking_per_m2=asking_m2, level=level, n_comps=len(comps),
        median_per_m2=med, p25_per_m2=p25, p75_per_m2=p75, p90_per_m2=p90,
        fair_usd=med * area, fair_low_usd=p25 * area, fair_high_usd=p75 * area,
        deviation_pct=100 * (asking_m2 / med - 1),
        percentile=100 * float((ppm2 < asking_m2).mean()),
        verdict=verdict, tone=tone, comps=comps, notes=notes,
    )
