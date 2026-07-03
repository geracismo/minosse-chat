# MINOS CHAT
Minos serves as the ultimate judge of the damned in *Inferno*. Stationed at the entrance of the second circle of Hell, he listens to the confessions of incoming souls and decides their eternal fate. He communicates his sentence using his tail: he wraps it around himself, and the number of times the tail coils determines the circle of Hell to which the soul is condemned.

# DESCRIPTION
Minos chat is a conversational app that, given a topic, an angel and a demon compete against each other to convince the user about a personal or moral dilemma.
The entity that wins drags the user to hell or heaven.

# FEATURES
- Shared chat between all entities.
- Turn-free based conversation, the fastest entity writes immediately(with a subsequent messages threshold).
- Scoring system based on arguments validity and emotional impact on the user
- Oracle that operates as a judge of the chat to assign the level of affiliation of the user (0-hell, 100-heaven, 50-neutral)
- Adaptive persuasion on user feedback
- Strategic reasoning (prefer short messages over long ones)
- Entity evolving based on user feedback
- When the user start typing the entities stops to write until the user stops typing.

# TECH STACK
- BE:
  - Python (v3.14+)
  - FastAPI (v0.136.3+)
  - LangGraph (v1.2.4+)
  - LangChain Core & OpenAI (v1.4.0+ / v1.2.2+)
  - Pydantic (v2.13.4+)
  - PyYAML (v6.0.3+)
  - python-dotenv (v1.2.2+)
- FE: Streamlit (v1.30+)

# SETUP
1. Copy the example environment file inside the `api` folder:
   ```bash
   cp api/.env.example api/.env
   ```
2. Open `api/.env` and paste your `OPENAI_API_KEY`.
3. Install dependencies inside the virtual environment:
   ```bash
   .\venv\Scripts\python -m pip install -r api/requirements.txt -r web/requirements.txt
   ```

# RUNNING THE APPLICATION
To run the full application, open two separate terminals at the project root:

* **Terminal 1 (Backend API):**
  ```bash
  cd api
  ..\venv\Scripts\python -m uvicorn app.main:app --reload
  ```

* **Terminal 2 (Streamlit Frontend):**
  ```bash
  .\venv\Scripts\streamlit run web/app.py
  ```



