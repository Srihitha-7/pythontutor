# AdaptCode — Setup and Usage Guide

This guide explains how to install, configure, run, evaluate, and deploy AdaptCode.

## 1. Requirements

You need:

- Python 3.12
- Git
- Internet access
- A Groq API key for LLM-based features

The project also uses Supabase for questionnaire-related functionality.

## 2. Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd AdaptCode_Web
```

## 3. Install Dependencies

Create and activate a virtual environment if desired.

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\activate
```

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 4. Configure the Groq API Key

Do not place the actual API key in Python source code or commit it to GitHub.

### Windows PowerShell

```powershell
$env:GROQ_API_KEY="gsk_your_actual_key_here"
```

### Windows Command Prompt

```cmd
set GROQ_API_KEY=gsk_your_actual_key_here
```

### macOS/Linux

```bash
export GROQ_API_KEY="gsk_your_actual_key_here"
```

The key is read from the environment by the project.

## 5. Configure Supabase

If using the Supabase-backed questionnaire functionality, configure the required Supabase environment variables:

```text
SUPABASE_URL
SUPABASE_KEY
```

Do not commit private credentials to GitHub.

## 6. Run the Web Application

Start the FastAPI server:

```bash
uvicorn server:app --reload
```

Open:

```text
http://localhost:8000
```

in a browser.

## 7. Using the Application

A typical learner workflow is:

1. Open a programming exercise.
2. Select code snippets to construct the solution.
3. Receive feedback on the selected code.
4. Request a hint when needed.
5. Continue until the target solution is completed.

The adaptive hint system uses the learner's current state to select an appropriate hint level.

## 8. Adaptive Hint Levels

The system supports three hint levels:

- **Weak:** subtle conceptual guidance without revealing the exact code.
- **Medium:** describes what the correct line should do without giving the exact code.
- **Strong:** directly reveals the correct line and briefly explains why it is correct.

## 9. Generate the Hint Evaluation Dataset

`runrun.py` generates hints for the exercises defined in `snippets.py`.

Run:

```bash
python runrun.py
```

The generated hints are saved to:

```text
results/hint_eval/hints.csv
```

The script uses the Groq API and requires `GROQ_API_KEY`.

It also retains previously generated real hints when rerun, allowing an interrupted run to continue.

## 10. Evaluate the Generated Hints

After generating `hints.csv`, run:

```bash
python hint_eval.py auto
```

The evaluation pipeline can calculate properties such as hint directness, answer leakage, distractor echoing, length, readability, and fallback usage.

Evaluation outputs are stored under:

```text
results/hint_eval/
```

## 11. Hint Policy

The adaptive hint policy is implemented in:

```text
hint_policy.py
```

The DQN implementation is in:

```text
dqn_agent.py
```

The trained policy weights are stored in:

```text
hint_policy.pt
```

## 12. Problem Generation

The project includes LLM-based programming problem generation.

The general flow is:

```text
Requested topic
      ↓
Problem generator
      ↓
LLM
      ↓
Generated programming problem
```

A valid Groq API key is required for live LLM-based generation.

## 13. Deployment on Render

The repository includes:

```text
render.yaml
```

The application can be deployed as a Render web service.

Typical commands are:

### Build

```bash
pip install -r requirements.txt
```

### Start

```bash
uvicorn server:app --host 0.0.0.0 --port $PORT
```

After deployment, configure the required environment variables in Render.

Do not put API keys in `render.yaml` or in the Git repository.

## 14. Environment Variables

Common environment variables used by the project include:

| Variable | Purpose |
|---|---|
| `GROQ_API_KEY` | Groq API authentication |
| `GROQ_MODEL` | Optional Groq model selection |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_KEY` | Supabase key |
| `ADAPTCODE_JUDGE_MODEL` | Optional model used for hint judging |

Check the project's configuration files for the exact variables required by the particular feature you are running.

## 15. Useful Commands

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run the web application

```bash
uvicorn server:app --reload
```

### Generate hints

```bash
python runrun.py
```

### Run automatic hint evaluation

```bash
python hint_eval.py auto
```

## 16. Output Files

The hint-generation/evaluation outputs are stored under:

```text
results/hint_eval/
```

The main generated hint dataset is:

```text
results/hint_eval/hints.csv
```

## 17. API-Key Security

Never commit a real API key to GitHub.

Use an environment variable instead:

```python
KEY = os.environ.get("GROQ_API_KEY", "")
```

If an API key is accidentally pushed to a public repository, revoke or rotate it immediately and replace it with a new key.
