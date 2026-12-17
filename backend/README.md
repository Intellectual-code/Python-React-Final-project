cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate

pip install -r requirements.txt
uvicorn main:app --reload