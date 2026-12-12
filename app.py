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

# Configuration
DB_NAME = "topics.db"
DATA_FILE = "data.json"
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "granite4.1:3b")

# Colors for terminal output
BLUE = "\033[94m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"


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
    prompt = f"Explain in one short sentence, in simple terms, what the following topic is about: {title}"
    
    print(f"  {BLUE}→{RESET} Processing topic: {YELLOW}{title}{RESET}")
    
    try:
        print(f"    {BLUE}◌{RESET} Asking AI ({OLLAMA_MODEL})... ", end="", flush=True)
        result = ask_ollama(prompt)
        print(f"{GREEN}Done!{RESET}")
        return result
    except Exception:
        print(f"{YELLOW}Skipped (AI not available, using fallback).{RESET}")
        return fallback


def init_db():
    """Create the database and fill it with the topics from data.json."""
    print(f"\n{BLUE}[1/3]{RESET} Loading initial data from {DATA_FILE}...")
    try:
        with open(DATA_FILE) as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"{YELLOW}Error: {DATA_FILE} not found.{RESET}")
        return

    print(f"{BLUE}[2/3]{RESET} Generating summaries using AI (this may take a minute)...")
    topics_to_save = []
    for t in data["topics"]:
        summary = summarize(t["title"], t["summary"])
        topics_to_save.append((t["title"], summary))

    print(f"{BLUE}[3/3]{RESET} Saving data to {DB_NAME}...")
    conn = connect()
    conn.execute("DELETE FROM topics")
    conn.executemany(
        "INSERT INTO topics (title, summary) VALUES (?, ?)",
        topics_to_save,
    )
    conn.commit()
    conn.close()
    
    print(f"\n{GREEN}✔ Success!{RESET} Database is ready. Run 'python app.py list' to see it.")


def list_topics():
    """Print the stored topics, one per line."""
    conn = connect()
    rows = conn.execute("SELECT title, summary FROM topics ORDER BY id").fetchall()
    conn.close()

    if not rows:
        print(f"{YELLOW}Database is empty. Run 'python app.py init' first.{RESET}")
        return

    print(f"\n{BLUE}=== LLM Fundamentals Topics ==={RESET}\n")
    for title, summary in rows:
        print(f"{GREEN}• {title}{RESET}")
        print(f"  {summary}\n")


def main():
    """Run the command given on the command line."""
    if len(sys.argv) < 2:
        print(f"Usage: {BLUE}python app.py init | list{RESET}")
        sys.exit(1)

    command = sys.argv[1]

    if command == "init":
        init_db()
    elif command == "list":
        list_topics()
    else:
        print(f"{YELLOW}Unknown command: {command}{RESET}")
        sys.exit(1)


if __name__ == "__main__":
    main()
