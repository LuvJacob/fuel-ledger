# Airport Fuel Daily Reporting

Streamlit app for daily fuel balances, costs, revenue, ullage, rolling averages, and month-to-date variance. All metrics are computed in Python (pandas / numpy); Excel export uses **openpyxl** only as a file format.

## Run locally

1. **Python 3.10+** recommended.

2. Create a virtual environment (optional but recommended):

   ```text
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Install dependencies (must run **inside** the `Fuel_App_Cursor_v1` folder so `requirements.txt` is found):

   ```text
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

   On Windows, if `python` is not on your PATH, use the **Python Launcher**:

   ```text
   py -3 -m pip install -r requirements.txt
   ```

   Or double‑click / run `install_dependencies.ps1` in this folder (uses `py -3`).

4. From this project folder (`Fuel_App_Cursor_v1`), start the app:

   ```text
   python -m streamlit run app.py
   ```

   (Or: `py -3 -m streamlit run app.py`, or `streamlit run app.py` if `streamlit` is on your PATH.)

   Do **not** run `python app.py` — Streamlit needs its own process so session state and the browser UI work. If you use `python app.py`, you will see “missing ScriptRunContext” warnings and the app will not behave correctly.

5. Open the URL shown in the terminal (usually `http://localhost:8501`).

Exported Excel files are written under the `exports/` directory.

## If `pip install` fails

- **`pip` is not recognized** — On Windows, `pip.exe` may be missing from PATH even when Python works. Prefer **`python -m pip`** or **`py -3 -m pip`** instead of typing `pip` alone.
- **“Could not open requirements file”** — You are not in the project directory. `cd` to the folder that contains `requirements.txt`, then run the install command again.
- **Wrong flag** — The file list needs **`-r`**: `pip install -r requirements.txt` (not `pip install requirements.txt`).
- **Different Python** — Use `python -m pip` (or `py -3 -m pip`) so packages install for the same interpreter you use to run Streamlit.
- **No network / SSL** — Check VPN or firewall; try `python -m pip install --upgrade pip` first, then retry.
