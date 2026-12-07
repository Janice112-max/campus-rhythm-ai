# Campus Rhythm

A small Streamlit tool for campus task planning and canteen crowd estimates.

## Features

- Parse a Chinese task into a deadline, duration, priority, and focus blocks.
- Compare estimated canteen wait times and recommend a quieter dining window.
- Use a local parser without an API key.
- Optionally call an OpenAI-compatible Chat Completions API from the sidebar.
- Fall back to the local parser when the API fails.

## Run locally

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open `http://localhost:8501`.

## API configuration

In the sidebar:

1. Choose a provider.
2. Enter the API key, base URL, and model.
3. Test the connection.
4. Enable API task parsing.

The API key is stored only in the current Streamlit session. Do not commit secrets to this repository.

Environment variables are also supported:

```text
AI_API_KEY
AI_API_BASE
AI_MODEL
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

