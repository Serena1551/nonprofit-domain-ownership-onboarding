import json

from domain_ownership import run_from_environment


if __name__ == "__main__":
    print(json.dumps(run_from_environment().__dict__, indent=2, sort_keys=True))
