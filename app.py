"""A tiny CLI that stores the LLM Fundamentals topics in a SQLite database.

Usage:
    python app.py init
    python app.py list
"""

import json
import os
import sqlite3
import sys
import urllib.request

DB_NAME = "topics.db"
DATA_FILE = "data.json"

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "granite4.1:3b")


def connect():
    """Open the database and make sure the topics table exists."""
    conn = sqlite3.connect(DB_NAME)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS topics ("
        "id INTEGER PRIMARY KEY, "
        "title TEXT, "
        "summary TEXT)"
    )
    return conn


def ask_ollama(prompt):
    """Send a prompt to the local ollama server and return the reply."""
    body = json.dumps(
        {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False}
    ).encode()
    req = urllib.request.Request(
        OLLAMA_HOST + "/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.load(resp)
    return payload["response"].strip()


def summarize(title, fallback):
    """Get the summary for a topic, asking ollama when it is reachable."""
    prompt = "Explain in one short sentence, in simple terms, what the following topic is about: " + title
    try:
        return ask_ollama(prompt)
    except Exception:
        # ollama is not running; keep the summary from data.json
        return fallback


def init_db():
    """Create the database and fill it with the topics from data.json."""
    with open(DATA_FILE) as f:
        data = json.load(f)

    conn = connect()
    conn.execute("DELETE FROM topics")
    for t in data["topics"]:
        summary = summarize(t["title"], t["summary"])
        conn.execute(
            "INSERT INTO topics (title, summary) VALUES (?, ?)",
            (t["title"], summary),
        )
    conn.commit()
    conn.close()


def list_topics():
    """Print the stored topics, one per line."""
    conn = connect()
    rows = conn.execute("SELECT title, summary FROM topics ORDER BY id").fetchall()
    conn.close()

    for title, summary in rows:
        print(title)
        print("  " + summary)


def main():
    """Run the command given on the command line."""
    if len(sys.argv) < 2:
        print("usage: python app.py init | list")
        sys.exit(1)

    command = sys.argv[1]

    if command == "init":
        init_db()
    elif command == "list":
        list_topics()
    else:
        print("unknown command: " + command)
        sys.exit(1)


if __name__ == "__main__":
    main()
