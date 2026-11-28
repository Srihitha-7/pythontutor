# AdaptCode — Adaptive Coding Learning Environment

AdaptCode is an interactive, browser-based coding learning environment designed to help learners practice Python programming through an adaptive hint system.

## Live Demo

**Deployed application:** Add your deployed URL here.

## Main Features

- Interactive browser-based Python learning environment
- Code-building game interface
- Programming exercises with immediate feedback
- Adaptive hint selection
- Three hint levels: weak, medium, and strong
- LLM-generated hints using the Groq API
- LLM-based problem generation
- DQN-based hint-policy model
- Learner/session logging and evaluation utilities
- Supabase integration for questionnaire responses

## System Overview

```text
Learner
   ↓
Web Interface
   ↓
FastAPI Backend
   ↓
Coding Game Environment
   ↓
Learner State
   ↓
Adaptive Hint Policy
   ↓
Hint Level
   ↓
LLM / Hint Generator
   ↓
Hint shown to learner
```

The learner's actions update the game state. When a hint is requested, the system uses the learner's current state to select an appropriate hint level.

## Hint Levels

| Level | Purpose |
|---|---|
| Weak | Gives a subtle conceptual nudge without revealing the answer |
| Medium | Describes what the correct line should accomplish without giving the exact code |
| Strong | Reveals the correct line and briefly explains why it is correct |

## Project Structure

```text
AdaptCode_Web/
├── README.md
├── GUIDE.md
├── runrun.py
├── server.py
├── config.py
├── ext_config.py
├── snippets.py
├── game.py
├── game_visual.py
├── learner_env.py
├── dqn_agent.py
├── hint_policy.py
├── hint_policy.pt
├── hint_eval.py
├── problem_generator.py
├── llm_usage.py
├── study_logger.py
├── sim_common.py
├── compare.py
├── static/
├── results/
├── requirements.txt
├── render.yaml
└── runtime.txt
```

### Important files

- `server.py` — FastAPI backend and API endpoints.
- `static/` — browser interface.
- `game.py` — coding-game environment and learner interaction logic.
- `snippets.py` — programming exercises, target code, distractors, and explanations.
- `hint_policy.py` — adaptive hint-policy logic.
- `dqn_agent.py` — DQN implementation used by the hint policy.
- `hint_policy.pt` — trained hint-policy weights.
- `problem_generator.py` — LLM-based problem generation.
- `runrun.py` — generates the hint-evaluation dataset using the Groq API.
- `hint_eval.py` — evaluates generated hints.
- `study_logger.py` — records study/session information.
- `compare.py` — utilities for comparing experimental conditions.
- `render.yaml` — Render deployment configuration.

## Hint Evaluation

`runrun.py` generates weak, medium, and strong hints for the available exercises and stores them in:

```text
results/hint_eval/hints.csv
```

The generated hints can then be evaluated using `hint_eval.py`.

## Quick Start

For detailed setup and execution instructions, see [`GUIDE.md`](GUIDE.md).

Basic local setup:

```bash
pip install -r requirements.txt
```

Set the required environment variables and start the FastAPI application:

```bash
uvicorn server:app --reload
```

Then open:

```text
http://localhost:8000
```

## Deployment

The project includes `render.yaml` for Render deployment.

The application should be configured with the required environment variables on the deployment platform. Do not commit API keys or other secrets to GitHub.

## Security

The Groq API key should be supplied through the `GROQ_API_KEY` environment variable.

Never commit an actual API key to the repository.

## Detailed Guide

See [`GUIDE.md`](GUIDE.md) for installation, environment variables, running the application, generating hints, evaluating hints, and deployment instructions.
