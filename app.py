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
        
        # Calculate metrics and extract token samples (IDs from the context)
        duration_sec = payload.get("total_duration", 0) / 1e9
        eval_count = payload.get("eval_count", 0)
        tps = eval_count / duration_sec if duration_sec > 0 else 0
        
        # 'context' contains the token IDs of the full interaction
        context_ids = payload.get("context", [])
        # Sample the last 8 tokens (usually where the response ends)
        token_samples = context_ids[-8:] if len(context_ids) >= 8 else context_ids
        
        meta = {
            "source": "AI (Ollama)",
            "model": OLLAMA_MODEL,
            "tokens_generated": eval_count,
            "duration": f"{duration_sec:.2f}s",
            "speed": f"{tps:.1f} tokens/s",
            "token_ids": token_samples,
            "total_context": len(context_ids)
        }
        
        print(f"    {DIM}Summary generated. Raw output processed as discrete numerical tokens.{RESET}")
        print(f"    {DIM}[Technical: {eval_count} tokens | Speed: {tps:.1f} t/s | Samples: {token_samples}]{RESET}")
        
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

    print(f"{BLUE}[2/3]{RESET} Generating summaries and deep AI metrics...")
    topics_to_save = []
    for t in data["topics"]:
        summary, meta_str = summarize(t["title"], t["summary"])
        topics_to_save.append((t["title"], summary, meta_str))

    print(f"{BLUE}[3/3]{RESET} Saving knowledge and token metadata to {DB_NAME}...")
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
    
    print(f"\n{GREEN}✔ Success!{RESET} Knowledge base updated with real-time AI inference data.")


def list_topics():
    """Print the stored topics with deep AI technical insights."""
    conn = connect()
    rows = conn.execute("SELECT title, summary, metadata FROM topics ORDER BY id").fetchall()
    conn.close()

    if not rows:
        print(f"{YELLOW}Database is empty. Run 'python app.py init' first.{RESET}")
        return

    print(f"\n{BLUE}=== LLM Fundamentals: Deep AI Insights ==={RESET}\n")
    for title, summary, meta_str in rows:
        meta = json.loads(meta_str)
        
        print(f"{GREEN}• {title}{RESET}")
        print(f"  {summary}")
        
        if meta.get("source") == "AI (Ollama)":
            print(f"  {DIM}└ Real-time Interpretation: Handled by {meta['model']}.{RESET}")
            print(f"  {DIM}└ Token Stream Samples: {meta['token_ids']} (Last {len(meta['token_ids'])} IDs){RESET}")
            print(f"  {DIM}└ Performance: {meta['tokens_generated']} tokens generated at {meta['speed']} ({meta['duration']}){RESET}\n")
        else:
            print(f"  {DIM}└ Data Source: Static fallback file.{RESET}\n")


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
