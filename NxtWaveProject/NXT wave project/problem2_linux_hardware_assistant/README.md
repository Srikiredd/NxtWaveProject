# Problem 2 — Hardware Q&A Assistant for Linux

## Run (on Linux)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # optional: add OPENAI_API_KEY for LLM phrasing
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000; API docs at /docs.

## Questions to try
- How many CPU cores do I have?
- How much RAM is currently available?
- Is my SSD NVMe?
- Which GPU is installed?
- What Linux kernel am I running?
- And what about the GPU? (follow-up topic context is retained in the browser)

## Safety and accuracy
The only commands are fixed in `hardware.py`: `lscpu`, `free -h`, `lsblk` with fixed output columns, and `lspci`. They use `subprocess.run(..., shell=False)` with a timeout. User input is never passed to a shell. Some utilities may be absent; install `util-linux` (lsblk) and `pciutils` (lspci) where needed.

`free -h` reports current memory use; it does not reveal motherboard maximum RAM or free DIMM slots. This demo intentionally does not run privileged `dmidecode`. Storage transport is reported as unknown unless the system supplies it; NVMe is not guessed. LLM answer phrasing is optional and constrained to supplied facts.
