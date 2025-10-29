import os
import logging
from flask import Flask, request, jsonify, send_file
from db import engine, SessionLocal, Base
from models import Country
from tasks import refresh_cache, COUNTRIES_API, EXCHANGE_API
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError, OperationalError
from datetime import datetime, timezone
from image_utils import SUMMARY_PATH
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Ensure DB tables exist but do NOT crash app if DB is temporarily unreachable.
try:
    Base.metadata.create_all(bind=engine)
    logger.info("DB tables ensured.")
except Exception as e:
    # Log and continue. This avoids container exiting if DB isn't ready on startup.
    logger.exception("Could not create DB tables at startup (continuing). Error: %s", e)

def validation_error(detail_dict):
    return jsonify({"error": "Validation failed", "details": detail_dict}), 400

@app.route("/countries/refresh", methods=["POST"])
def refresh():
    try:
        result = refresh_cache()
        return jsonify({
            "message": "Refresh successful",
            "total_countries": result["total"],
            "last_refreshed_at": result["refreshed_at"]
        })
    except RuntimeError as e:
        return jsonify({"error": "External data source unavailable", "details": str(e)}), 503
    except Exception as e:
        logger.exception("Internal error in /countries/refresh")
        return jsonify({"error": "Internal server error", "details": str(e)}), 500

@app.route("/countries", methods=["GET"])
def list_countries():
    region = request.args.get("region")
    currency = request.args.get("currency")
    sort = request.args.get("sort")  # e.g., gdp_desc
    session = SessionLocal()
    try:
        q = select(Country)
        if region:
            q = q.where(Country.region == region)
        if currency:
            q = q.where(Country.currency_code == currency)

        countries = session.execute(q).scalars().all()
        if sort == "gdp_desc":
            countries = sorted(
                countries, key=lambda x: (x.estimated_gdp is not None, x.estimated_gdp), reverse=True
            )

        out = [{
            "id": c.id,
            "name": c.name,
            "capital": c.capital,
            "region": c.region,
            "population": c.population,
            "currency_code": c.currency_code,
            "exchange_rate": c.exchange_rate,
            "estimated_gdp": c.estimated_gdp,
            "flag_url": c.flag_url,
            "last_refreshed_at": c.last_refreshed_at.isoformat() if c.last_refreshed_at else None
        } for c in countries]
        return jsonify(out)
    except Exception as e:
        logger.exception("Error listing countries")
        return jsonify({"error": "Internal server error"}), 500
    finally:
        session.close()

@app.route("/countries/<string:name>", methods=["GET"])
def get_country(name):
    session = SessionLocal()
    try:
        stmt = select(Country).where(Country.name.ilike(name))
        c = session.execute(stmt).scalars().first()
        if not c:
            return jsonify({"error": "Country not found"}), 404
        return jsonify({
            "id": c.id,
            "name": c.name,
            "capital": c.capital,
            "region": c.region,
            "population": c.population,
            "currency_code": c.currency_code,
            "exchange_rate": c.exchange_rate,
            "estimated_gdp": c.estimated_gdp,
            "flag_url": c.flag_url,
            "last_refreshed_at": c.last_refreshed_at.isoformat() if c.last_refreshed_at else None
        })
    finally:
        session.close()

@app.route("/countries/<string:name>", methods=["DELETE"])
def delete_country(name):
    session = SessionLocal()
    try:
        stmt = select(Country).where(Country.name.ilike(name))
        c = session.execute(stmt).scalars().first()
        if not c:
            return jsonify({"error": "Country not found"}), 404
        session.delete(c)
        session.commit()
        return jsonify({"message": "Country deleted"})
    finally:
        session.close()

# This is the endpoint requested by the task — keep it.
@app.route("/status", methods=["GET"])
def status():
    session = SessionLocal()
    try:
        total = session.query(func.count(Country.id)).scalar()
        last = session.query(func.max(Country.last_refreshed_at)).scalar()
        return jsonify({
            "total_countries": int(total or 0),
            "last_refreshed_at": last.isoformat() if last else None
        })
    except Exception as e:
        logger.exception("Error in /status")
        return jsonify({"error": "Internal server error"}), 500
    finally:
        session.close()

# Lightweight health endpoint for load-balancer health checks
@app.route("/health", methods=["GET"])
def health():
    # No DB calls here — return 200 quickly so ALB marks the target healthy.
    return jsonify({"status": "ok"}), 200

@app.route("/countries/image", methods=["GET"])
def get_image():
    if os.path.exists(SUMMARY_PATH):
        return send_file(SUMMARY_PATH, mimetype="image/png")
    return jsonify({"error": "Summary image not found"}), 404

@app.route("/countries", methods=["POST"])
def create_country():
    data = request.json or {}
    name = data.get("name")
    population = data.get("population")
    currency_code = data.get("currency_code")

    detail = {}
    if not name:
        detail["name"] = "is required"
    if population is None:
        detail["population"] = "is required"
    if not currency_code:
        detail["currency_code"] = "is required"
    if detail:
        return validation_error(detail)

    session = SessionLocal()
    try:
        new = Country(
            name=name,
            capital=data.get("capital"),
            region=data.get("region"),
            population=int(population),
            currency_code=currency_code,
            exchange_rate=data.get("exchange_rate"),
            estimated_gdp=data.get("estimated_gdp"),
            flag_url=data.get("flag_url"),
            last_refreshed_at=datetime.now(timezone.utc)
        )
        session.add(new)
        session.commit()
        return jsonify({"message": "Country created", "id": new.id}), 201
    except IntegrityError:
        session.rollback()
        return jsonify({"error": "Validation failed", "details": {"name": "already exists"}}), 400
    finally:
        session.close()

# Cloud Run / Fargate / ECS-compatible startup
if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))  # platforms inject PORT; fallback to 8080
    app.run(host="0.0.0.0", port=port, debug=False)


