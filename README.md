# FaultLens – API Reliability & Incident Management Platform

FaultLens is a Python-based API monitoring and incident management platform that continuously checks API availability, tracks response times, stores monitoring history, and detects API failures.

## 🚀 Features

- **API Monitoring:** Monitor REST API endpoints and check their availability.
- **Response Time Tracking:** Measure API response time in milliseconds.
- **Incident Detection:** Automatically create incidents when an API goes DOWN.
- **Incident Resolution:** Track incidents and mark them RESOLVED when the API recovers.
- **Monitoring History:** Store and retrieve previous monitoring results.
- **Dashboard:** View API health, monitoring statistics, incidents, and history.
- **User Authentication:** User registration and login using JWT authentication.
- **Password Security:** Secure password hashing using Argon2.
- **Automatic Monitoring:** Schedule periodic API checks using APScheduler.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| FastAPI | REST API development |
| SQLite | Database |
| SQLAlchemy | ORM and database operations |
| APScheduler | Automatic monitoring |
| HTTPX | HTTP requests |
| JWT | Authentication |
| Argon2 | Password hashing |
| HTML, CSS, JavaScript | Dashboard frontend |

## ⚙️ Project Architecture

1. User adds an API URL.
2. FaultLens sends an HTTP request to the target API.
3. It checks the HTTP status and calculates response time.
4. Monitoring results are saved in the SQLite database.
5. If an API fails, an incident is created.
6. When the API recovers, the incident can be marked as resolved.
7. Dashboard displays monitoring statistics and incident information.

## 📂 Project Structure

```text
FaultLens/
│
├── main.py
├── database.py
├── models.py
├── faultlens.db
│
├── templates/
│   └── dashboard.html
│
├── static/
│   ├── style.css
│   └── script.js
│
├── .gitignore
└── README.md
```

## ▶️ How to Run

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd FaultLens
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate virtual environment

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install fastapi uvicorn sqlalchemy apscheduler httpx pwdlib PyJWT
```

### 5. Run the application

```bash
python -m uvicorn main:app
```

### 6. Open the application

- Dashboard: http://127.0.0.1:8000/
- Swagger API Documentation: http://127.0.0.1:8000/docs

## 🔗 Important API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Check application health |
| POST | `/register` | Register a user |
| POST | `/login` | User login |
| GET | `/me` | Get authenticated user details |
| POST | `/monitor` | Monitor an API |
| GET | `/targets` | Get API targets |
| POST | `/targets` | Add an API target |
| GET | `/history` | Get monitoring history |
| GET | `/incidents` | Get incidents |
| GET | `/stats` | Get monitoring statistics |

## 🧪 Testing

The following features have been tested through Swagger UI:

- Application health check
- Successful API monitoring
- Failed API detection
- Monitoring history retrieval
- Incident creation and status tracking
- Monitoring statistics
- User login
- JWT-protected user profile endpoint

## 🔮 Future Enhancements

- Email and SMS incident notifications
- Advanced analytics and monitoring charts
- Role-based access control
- Cloud deployment
- Improved security and monitoring controls

## 👩‍💻 Developer

**Nidhika Saktawat**

B.Tech – Computer Science Engineering

**Project:** FaultLens – API Reliability & Incident Management Platform