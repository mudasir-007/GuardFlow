# Handy shortcuts. Run from the project root.
.PHONY: install demo backend react streamlit test

install:            ## one-time setup for all three apps
	cd backend && pip install -r requirements-dev.txt
	cd frontend-react && npm install
	cd frontend-streamlit && pip install -r requirements.txt

demo:               ## backend with NO api key (offline keyword agent)
	cd backend && DEMO_MODE=true uvicorn main:app --reload

backend:            ## backend with a real LLM (needs backend/.env)
	cd backend && uvicorn main:app --reload

react:               ## React UI on http://localhost:5173
	cd frontend-react && npm run dev

streamlit:          ## Streamlit UI on http://localhost:8501
	cd frontend-streamlit && streamlit run app.py

test:               ## all test suites
	cd backend && python -m pytest -q
	cd frontend-streamlit && python -m pytest -q tests
	cd frontend-react && npm test
