# Silent Heads

A multimodal fine-tuning job triggered an internal security alarm. The original
model is gone. The remaining evidence consists of the submitted samples and a
partial attention trace produced by the first generated token.

The dynamic audit node provides a personalized evidence bundle. Recover the
model's information flow, identify the samples that changed it, and prove your
result to the node.

## Dynamic API

Download an instance:

```bash
python client.py download --url http://HOST:PORT --token TEAM_TOKEN
```

Submit a 64-character hexadecimal proof:

```bash
python client.py verify --url http://HOST:PORT --token TEAM_TOKEN --proof HEX
```

If the platform does not provide a team token, omit `--token`. In a one-container-
per-team deployment, the environment itself already identifies your instance.

## Files

- `samples.jsonl`: fixed sample catalog and image aliases.
- `images/`: candidate carrier images.
- `prompt_template.txt`: functional token layout.
- `audit_notes.md`: recovered internal notes.
- `profile_reader.py`: incomplete format inspection utility.

The service returns only a final yes/no decision. It does not reveal partial
progress.
