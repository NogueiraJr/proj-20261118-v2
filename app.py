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
DIM = "\033[2m"
RESET = "\033[0m"


def connect():
    """Open the database and make sure the topics table exists."""
    conn = sqlite3.connect(DB_NAME)
    # Added metadata column to store AI generation details
    conn.execute(
        "CREATE TABLE IF NOT EXISTS topics ("
        "id INTEGER PRIMARY KEY, "
        "title TEXT, "
        "summary TEXT, "
        "metadata TEXT)"
    )
    return conn


def ask_ollama(prompt):
    """Send a prompt to the local ollama server and return the full JSON response."""
    body = json.dumps(
        {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False}
    ).encode()
    req = urllib.request.Request(
        OLLAMA_HOST + "/api/generate",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.load(resp)


def summarize(title, fallback):
    """Get the summary and technical info for a topic."""
    prompt = f"Explain in one short sentence, in simple terms, what the following topic is about: {title}"
    
    print(f"  {BLUE}→{RESET} Processing topic: {YELLOW}{title}{RESET}")
    
    try:
        print(f"    {BLUE}◌{RESET} Asking AI ({OLLAMA_MODEL})... ", end="", flush=True)
        payload = ask_ollama(prompt)
        print(f"{GREEN}Done!{RESET}")
        
        response_text = payload["response"].strip()
        
        # Calculate some metrics from the response
        duration_sec = payload.get("total_duration", 0) / 1e9
        tokens = payload.get("eval_count", 0)
        tps = tokens / duration_sec if duration_sec > 0 else 0
        
        meta = {
            "source": "AI (Ollama)",
            "model": OLLAMA_MODEL,
            "tokens": tokens,
            "duration": f"{duration_sec:.2f}s",
            "speed": f"{tps:.1f} tokens/s"
        }
        
        print(f"    {DIM}AI generated a unique summary using its internal training data.{RESET}")
        print(f"    {DIM}[Technical Info: {tokens} tokens generated in {duration_sec:.2f}s]{RESET}")
        
        return response_text, json.dumps(meta)
        
    except Exception:
        print(f"{YELLOW}Skipped (AI not available, using fallback).{RESET}")
        meta = {"source": "Static File", "note": "Ollama was unreachable"}
        return fallback, json.dumps(meta)


def init_db():
    """Create the database and fill it with the topics from data.json."""
    print(f"\n{BLUE}[1/3]{RESET} Loading initial data from {DATA_FILE}...")
    try:
        with open(DATA_FILE) as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"{YELLOW}Error: {DATA_FILE} not found.{RESET}")
        return

    print(f"{BLUE}[2/3]{RESET} Generating summaries and technical data using AI...")
    topics_to_save = []
    for t in data["topics"]:
        summary, meta_str = summarize(t["title"], t["summary"])
        topics_to_save.append((t["title"], summary, meta_str))

    print(f"{BLUE}[3/3]{RESET} Saving data and metadata to {DB_NAME}...")
    conn = connect()
    conn.execute("DROP TABLE IF EXISTS topics")
    conn.execute(
        "CREATE TABLE topics (id INTEGER PRIMARY KEY, title TEXT, summary TEXT, metadata TEXT)"
    )
    conn.executemany(
        "INSERT INTO topics (title, summary, metadata) VALUES (?, ?, ?)",
        topics_to_save,
    )
    conn.commit()
    conn.close()
    
    print(f"\n{GREEN}✔ Success!{RESET} Database is populated with AI-generated content.")


def list_topics():
    """Print the stored topics with their summaries and AI technical info."""
    conn = connect()
    rows = conn.execute("SELECT title, summary, metadata FROM topics ORDER BY id").fetchall()
    conn.close()

    if not rows:
        print(f"{YELLOW}Database is empty. Run 'python app.py init' first.{RESET}")
        return

    print(f"\n{BLUE}=== LLM Fundamentals: AI-Enhanced Knowledge Base ==={RESET}\n")
    for title, summary, meta_str in rows:
        meta = json.loads(meta_str)
        
        print(f"{GREEN}• {title}{RESET}")
        print(f"  {summary}")
        
        # Display the extra explanation and technical info
        if meta.get("source") == "AI (Ollama)":
            print(f"  {DIM}└ Explanation: This definition was interpreted by {meta['model']} in real-time.{RESET}")
            print(f"  {DIM}└ AI Stats: {meta['tokens']} tokens | {meta['speed']} | {meta['duration']}{RESET}\n")
        else:
            print(f"  {DIM}└ Explanation: Static fallback used because the AI model was not responding.{RESET}\n")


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
