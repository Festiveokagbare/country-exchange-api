# Country Currency & Exchange API

A RESTful API that fetches country data from external sources, stores it in a MySQL database, and provides CRUD operations with filtering, sorting, and summary image generation.

---

## 🌍 Features

- Fetches country data from [REST Countries API](https://restcountries.com/v2/all?fields=name,capital,region,population,flag,currencies)


- Fetches exchange rates from [Open Exchange Rates](https://open.er-api.com/v6/latest/USD)


- Computes `estimated_gdp` using population, exchange rate, and a random multiplier
- Stores cached data in MySQL
- CRUD operations:
  - `POST /countries/refresh` → Refresh country and exchange data
  - `GET /countries` → Retrieve all countries (supports filters and sorting)
  - `GET /countries/:name` → Retrieve country by name
  - `DELETE /countries/:name` → Delete a country record
  - `GET /status` → Show total countries and last refresh timestamp
  - `GET /countries/image` → Serve summary image (top 5 countries by GDP)

---

Development Stack
1. Python
2. Docker
3. ECS. ECR. RDS

## Installation & Setup

1. Clone the repository:
git clone https://github.com/[YOUR_USERNAME/country-exchange-api.git](https://github.com/Festiveokagbare/country-exchange-api.git)

cd country-exchange-api
Install dependencies:
# Example for Python
pip install -r requirements.txt
Create a .env file with your environment variables:


DB_HOST=your-rds-endpoint
DB_USER=your-db-username
DB_PASSWORD=your-db-password
DB_NAME=countries_db
PORT=8080
Run the API:


# Example for Python Flask
python app.py
🛠 API Usage
Refresh all countries
POST /countries/refresh
Fetches all countries and exchange rates

Updates the database
Generates cache/summary.png

Get all countries

GET /countries
Optional query parameters:

region → Filter by region

currency → Filter by currency code

sort=gdp_desc → Sort by estimated GDP descending

Get a country by name
GET /countries/:name


Delete a country
DELETE /countries/:name

Check API status
GET /status

Get summary image
GET /countries/image
⚡ Example Responses
GET /countries?region=Africa

json
[
  {
    "id": 1,
    "name": "Nigeria",
    "capital": "Abuja",
    "region": "Africa",
    "population": 206139589,
    "currency_code": "NGN",
    "exchange_rate": 1600.23,
    "estimated_gdp": 25767448125.2,
    "flag_url": "https://flagcdn.com/ng.svg",
    "last_refreshed_at": "2025-10-29T17:58:48.807818+00:00"
  }
]

POST /countries/refresh
{
  "last_refreshed_at": "2025-10-29T17:58:48.807818+00:00",
  "message": "Refresh successful",
  "total_countries": 250
}


🗄 Database Schema
CREATE TABLE countries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    capital VARCHAR(255),
    region VARCHAR(255),
    population BIGINT NOT NULL,
    currency_code VARCHAR(10) DEFAULT NULL,
    exchange_rate DECIMAL(18,6) DEFAULT NULL,
    estimated_gdp DECIMAL(25,2) DEFAULT NULL,
    flag_url VARCHAR(255),
    last_refreshed_at DATETIME DEFAULT NULL
);



✅ Submission
API Base URL: http://country-api-alb-629065242.us-east-1.elb.amazonaws.com

GitHub Repository: https://github.com/Festiveokagbare/country-exchange-api.git

Name: Festus Okagbare
Email: festiveokotieboh@gmil.com



📝 Notes
1. If a country has multiple currencies, only the first currency is used.

2. If a country has no currency or the exchange rate is not found, currency_code and exchange_rate are set to null.

3. The random multiplier for estimated_gdp is generated fresh on each refresh.

4. External API failures return 503 Service Unavailable.

