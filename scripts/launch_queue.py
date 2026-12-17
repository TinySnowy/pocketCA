"""Launch AutoScientist runs one after another, waiting out the account's launch rate limit.

python scripts/launch_queue.py QUEUE.json      # [{"key":..., "dataset_id":..., "modules": "default"|"all-linear"}, ...]

Every run uses run 3's best config (4 epochs, lr 1e-4, r32/a64, dropout 0.05, warmup 0.06, wd 0.01, min LR 0.1),
Qwen/Qwen3.5-4B, original columns, no augmentation, target 1.0 and the voucher. idempotency_key = the queue key, so a
repeated launch never starts a second run.
"""
import json, sys, time
import adaption
from adaption import Adaption

HP = {"n_epochs": 4, "learning_rate": 1e-4, "lora_r": 32, "lora_alpha": 64, "lora_dropout": 0.05,
      "warmup_ratio": 0.06, "weight_decay": 0.01, "min_lr_ratio": 0.1, "train_on_inputs": False}
c = Adaption()
for job in json.load(open(sys.argv[1])):
    hp = dict(HP, **({"lora_trainable_modules": "all-linear"} if job.get("modules") == "all-linear" else {}),
              **job.get("hp", {}))
    while True:
        try:
            d = c.autoscientist.create(dataset_id=job["dataset_id"], model="Qwen/Qwen3.5-4B", training_method="instruction",
                data_format="chat", column_mapping={"prompt": "original_prompt", "completion": "original_completion"},
                hyperparams=hp, augmentation_domain_rows=0, augmentation_general_rows=0, target_win_rate=1.0,
                voucher="AdaptYourWorld", idempotency_key=job["key"]).model_dump()
            print(time.strftime("%H:%M"), "LAUNCHED", job["key"], d["id"], d["status"], flush=True); break
        except adaption.RateLimitError as e:
            wait = int(str(e).split("Retry after ")[1].split(" ")[0]) if "Retry after" in str(e) else 120
            print(time.strftime("%H:%M"), "rate-limited, waiting", wait + 15, "s for", job["key"], flush=True)
            time.sleep(wait + 15)
        except adaption.APIStatusError as e:
            print(time.strftime("%H:%M"), "REJECTED", job["key"], e.status_code, str(e)[:300], flush=True); break
