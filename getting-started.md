# Ultron - Getting Started

## Installation

### Backend (FastAPI)

```bash
# Clone the repository
git clone https://github.com/your-org/ultron.git
cd ultron

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install backend dependencies
pip install -r backend/requirements.txt

# Start the server
cd backend
python run_server.py
# or: uvicorn app:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend (Next.js + React + Tailwind)

```bash
# Install frontend dependencies
cd frontend
npm install

# Start development server
npm run dev
# App runs at http://localhost:3000
```

### Docker Deployment

```bash
docker compose up --build
```

### Windows PowerShell

```powershell
# Backend
cd \Projects\Ultron\backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
uild-server.py

# Frontend
cd \Projects\Ultron\frontend
npm install
npm run dev
```

## Verification

Test the backend:

```bash
curl -s http://127.0.0.1:8000/api/v1/health
```

Expected: `{"status":"healthy","service":"ultron-backend","version":"1.0.0"}`