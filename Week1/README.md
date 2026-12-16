# Order Status Assistant: LLM Tool Calling with Groq

A small Python project that shows how a language model can **use a tool**. Instead of only writing text, the model asks a Python function to look up an order. Then it answers using the real result.

## What this project does

- Connects to the Groq API with a free API key.
- Gives the model one tool: `lookup_order_status(order_id)`. It reads from a small list of fake orders.
- Lets the model decide when to use the tool, so it does not guess order details.
- Prints each step: the tool call, the tool result, and the final answer.

## How it works

A **tool call** is a request from the model that says: "Please run this function with these inputs." The model cannot run code itself, so the Python script does it and sends the result back.

1. The script sends the user's question and a description of the tool to the model.
2. The model replies with a tool call, for example `lookup_order_status("A123")`.
3. The script runs the matching Python function.
4. The script sends the function's result back to the model.
5. The model writes the final answer using that result.

If the order does not exist, the function returns `not_found` and the model says so. It does not make up an answer.

### Key terms

| Term | Meaning |
| --- | --- |
| Tool | A normal Python function that the model is allowed to request. |
| Tool schema | A JSON description of the tool (name, purpose, inputs). The model sees this, not the code. |
| Tool call | The model's request to run a tool with specific inputs. |
| Tool result | The value the function returns, sent back to the model. |

## Project structure

```text
.
├── main.py            # the full program
├── requirements.txt   # Python packages
├── .env.example       # template for the API key
├── .gitignore         # keeps .env out of Git
├── Explainer.mp4      # Explaination video of code
└── README.md
```

## Requirements

- Python 3.10 or newer
- A free Groq API key from <https://console.groq.com/keys>

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Open `.env` and replace `paste_your_key_here` with your API key.

## Usage

```bash
python main.py                          # run two demo questions
python main.py "Where is order B200?"   # ask your own question
python main.py --raw "Status of A123?"  # also print the raw API responses
```

Available orders: `A123`, `A124`, `B200`, `B201`, `C300`, `C301`. Any other ID, such as `Z999`, is "not found".

## Example output

```text
============================================================
USER: What's the status of order A123?
============================================================

[model call 1] finish_reason=tool_calls
  TOOL CALL   -> lookup_order_status({"order_id": "A123"})
  TOOL RESULT <- {"order_id": "A123", "status": "shipped", "carrier": "UPS", "estimated_delivery": "2026-12-18"}

[model call 2] finish_reason=stop

FINAL ANSWER:
Order A123 has shipped with UPS. The estimated delivery date is 2026-12-18.
```

The wording of the final answer is different on each run. The tool call step comes before the final answer.

## How to check that it works

| Check | Command | What you should see |
| --- | --- | --- |
| Known order | `python main.py "Status of order A123?"` | A tool call, then an answer that matches the data (shipped, UPS) |
| Unknown order | `python main.py "Status of order Z999?"` | The tool returns `not_found`, and the model says it could not find the order |
| Raw response | `python main.py --raw "Status of A123?"` | The raw JSON shows `finish_reason: "tool_calls"` before the final answer |

## Keeping the API key safe

- The key is stored only in `.env`. The `.gitignore` file stops Git from tracking it.
- Before you commit, run `git status`. The file `.env` must not appear in the list.
- Run `git log --all --oneline -- .env`. It should print nothing.
- If a key is ever exposed, delete it in the Groq console and create a new one.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| Error 401 | The API key is wrong. Check `GROQ_API_KEY` in `.env` (no quotes, no spaces). |
| Model not found | Set `GROQ_MODEL` in `.env` to a model from <https://console.groq.com/docs/models>. The default is `openai/gpt-oss-120b`. |
| Error 400 about a tool call | The model sometimes writes a bad tool call. Run the command again. |
| Error 429 | You reached the free-tier rate limit. Wait a minute and try again. |

## Tech stack

Python · Groq API (`openai/gpt-oss-120b`) · `groq` SDK · `python-dotenv`

## Next steps

Add a second tool, `lookup_customer(email)`, so the model can use both tools in one conversation. The loop in `main.py` already supports several tool calls in a row.
