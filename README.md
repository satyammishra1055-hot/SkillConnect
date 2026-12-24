# SkillConnect – Student Skill & Team Finder

A beginner-friendly Flask project where college students can create profiles, list skills, discover peers, create project teams and request to join teams.

## Requirements
- Python 3.9+
- pip

## Run on Windows
1. Extract the ZIP file.
2. Open the extracted `skillconnect` folder in VS Code.
3. Open the terminal in that folder.
4. Create and activate a virtual environment (recommended):

   ```bash
   py -m venv venv
   venv\Scripts\activate
   ```

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Start the website:

   ```bash
   python app.py
   ```

7. Open `http://127.0.0.1:5000` in your browser.

The SQLite database (`skillconnect.db`) is created automatically the first time the app starts.

## First test
- Register two student accounts using different email addresses.
- Complete both profiles and add skills (comma-separated, e.g. Python, HTML, UI Design).
- Log in as one student and create a team.
- Log in as the other student and request to join.
- Log back in as the team leader and accept/reject the request from the dashboard.

## Important before real deployment
- Change `app.secret_key` to a long random secret stored in an environment variable.
- Turn off Flask debug mode.
- Add CSRF protection, email verification, rate limiting and stronger input validation.
- Use HTTPS and a production WSGI server.
- This starter version uses SQLite for easy local setup. It can be migrated to MySQL for your college requirements.

## Current scope
Includes registration/login, profile editing, student search, team creation, join requests, request approval/rejection, and team details. It does not yet include chat, file uploads, password reset, or admin moderation.
