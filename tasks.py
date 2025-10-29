import os
import requests
from db import SessionLocal, engine
from models import Country
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timezone
import random
from image_utils import create_summary_image, SUMMARY_PATH
from sqlalchemy import select, update
from dotenv import load_dotenv

load_dotenv()

COUNTRIES_API = os.getenv("EXTERNAL_COUNTRIES_API")
EXCHANGE_API = os.getenv("EXTERNAL_EXCHANGE_API")
RMIN = int(os.getenv("RANDOM_MIN", 1000))
RMAX = int(os.getenv("RANDOM_MAX", 2000))

def fetch_countries():
    resp = requests.get(COUNTRIES_API, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError("Countries API failed")
    return resp.json()

def fetch_exchange_rates():
    resp = requests.get(EXCHANGE_API, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError("Exchange API failed")
    data = resp.json()
    # expected format: { "result": "success", "rates": { "NGN": 1600.23, ... } }
    rates = data.get("rates", {})
    return rates

def refresh_cache():
    # fetch both APIs first (if either fails, do not modify DB)
    try:
        countries = fetch_countries()
    except Exception as e:
        raise RuntimeError("Could not fetch data from Countries API") from e

    try:
        rates = fetch_exchange_rates()
    except Exception as e:
        raise RuntimeError("Could not fetch data from Exchange API") from e

    session = SessionLocal()
    try:
        for c in countries:
            name = c.get("name")
            capital = c.get("capital")
            region = c.get("region")
            population = c.get("population", 0) or 0
            flag = c.get("flag")
            currencies = c.get("currencies") or []

            currency_code = None
            exchange_rate = None
            estimated_gdp = None

            if len(currencies) > 0:
                # first currency object: may be {code: "NGN", name: "...", symbol: "₦"}
                first = currencies[0]
                currency_code = first.get("code")
                if currency_code and currency_code in rates:
                    exchange_rate = float(rates[currency_code])
                    # avoid divide-by-zero
                    if exchange_rate == 0:
                        estimated_gdp = None
                    else:
                        multiplier = random.uniform(RMIN, RMAX)
                        estimated_gdp = (population * multiplier) / exchange_rate
                else:
                    # currency code missing in rates
                    exchange_rate = None
                    estimated_gdp = None
            else:
                # no currencies listed
                currency_code = None
                exchange_rate = None
                estimated_gdp = 0.0

            # case-insensitive match by name
            stmt = select(Country).where(Country.name.ilike(name))
            result = session.execute(stmt).scalars().first()
            now = datetime.now(timezone.utc)
            if result:
                # update
                result.capital = capital
                result.region = region
                result.population = population
                result.currency_code = currency_code
                result.exchange_rate = exchange_rate
                result.estimated_gdp = estimated_gdp
                result.flag_url = flag
                result.last_refreshed_at = now
            else:
                # insert
                newc = Country(
                    name=name,
                    capital=capital,
                    region=region,
                    population=population,
                    currency_code=currency_code,
                    exchange_rate=exchange_rate,
                    estimated_gdp=estimated_gdp,
                    flag_url=flag,
                    last_refreshed_at=now
                )
                session.add(newc)

        session.commit()

        # prepare image: total and top 5 by estimated_gdp (desc), ignoring nulls
        stmt2 = select(Country)
        all_countries = session.execute(stmt2).scalars().all()
        total = len(all_countries)
        # top 5 by estimated_gdp, ignoring None
        top = sorted(
            [ { "name": x.name, "estimated_gdp": x.estimated_gdp } for x in all_countries if x.estimated_gdp ],
            key=lambda x: x["estimated_gdp"], reverse=True
        )[:5]
        refreshed_at_iso = datetime.now(timezone.utc).isoformat()
        create_summary_image(total, top, refreshed_at_iso)

        return { "total": total, "refreshed_at": refreshed_at_iso }

    except SQLAlchemyError as e:
        session.rollback()
        raise
    finally:
        session.close()
