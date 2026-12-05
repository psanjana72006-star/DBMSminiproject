# ExamSeat Allocation Management

Flask administration app for students, exams, rooms, registrations, seat allocation, and printable reports. It connects to the existing PostgreSQL tables; it does not create, drop, or seed database tables.

## Run locally (Windows / VS Code)

1. Open a terminal in this project folder and put your Neon connection string in `.env` as the value of `DATABASE_URL`. Use the connection string from Neon; do not commit `.env`.
2. Set `SECRET_KEY` in `.env` to a long random value. Python can generate one with:

   ```powershell
   .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

3. If you have not used this virtual environment before, install dependencies:

   ```powershell
   .\venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. Create an administrator in the existing `admin` table. The command checks for an existing username and prompts for your password without displaying it (minimum 12 characters). Only a Werkzeug password hash is stored:

   ```powershell
   .\venv\Scripts\flask.exe --app app:create_app create-admin
   ```

5. Start the app in a terminal:

   ```powershell
   .\venv\Scripts\python.exe app.py
   ```

6. In a second terminal, test the Neon connection, then open `http://127.0.0.1:5000`:

   ```powershell
   Invoke-RestMethod http://127.0.0.1:5000/health
   ```

The database columns used are the names in the supplied schema. Primary-key columns are omitted from inserts and must have database-generated defaults. Student registrations are restricted to exams in the same semester. The local development server is not intended for public deployment.
