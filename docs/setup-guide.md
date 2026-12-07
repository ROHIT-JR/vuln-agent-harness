# Team setup guide: running the agent with a local model

This guide gets all six of us from a fresh laptop to running the agent with a real model in **LM Studio**. Two members have laptops that can run the model; they serve it to the other four.

> **Not tested yet.** The LM Studio route has not been run against our code. **One GPU member goes first**; the others follow once it works.

**Safety first:** only use our own practice apps in `targets/`. Never commit `.env` or `data/runs/`. The repo is public.

## Step 1: everyone (all six)

Install Python 3.11+, Git and Docker. Windows members use WSL (Ubuntu) and do all commands inside it.

```bash
git clone https://github.com/ROHIT-JR/vuln-agent-harness.git
cd vuln-agent-harness
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
python -m vulnagent.run --target targets/cmd_injection_app \
    --provider fake --mode supervised
```

The last command uses the scripted fake model, and **you play the expert**. The first sandbox run downloads a small Python image once.

## Step 2: the two GPU members

1. Choose the model **together**. It must support **tool calling** and fit in your GPU memory (roughly 7 to 9 billion parameters at 4-bit for 8 GB). If one laptop has less memory, pick for the smaller one.
2. In LM Studio, both load the **same model** with the same quantization, context length and temperature. Set the context to at least 8,000 tokens, more if it fits.
3. Start the local server and turn on serving on the local network (the setting name may differ between versions). The port is usually `1234`.
4. Allow that port through your firewall, and give your two teammates your laptop's address.

| Who | Connects to |
| --- | --- |
| GPU member A | own model (`localhost`) |
| GPU member B | own model (`localhost`) |
| Two other members | laptop A |
| The other two | laptop B |

## Step 3: everyone connects

Create your own `.env` file:

```bash
cp .env.example .env
```

Fill in these lines (GPU members use `localhost` as the address):

```
MODEL_API_BASE_URL=http://<address>:1234/v1
MODEL_API_KEY=lm-studio
MODEL_NAME=<the exact name LM Studio shows>
```

`lm-studio` is only a placeholder, but the line must not be empty.

Check you can reach the model. This should list the model name:

```bash
curl http://<address>:1234/v1/models
```

Run the agent with the real model:

```bash
python -m vulnagent.run --target targets/cmd_injection_app \
    --provider api --mode supervised
```

`--provider api` means you do not need to edit `config/settings.yaml`. Docker must be running on **your own** laptop, because the sandbox runs there.

## Step 4: write down what happened

Run it 3 to 5 times. For each run note:

- Did it call tools properly, or only write text?
- Did it find the bug on line 14? Did it fall for the decoy on line 18?
- Did it loop, or ignore the harness's refusals?
- Roughly how long did it take?

Share the notes in `docs/weekly/` through a pull request.

## Step 5: start on your area

Pick tasks from [roles.md](roles.md), tell the team, work on a branch, open a pull request and get one teammate to review it.

## Network and security notes

- The model server has **no login** by default. Use it only on a **trusted network**, never on public Wi-Fi, and **never forward the port to the internet**.
- College Wi-Fi often stops devices from reaching each other. A private network tool such as Tailscale can help.
- Your prompts go to the GPU member's laptop. Send only practice code.
- One GPU handles requests in a queue. Agree on time slots if several people are testing.

## Rules for the real experiments

- Same app, same model file and same settings on both GPU laptops.
- **Split by target, not by mode:** each laptop runs its targets in **both** `model_only` and `supervised`. Otherwise a difference between laptops looks like an effect of supervision.
- Saved runs stay in `data/runs/` (not in git). One person collects them privately into one folder and runs `python -m vulnagent.eval data/runs/`.
- Trajectories record the model name but **not** the context length, temperature or laptop. Write these down by hand until we add them.

## If something fails

| Problem | Likely cause |
| --- | --- |
| `curl` hangs or is refused | Different network, firewall, or network serving is off |
| "needs MODEL_API_BASE_URL..." | `.env` is missing or a line is empty |
| "The API request failed" | Wrong address or model name, or the reply took longer than `timeout_seconds` (120) in `config/settings.yaml` |
| Run ends at once with no tool calls | The model does not support tool calling; try another |
| "Docker is installed but not running" | Start Docker |
| WSL cannot reach LM Studio on Windows | Use the Windows host's address instead of `localhost` |
