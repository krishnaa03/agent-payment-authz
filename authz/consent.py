from __future__ import annotations

import os
import sys

from .ledger import Ledger


def main(argv: list[str]) -> None:
    ledger = Ledger(os.environ.get("AUTHZ_DB", "ledger.db"))
    if len(argv) < 2 or argv[1] == "list":
        for c in ledger.pending_consents():
            print(f"{c['idem_key']}  task={c['task_id']}  amount={c['amount']:.2f}")
        return
    action, key = argv[1], argv[2]
    ledger.resolve_consent(key, approved=(action == "approve"))
    print(f"{action}d {key}")


if __name__ == "__main__":
    main(sys.argv)
